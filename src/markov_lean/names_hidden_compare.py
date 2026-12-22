"""Names-hidden one goal per call against batched labels: where the two labellings differ.

    python -m markov_lean.names_hidden_compare \\
        --labels results/one_goal/stepfun-ai_step-5-preview_goal/labels.parquet \\
        --out results/names_hidden_compare [--final] [--figures paper/figures]

Free: no API call.  The run in ``one_goal.py --view goal`` labels the same proofs twice with one model
(Step 5 preview on NVIDIA's API, prompt v1):

* **batched**: the whole proof in one request, as the production judges read it;
* **names hidden** (``one_goal_bare``): every step in a request of its own, showing only the goal before
  the step and the tactic; the theorem name, its statement and the neighbouring steps are not shown.

``calibration.py one-goal`` (run by ``scripts/ingest.sh one-goal-bare``) gives the headline: the
within-proof matched ratio ``rho_wp`` of each labelling and their ratio, batched / names hidden, on the
steps both labelled.  This module recomputes that headline on the same steps, pairs, content cells and
proof bootstrap draws (so the two agree to the last digit) and then splits it:

1. **By Mathlib folder** (``evaluate.folder_label``: the top-level folder of the proof's file), **by the
   proof's home area** (the most frequent two-digit MSC 2020 code the Claude consensus gives the proof's
   steps; a third labelling, so the split does not condition on either compared labelling) and **by step
   position** (the earlier step's position in the proof, in thirds of the proof's length).  Per group:
   ``rho_wp`` of each labelling, their paired ratio, and step agreement and Cohen's kappa between the two
   labellings.  ``rho_wp`` restricted to a group keeps the adjacent and far pairs whose earlier step is in
   the group (``confound.matched_ratio(keep=...)``).
2. **Switch overlap.**  At adjacent labelled steps, how often a switch (a change of code) in one labelling
   is also a switch in the other, and with the same two codes; and at proof level, how often a proof that
   changes area in one labelling also changes area in the other, and visits the same set of areas.
3. **Expert labels.**  Agreement of each labelling with the expert's step labels
   (``results/calibration/expert/labels.csv``) on the expert items the run labelled.  Optional context
   (``--context``): other labellings of the expert items by the same model (whole-proof requests from the
   judge-families run, one goal per call with names shown), scored on their own items.

All intervals are 95% percentile bootstraps over proofs (``--boot`` draws, default 2000; the headline uses
the same seed-0 draws as ``calibration.py``).  Without ``--final`` every output is marked PARTIAL.
Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``splits.csv``, ``switches.csv``, ``expert.csv``,
``numbers.tex`` (LaTeX macros ``\\nhc...``), and ``PARTIAL.txt`` while the run is incomplete; a figure with
``--figures``.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
CONDS = ("batched", "one_goal_bare")
NAMES = {"batched": "batched", "one_goal_bare": "names hidden"}
POS_BINS = ("first third", "middle third", "last third")
MIN_PROOFS = 25          # a folder or home area with fewer proofs goes to "other"


def interval(x, level: float = 0.95) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [float("nan")] * 2
    a = (1 - level) / 2 * 100
    return [float(np.percentile(x, a)), float(np.percentile(x, 100 - a))]


# --------------------------------------------------------------------------- loading


def load(labels_path: str | Path, steps_path: str | None = None, claude_labels: str | None = None) -> dict:
    """The run's sample with both labellings and the Claude consensus, as ``calibration.run_one_goal``."""
    from . import confound as C
    from . import expert_labels as E
    from . import one_goal as G

    labels_path = Path(labels_path)
    sample = json.loads(G.run_file(labels_path, G.SAMPLE).read_text())
    s_path, l_path = G.data_paths("results/pilot3", steps_path, claude_labels)
    lab = pd.read_parquet(labels_path)
    lab = lab[lab["step"] >= 0].assign(proof_id=lambda d: d["proof_id"].astype(str),
                                       step=lambda d: d["step"].astype(int))
    proofs = set(sample["proof_ids"])
    D = C.load_pilot(l_path, s_path, None)
    st = D["steps"][D["steps"]["proof_id"].isin(proofs)].reset_index(drop=True)
    for c in CONDS:
        m = lab[lab["judge"].astype(str).str.endswith("#" + c)].drop_duplicates(KEY)
        m = m.assign(**{c: m["msc"].map(E.norm_code)})[KEY + [c]]
        st = st.merge(m, on=KEY, how="left")
    raw_counts = {c: int(lab["judge"].astype(str).str.endswith("#" + c).sum()) for c in CONDS}
    return {"steps": st, "sample": sample, "labels": str(labels_path), "label_rows": raw_counts,
            "run_summary": _read_json(G.run_file(labels_path, "summary.json"))}


def _read_json(p: Path) -> dict:
    try:
        return json.loads(Path(p).read_text())
    except (OSError, ValueError):
        return {}


def step_attributes(st: pd.DataFrame) -> pd.DataFrame:
    """Folder, home area and relative position of every step of the sample."""
    from .evaluate import folder_label

    st = st.copy()
    st["folder"] = st["file_path"].map(folder_label).fillna("other")
    n = st.groupby("proof_id")["step"].transform("count")
    rank = st.groupby("proof_id")["step"].rank(method="first") - 1
    rel = np.where(n > 1, rank / np.maximum(n - 1, 1), 0.0)
    st["rel_pos"] = rel
    st["pos_bin"] = np.select([rel < 1 / 3, rel < 2 / 3], POS_BINS[:2], POS_BINS[2])
    cons = st.dropna(subset=["consensus"])
    home = (cons.groupby(["proof_id", "consensus"]).size().reset_index(name="k")
            .sort_values(["proof_id", "k", "consensus"], ascending=[True, False, True])
            .drop_duplicates("proof_id").set_index("proof_id")["consensus"])
    st["home_area"] = st["proof_id"].map(home).fillna("none")
    return st


def lump(values: pd.Series, proofs: pd.Series, min_proofs: int = MIN_PROOFS) -> pd.Series:
    """Groups with fewer than ``min_proofs`` proofs become "other"."""
    k = pd.DataFrame({"v": values, "p": proofs}).drop_duplicates().groupby("v")["p"].nunique()
    small = set(k[k < min_proofs].index)
    return values.where(~values.isin(small), "other")


# --------------------------------------------------------------------------- agreement


def agreement_boot(a: np.ndarray, b: np.ndarray, pidx: np.ndarray, W: np.ndarray, mask: np.ndarray | None = None) -> dict:
    """Step agreement and Cohen's kappa of two labellings with a proof bootstrap (``W``: (B, P) weights)."""
    if mask is not None:
        a, b, pidx = a[mask], b[mask], pidx[mask]
    P = W.shape[1]
    if not len(a):
        return {"n": 0, "proofs": 0, "agreement": float("nan"), "agreement_ci": [float("nan")] * 2,
                "kappa": float("nan"), "kappa_ci": [float("nan")] * 2}
    codes, inv = np.unique(np.concatenate([a, b]).astype(str), return_inverse=True)
    ia, ib = inv[: len(a)], inv[len(a):]
    K = len(codes)
    N = np.bincount(pidx, minlength=P).astype(float)
    A = np.bincount(pidx, weights=(ia == ib).astype(float), minlength=P)
    Ca = np.zeros((P, K)); np.add.at(Ca, (pidx, ia), 1.0)
    Cb = np.zeros((P, K)); np.add.at(Cb, (pidx, ib), 1.0)

    def stats(wN, wA, wCa, wCb):
        with np.errstate(invalid="ignore", divide="ignore"):  # one shared code: kappa undefined
            po = wA / wN
            pe = (wCa / wN[..., None] * wCb / wN[..., None]).sum(-1)
            return po, (po - pe) / (1 - pe)

    po, k = stats(N.sum(), A.sum(), Ca.sum(0), Cb.sum(0))
    bpo, bk = stats(W @ N, W @ A, W @ Ca, W @ Cb)
    return {"n": int(len(a)), "proofs": int((N > 0).sum()), "agreement": float(po), "agreement_ci": interval(bpo),
            "kappa": float(k), "kappa_ci": interval(bk)}


# --------------------------------------------------------------------------- the comparison


def compare(D: dict, B: int = 2000, seed: int = 0, log=print) -> dict:
    from . import confound as C
    from .context_free import proof_bootstrap

    st = step_attributes(D["steps"])
    common = st[list(CONDS)].notna().all(axis=1).to_numpy()
    M = C.build_matrices(st, log=lambda *_: None)
    prs = {c: C.Pairs(st, np.where(common, st[c].to_numpy(object), None), M) for c in CONDS}
    pb, ph = prs["batched"], prs["one_goal_bare"]
    assert np.array_equal(pb.rows, ph.rows) and np.array_equal(pb.I, ph.I)
    W = proof_bootstrap(pb.P, B, seed)              # the draws calibration.run_one_goal uses
    res: dict = {"steps_common": int(common.sum()), "proofs_common": int(pb.P),
                 "proofs_in_sample": len(D["sample"]["proof_ids"]), "label_rows": D["label_rows"]}

    # headline (must equal calibration.py one-goal, all_common)
    head = {}
    for kind, cname in (("all3", "all3"), ("head", "headline")):
        rr = {c: C.matched_ratio(p.switch, p.lag, p.cells(cname), p.proof, p.P, W=W) for c, p in prs.items()}
        head[kind] = {"rho_wp": {c: {"ratio": v["ratio_wp"], "ci": v["ratio_wp_ci"],
                                     "adjacent_rate": v["adjacent_rate"]} for c, v in rr.items()},
                      "paired": C.paired_ratio(rr["batched"], rr["one_goal_bare"], W)}
    sub = st[common]
    pid_codes = {p: i for i, p in enumerate(pb.proof_ids)}
    # agreement on every common step (proofs with one labelled step get their own bootstrap column)
    allp = np.unique(sub["proof_id"].to_numpy())
    ap = {p: i for i, p in enumerate(allp)}
    W2 = proof_bootstrap(len(allp), B, seed + 1)
    pidx_all = sub["proof_id"].map(ap).to_numpy()
    a_all, b_all = sub["batched"].to_numpy(str), sub["one_goal_bare"].to_numpy(str)
    head["agreement"] = agreement_boot(a_all, b_all, pidx_all, W2)
    res["headline"] = head
    log(f"  headline: batched/names hidden {head['all3']['paired']['ratio']:.3f}, agreement "
        f"{head['agreement']['agreement']:.3f} on {res['steps_common']:,} steps")

    # ---- splits
    pair_attr = {}
    rows_i = pb.rows[pb.I]
    sub_attr = st.iloc[rows_i]
    pair_attr["folder"] = lump(st["folder"], st["proof_id"]).to_numpy(object)[rows_i]
    pair_attr["home_area"] = lump(st["home_area"], st["proof_id"]).to_numpy(object)[rows_i]
    pair_attr["position"] = st["pos_bin"].to_numpy(object)[rows_i]
    step_attr = {"folder": lump(sub["folder"], sub["proof_id"]).to_numpy(object),
                 "home_area": lump(sub["home_area"], sub["proof_id"]).to_numpy(object),
                 "position": sub["pos_bin"].to_numpy(object)}
    del sub_attr
    rows = []
    cells = {c: p.cells("all3") for c, p in prs.items()}
    for split in ("folder", "home_area", "position"):
        groups = [g for g in pd.Series(step_attr[split]).value_counts().index if g not in ("other", "none")]
        groups += [g for g in ("other", "none") if g in set(step_attr[split])]
        if split == "position":
            groups = list(POS_BINS)
        for g in groups:
            keep = pair_attr[split] == g
            row = {"split": split, "group": g}
            if keep.sum():
                rr = {c: C.matched_ratio(p.switch, p.lag, cells[c], p.proof, p.P, keep=keep, W=W)
                      for c, p in prs.items()}
                for c in CONDS:
                    row[f"rho_{c}"] = rr[c]["ratio_wp"]
                    row[f"rho_{c}_lo"], row[f"rho_{c}_hi"] = rr[c].get("ratio_wp_ci", [np.nan, np.nan])
                    row[f"adj_rate_{c}"] = rr[c]["adjacent_rate"]
                pr = C.paired_ratio(rr["batched"], rr["one_goal_bare"], W)
                row.update({"ratio": pr["ratio"], "ratio_lo": pr["ci"][0], "ratio_hi": pr["ci"][1],
                            "adjacent_pairs": rr["batched"]["n_adjacent"],
                            "proofs_matched": rr["batched"]["n_proofs_matched"]})
            ag = agreement_boot(a_all, b_all, pidx_all, W2, step_attr[split] == g)
            row.update({"steps": ag["n"], "proofs": ag["proofs"], "agreement": ag["agreement"],
                        "agreement_lo": ag["agreement_ci"][0], "agreement_hi": ag["agreement_ci"][1],
                        "kappa": ag["kappa"], "kappa_lo": ag["kappa_ci"][0], "kappa_hi": ag["kappa_ci"][1]})
            rows.append(row)
    res["splits"] = rows
    # agreement at the very first and last step (position bins above are thirds)
    rel = sub["rel_pos"].to_numpy()
    n_in_proof = sub.groupby("proof_id")["step"].transform("count").to_numpy()
    ends = {"first step": (rel == 0) & (n_in_proof > 1), "last step": (rel == 1) & (n_in_proof > 1),
            "inner steps": (rel > 0) & (rel < 1)}
    res["ends"] = {k: agreement_boot(a_all, b_all, pidx_all, W2, m) for k, m in ends.items()}

    # ---- switch overlap at adjacent labelled steps
    adj = pb.lag == 1
    sb, sh = pb.switch[adj].astype(bool), ph.switch[adj].astype(bool)
    pr_adj = pb.proof[adj]
    I, J = pb.rows[pb.I[adj]], pb.rows[pb.J[adj]]
    lb_i, lb_j = st["batched"].to_numpy(object)[I], st["batched"].to_numpy(object)[J]
    lh_i, lh_j = st["one_goal_bare"].to_numpy(object)[I], st["one_goal_bare"].to_numpy(object)[J]
    same_codes = sb & sh & (lb_i == lh_i) & (lb_j == lh_j)
    P = pb.P

    def cond_share(num_mask, den_mask):
        n = np.bincount(pr_adj, weights=num_mask.astype(float), minlength=P)
        d = np.bincount(pr_adj, weights=den_mask.astype(float), minlength=P)
        bt = (W @ n) / np.where(W @ d > 0, W @ d, np.nan)
        return {"share": float(n.sum() / max(d.sum(), 1)), "ci": interval(bt), "n": int(d.sum())}

    sw = {"adjacent_pairs": int(adj.sum()),
          "switch_rate_batched": cond_share(sb, np.ones_like(sb)),
          "switch_rate_names_hidden": cond_share(sh, np.ones_like(sh)),
          "hidden_given_batched": cond_share(sb & sh, sb),
          "batched_given_hidden": cond_share(sb & sh, sh),
          "same_codes_given_batched": cond_share(same_codes, sb),
          "same_codes_given_hidden": cond_share(same_codes, sh),
          "jaccard": cond_share(sb & sh, sb | sh)}
    # proof level: does the proof change area at all, and the set of areas it visits
    g = pd.DataFrame({"p": sub["proof_id"].to_numpy(), "b": a_all, "h": b_all})
    per = g.groupby("p").agg(b_set=("b", lambda s: frozenset(s)), h_set=("h", lambda s: frozenset(s)),
                             n=("b", "size"))
    per = per[per.n >= 2]
    cb = per["b_set"].map(len).to_numpy() > 1
    ch = per["h_set"].map(len).to_numpy() > 1
    same_set = (per["b_set"] == per["h_set"]).to_numpy()
    Pp = len(per)
    W3 = np.random.default_rng(seed + 2).multinomial(Pp, np.full(Pp, 1.0 / Pp), size=B).astype(float)

    def pshare(num, den):
        bt = (W3 @ num.astype(float)) / np.where(W3 @ den.astype(float) > 0, W3 @ den.astype(float), np.nan)
        return {"share": float(num.sum() / max(den.sum(), 1)), "ci": interval(bt), "n": int(den.sum())}

    sw["proof_level"] = {"proofs": Pp, "changes_batched": pshare(cb, np.ones(Pp, bool)),
                         "changes_names_hidden": pshare(ch, np.ones(Pp, bool)),
                         "hidden_given_batched": pshare(cb & ch, cb), "batched_given_hidden": pshare(cb & ch, ch),
                         "same_area_set": pshare(same_set, np.ones(Pp, bool)),
                         "same_area_set_given_batched_changes": pshare(same_set & cb, cb)}
    res["switches"] = sw
    log(f"  switches: names hidden repeats {sw['hidden_given_batched']['share']:.2f} of batched switches; "
        f"batched repeats {sw['batched_given_hidden']['share']:.2f} of names-hidden switches")
    return res


# --------------------------------------------------------------------------- expert


def item_boot(correct: np.ndarray, proof: np.ndarray, B: int, seed: int) -> dict:
    """Share correct with a bootstrap over the expert's proofs."""
    if not len(correct):
        return {"n": 0, "agreement": float("nan"), "ci": [float("nan")] * 2}
    pu, pidx = np.unique(proof, return_inverse=True)
    P = len(pu)
    W = np.random.default_rng(seed).multinomial(P, np.full(P, 1.0 / P), size=B).astype(float)
    n = np.bincount(pidx, minlength=P).astype(float)
    k = np.bincount(pidx, weights=correct.astype(float), minlength=P)
    return {"n": int(len(correct)), "proofs": P, "agreement": float(k.sum() / n.sum()),
            "ci": interval((W @ k) / np.where(W @ n > 0, W @ n, np.nan))}


def expert(D: dict, expert_path: str | Path, context: dict[str, Path], B: int = 2000, seed: int = 3) -> dict:
    """Agreement with the expert's step labels: the two labellings of this run on the items they share, and
    other labellings of the expert items for context."""
    from . import expert_labels as E
    from .calibration import read_expert

    ex = read_expert(expert_path)                    # as calibration.py expert reads it
    ex = ex[ex["skip"] == 0].copy()
    ex["step"] = ex["step"].astype(int)
    ex["expert"] = ex["msc"]
    ex = ex.dropna(subset=["expert"])
    st = D["steps"]
    m = ex.merge(st[KEY + list(CONDS) + ["consensus"]], on=KEY, how="left")
    out: dict = {"expert_items": int(len(ex)), "run": {}, "context": {}}
    for subset, keep in (("all", np.ones(len(m), bool)), ("sure", m["unsure"].to_numpy() == 0)):
        both = keep & m["batched"].notna().to_numpy() & m["one_goal_bare"].notna().to_numpy()
        r = {"items_both": int(both.sum())}
        for c in CONDS + ("consensus",):
            ok = both & m[c].notna().to_numpy()
            r[c] = item_boot((m[c] == m["expert"]).to_numpy()[ok], m["proof_id"].to_numpy()[ok], B, seed)
        diff = (m["batched"] == m["expert"]).to_numpy(float) - (m["one_goal_bare"] == m["expert"]).to_numpy(float)
        pu, pidx = np.unique(m["proof_id"].to_numpy()[both], return_inverse=True)
        if len(pu):
            Wb = np.random.default_rng(seed).multinomial(len(pu), np.full(len(pu), 1 / len(pu)), size=B).astype(float)
            n = np.bincount(pidx, minlength=len(pu)).astype(float)
            d = np.bincount(pidx, weights=diff[both], minlength=len(pu))
            r["batched_minus_hidden"] = {"diff": float(d.sum() / n.sum()), "ci": interval((Wb @ d) / (Wb @ n))}
        out["run"][subset] = r
    for name, path in context.items():
        lab = pd.read_parquet(path)
        lab = lab[lab["step"] >= 0].assign(proof_id=lambda d: d["proof_id"].astype(str),
                                           step=lambda d: d["step"].astype(int))
        judge = None
        if "#" in name:
            name, judge = name.split("#", 1)
        if judge:
            lab = lab[lab["judge"].astype(str).str.endswith("#" + judge)]
        lab = lab.drop_duplicates(KEY).assign(code=lambda d: d["msc"].map(E.norm_code))[KEY + ["code"]]
        mm = ex.merge(lab, on=KEY, how="inner").dropna(subset=["code"])
        out["context"][name] = {
            s: item_boot((mm["code"] == mm["expert"]).to_numpy()[k], mm["proof_id"].to_numpy()[k], B, seed)
            for s, k in (("all", np.ones(len(mm), bool)), ("sure", mm["unsure"].to_numpy() == 0))}
    return out


# --------------------------------------------------------------------------- reporting


def _ci(v, d: int = 3) -> str:
    if not v or any(not np.isfinite(x) for x in v):
        return "[n/a]"
    return f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def _f(x, d: int = 3) -> str:
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def report(res: dict, partial: str | None) -> str:
    h = res["headline"]
    L = ["# Names hidden, one goal per call, against batched labels (Step 5 preview)", ""]
    if partial:
        L += [f"**PARTIAL: {partial}  Not a final result; rerun with --final once the run is complete.**", ""]
    L += [f"{res['steps_common']:,} steps labelled in both conditions, {res['proofs_common']} proofs with two or "
          f"more such steps ({res['proofs_in_sample']} proofs sampled).  95% proof bootstrap intervals.", "",
          "## Headline (same draws as calibration.py one-goal)", "",
          "| | all three cell measures | cosine cells |", "|---|---|---|"]
    for c in CONDS:
        L.append(f"| rho_wp {NAMES[c]} | {_f(h['all3']['rho_wp'][c]['ratio'])} {_ci(h['all3']['rho_wp'][c]['ci'])} | "
                 f"{_f(h['head']['rho_wp'][c]['ratio'])} {_ci(h['head']['rho_wp'][c]['ci'])} |")
    L.append(f"| batched / names hidden | {_f(h['all3']['paired']['ratio'])} {_ci(h['all3']['paired']['ci'])} | "
             f"{_f(h['head']['paired']['ratio'])} {_ci(h['head']['paired']['ci'])} |")
    a = h["agreement"]
    L += ["", f"Step agreement {a['agreement']:.3f} {_ci(a['agreement_ci'])}, kappa {a['kappa']:.3f} "
          f"{_ci(a['kappa_ci'])} ({a['n']:,} steps).", ""]
    titles = {"folder": "Mathlib folder", "home_area": "Home area (Claude consensus, MSC 2020)",
              "position": "Position of the earlier step (thirds of the proof)"}
    for split in ("folder", "home_area", "position"):
        L += [f"## By {titles[split].lower()}", "",
              "| group | proofs | steps | rho_wp batched | rho_wp names hidden | batched / names hidden | "
              "agreement | kappa |", "|---|---|---|---|---|---|---|---|"]
        for r in res["splits"]:
            if r["split"] != split:
                continue
            L.append(f"| {r['group']} | {r['proofs']} | {r['steps']:,} | {_f(r.get('rho_batched', np.nan))} "
                     f"{_ci([r.get('rho_batched_lo', np.nan), r.get('rho_batched_hi', np.nan)])} | "
                     f"{_f(r.get('rho_one_goal_bare', np.nan))} "
                     f"{_ci([r.get('rho_one_goal_bare_lo', np.nan), r.get('rho_one_goal_bare_hi', np.nan)])} | "
                     f"{_f(r.get('ratio', np.nan))} {_ci([r.get('ratio_lo', np.nan), r.get('ratio_hi', np.nan)])} | "
                     f"{_f(r['agreement'])} {_ci([r['agreement_lo'], r['agreement_hi']])} | "
                     f"{_f(r['kappa'])} {_ci([r['kappa_lo'], r['kappa_hi']])} |")
        L.append("")
    L += ["Agreement at the ends of the proof:", ""]
    for k, v in res["ends"].items():
        L.append(f"- {k}: {_f(v['agreement'])} {_ci(v['agreement_ci'])} ({v['n']:,} steps)")
    s = res["switches"]
    L += ["", "## Switch overlap at adjacent labelled steps", "",
          f"{s['adjacent_pairs']:,} adjacent pairs.", "", "| quantity | share | n |", "|---|---|---|"]
    for k, lab in (("switch_rate_batched", "switch rate, batched"),
                   ("switch_rate_names_hidden", "switch rate, names hidden"),
                   ("hidden_given_batched", "names hidden also switches, given a batched switch"),
                   ("batched_given_hidden", "batched also switches, given a names-hidden switch"),
                   ("same_codes_given_batched", "same two codes, given a batched switch"),
                   ("same_codes_given_hidden", "same two codes, given a names-hidden switch"),
                   ("jaccard", "both switch, given either switches")):
        L.append(f"| {lab} | {_f(s[k]['share'])} {_ci(s[k]['ci'])} | {s[k]['n']:,} |")
    p = s["proof_level"]
    L += ["", f"Proof level ({p['proofs']} proofs with two or more common steps):", "",
          "| quantity | share | n |", "|---|---|---|"]
    for k, lab in (("changes_batched", "proof changes area, batched"),
                   ("changes_names_hidden", "proof changes area, names hidden"),
                   ("hidden_given_batched", "names hidden changes area, given batched does"),
                   ("batched_given_hidden", "batched changes area, given names hidden does"),
                   ("same_area_set", "same set of areas visited"),
                   ("same_area_set_given_batched_changes", "same set of areas, given batched changes area")):
        L.append(f"| {lab} | {_f(p[k]['share'])} {_ci(p[k]['ci'])} | {p[k]['n']:,} |")
    e = res.get("expert")
    if e:
        L += ["", "## Agreement with the expert's step labels", ""]
        for subset in ("all", "sure"):
            r = e["run"][subset]
            L += [f"Items labelled in both conditions of this run ({subset}): {r['items_both']}.", "",
                  "| labelling | items | agreement |", "|---|---|---|"]
            for c in CONDS + ("consensus",):
                L.append(f"| {NAMES.get(c, 'Claude consensus')} | {r[c]['n']} | {_f(r[c]['agreement'])} "
                         f"{_ci(r[c]['ci'])} |")
            if "batched_minus_hidden" in r:
                L.append(f"| batched minus names hidden | | {_f(r['batched_minus_hidden']['diff'])} "
                         f"{_ci(r['batched_minus_hidden']['ci'])} |")
            L.append("")
        if e["context"]:
            L += ["Other labellings of the expert items (their own items, not paired with the above):", "",
                  "| labelling | items (all) | agreement (all) | items (sure) | agreement (sure) |",
                  "|---|---|---|---|---|"]
            for name, v in e["context"].items():
                L.append(f"| {name} | {v['all']['n']} | {_f(v['all']['agreement'])} {_ci(v['all']['ci'])} | "
                         f"{v['sure']['n']} | {_f(v['sure']['agreement'])} {_ci(v['sure']['ci'])} |")
    ns = res.get("names_shown")
    if ns and ns.get("steps"):
        L += ["", "## Names shown against names hidden (one goal per call both)", "",
              f"{ns['steps']:,} steps of {ns['proofs']} proofs labelled by batched, names hidden and names shown.", "",
              "| pair | agreement | kappa |", "|---|---|---|"]
        for k, v in ns["agreement"].items():
            L.append(f"| {k} | {_f(v['agreement'])} {_ci(v['agreement_ci'])} | {_f(v['kappa'])} {_ci(v['kappa_ci'])} |")
        L += ["", "| labelling | adjacent switch rate |", "|---|---|"]
        for k, v in ns["switch_rate"].items():
            L.append(f"| {k} | {_f(v['rate'])} {_ci(v['ci'])} |")
    L += ["", "Files: summary.json, splits.csv, switches.csv, expert.csv, numbers.tex."]
    return "\n".join(L) + "\n"


DIGITS = ("Zero", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine")


def _spell_digits(s: str) -> str:
    """MSC codes in macro names: "26" -> "TwoSix" (TeX control words take letters only)."""
    return re.sub(r"\d", lambda m: " " + DIGITS[int(m.group())] + " ", s)


def _macro_name(s: str) -> str:
    words = re.sub(r"[^A-Za-z]+", " ", s).split()
    return "".join(w[:1].upper() + w[1:] for w in words)


def macros(res: dict, partial: str | None) -> str:
    """\\nhc... macros for the appendix draft (three decimals; intervals as [lo, hi])."""
    def ci(v, d=2):
        return "[n/a]" if any(not np.isfinite(x) for x in v) else f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"
    h = res["headline"]
    M = {}
    M["Steps"] = f"{res['steps_common']:,}".replace(",", "{,}")
    M["Proofs"] = str(res["proofs_common"])
    M["Sampled"] = str(res["proofs_in_sample"])
    M["RatioAll"] = f"{h['all3']['paired']['ratio']:.2f}"
    M["RatioAllCI"] = ci(h["all3"]["paired"]["ci"])
    for c, tag in (("batched", "Batched"), ("one_goal_bare", "Hidden")):
        M[f"Rho{tag}"] = f"{h['all3']['rho_wp'][c]['ratio']:.2f}"
        M[f"Rho{tag}CI"] = ci(h["all3"]["rho_wp"][c]["ci"])
    M["Agree"] = f"{h['agreement']['agreement']:.2f}"
    M["AgreeCI"] = ci(h["agreement"]["agreement_ci"])
    M["Kappa"] = f"{h['agreement']['kappa']:.2f}"
    for r in res["splits"]:
        n = _macro_name(r["split"]) + _macro_name(_spell_digits(str(r["group"])))
        if np.isfinite(r.get("ratio", np.nan)):
            M[n + "Ratio"] = f"{r['ratio']:.2f}"
            M[n + "RatioCI"] = ci([r["ratio_lo"], r["ratio_hi"]])
        M[n + "Agree"] = f"{r['agreement']:.2f}"
        M[n + "AgreeCI"] = ci([r["agreement_lo"], r["agreement_hi"]])
        M[n + "Steps"] = str(r["steps"])
    s = res["switches"]
    for k in ("switch_rate_batched", "switch_rate_names_hidden", "hidden_given_batched", "batched_given_hidden",
              "same_codes_given_batched", "same_codes_given_hidden", "jaccard"):
        M["Sw" + _macro_name(k)] = f"{100 * s[k]['share']:.0f}"
        M["Sw" + _macro_name(k) + "CI"] = ci([100 * x for x in s[k]["ci"]], 0)
    for k, v in s["proof_level"].items():
        if isinstance(v, dict):
            M["Pf" + _macro_name(k)] = f"{100 * v['share']:.0f}"
            M["Pf" + _macro_name(k) + "CI"] = ci([100 * x for x in v["ci"]], 0)
    e = res.get("expert")
    if e:
        for subset in ("all", "sure"):
            r = e["run"][subset]
            M[f"ExItems{_macro_name(subset)}"] = str(r["items_both"])
            for c, tag in (("batched", "Batched"), ("one_goal_bare", "Hidden"), ("consensus", "Consensus")):
                M[f"Ex{tag}{_macro_name(subset)}"] = f"{r[c]['agreement']:.2f}"
                M[f"Ex{tag}{_macro_name(subset)}CI"] = ci(r[c]["ci"])
        for name, v in e["context"].items():
            for subset in ("all", "sure"):
                M[f"Ctx{_macro_name(name)}{_macro_name(subset)}"] = f"{v[subset]['agreement']:.2f}"
                M[f"Ctx{_macro_name(name)}{_macro_name(subset)}CI"] = ci(v[subset]["ci"])
                M[f"Ctx{_macro_name(name)}{_macro_name(subset)}N"] = str(v[subset]["n"])
    ns = res.get("names_shown")
    if ns and ns.get("steps"):
        M["ShownSteps"] = f"{ns['steps']:,}".replace(",", "{,}")
        M["ShownProofs"] = str(ns["proofs"])
        for k, v in ns["agreement"].items():
            M["ShownAgree" + _macro_name(k.replace("one_goal_bare", "hidden").replace("one_goal_shown", "shown"))] = \
                f"{v['agreement']:.2f}"
        for k, v in ns["switch_rate"].items():
            t = _macro_name(k.replace("one_goal_bare", "hidden").replace("one_goal_shown", "shown"))
            M["ShownSwitch" + t] = f"{100 * v['rate']:.1f}"
            M["ShownSwitch" + t + "CI"] = ci([100 * x for x in v["ci"]], 1)
    head = ["% Generated by python -m markov_lean.names_hidden_compare; do not edit by hand."]
    if partial:
        head.append(f"% PARTIAL: {partial}")
        head.append("\\providecommand{\\nhcPartial}{\\textbf{[PARTIAL labels; not final]}~}")
    else:
        head.append("\\providecommand{\\nhcPartial}{}")
    return "\n".join(head + [f"\\providecommand{{\\nhc{k}}}{{{v}}}" for k, v in M.items()]) + "\n"


def _group_label(split: str, g) -> str:
    if split == "home_area" and str(g).isdigit():
        from .msc import short_title
        return short_title(g)
    return str(g)


def figure(res: dict, figures: Path, partial: str | None) -> list[Path]:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    from matplotlib.ticker import MaxNLocator

    from . import style

    # the proof's most frequent consensus code: the paper calls it the dominant area
    titles = {"folder": "Mathlib folder", "home_area": "Dominant area (MSC 2020)", "position": "Place in the proof"}
    with style.context():
        fig, axes = plt.subplots(2, 3, figsize=(style.TEXT_WIDTH, 4.8))
        h = res["headline"]
        lims = {"ratio": [], "agreement": []}
        for j, split in enumerate(("folder", "home_area", "position")):
            rs = [r for r in res["splits"] if r["split"] == split and np.isfinite(r.get("ratio", np.nan))]
            y = np.arange(len(rs))[::-1]
            for i, (key, ref) in enumerate((("ratio", h["all3"]["paired"]["ratio"]),
                                            ("agreement", h["agreement"]["agreement"]))):
                ax = axes[i, j]
                v = np.array([r[key] for r in rs])
                lo = np.array([r[key + "_lo"] for r in rs])
                hi = np.array([r[key + "_hi"] for r in rs])
                lims[key] += [np.nanmin(lo), np.nanmax(hi)]
                col, mk = style.ROLE["result"]
                ax.errorbar(v, y, xerr=[v - lo, hi - v], fmt=mk, color=col, ms=3.5, lw=1, capsize=0)
                ax.axvline(ref, **style.REFERENCE_LINE)
                if key == "ratio":
                    ax.axvline(1.0, color=style.COLORS["gray_light"], lw=0.8)
                ax.set_yticks(y)
                ax.set_yticklabels([_group_label(split, r["group"]) for r in rs], fontsize=style.TICK_PT - 1)
                ax.set_ylim(-0.7, len(rs) - 0.3)
                ax.xaxis.set_major_locator(MaxNLocator(3))
                if i == 0:
                    ax.set_title(titles[split], fontsize=style.LABEL_PT - 1)
        for i, key in enumerate(("ratio", "agreement")):
            lo, hi = min(lims[key]), max(lims[key])
            pad = 0.04 * (hi - lo)
            for ax in axes[i]:
                ax.set_xlim(lo - pad, hi + pad)
        # the one-goal run hides the theorem's name and statement: "statement hidden" in the paper; the batched
        # labels are the judge's whole-proof reading (v26: named as in the text)
        axes[0, 1].set_xlabel("whole proof / statement hidden (ratio of $\\rho_{\\mathrm{wp}}$)")
        axes[1, 1].set_xlabel("step agreement")
        handles = [Line2D([], [], **style.REFERENCE_LINE),
                   Line2D([], [], color=style.COLORS["gray_light"], lw=0.8)]
        fig.legend(handles, ["all steps", "no difference (ratio 1)"], loc="lower center", ncol=2, frameon=False,
                   fontsize=style.TICK_PT - 1, bbox_to_anchor=(0.5, -0.03))
        if partial:
            fig.suptitle("PARTIAL labels: not final", color=style.COLORS["gray_dark"], fontsize=style.TICK_PT)
        # h_pad leaves room between the rows for the second row's panel letters, which are placed after the layout
        # and would otherwise run into the first row's x-axis label
        fig.tight_layout(rect=(0, 0.03, 1, 1), h_pad=2.2)
        # panel letters at the left edge of each panel's tick labels
        fig.canvas.draw()
        inv = fig.transFigure.inverted()
        for k, ax in enumerate(axes.ravel()):
            x0 = inv.transform(ax.get_tightbbox(fig.canvas.get_renderer()).p0)[0]
            y1 = inv.transform(ax.transAxes.transform((0, 1.0)))[1]
            fig.text(max(x0, 0.0), y1 + 0.012, "ABCDEF"[k], fontweight="bold", fontsize=style.LETTER_PT,
                     va="bottom", ha="left")
        out = style.save(fig, figures / "names_hidden_compare")
        out += style.check(fig, figures / "preview" / "names_hidden_compare")
        plt.close(fig)
    return out


def redraw(out: str | Path = "results/names_hidden_compare", figures: str | Path = "paper/figures") -> list[Path]:
    """Redraw the figure from the saved ``summary.json`` (no labels read); groups without a ratio are left out,
    as in the run."""
    res = json.loads((Path(out) / "summary.json").read_text())
    res["splits"] = [{k: (np.nan if v is None else v) for k, v in r.items()} for r in res["splits"]]
    return figure(res, Path(figures), res.get("partial"))


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def check_headline(res: dict, calib_summary: Path | None) -> dict | None:
    """Compare with calibration.py one-goal's summary.json (the paper loop's ingest) when given."""
    if not calib_summary or not Path(calib_summary).exists():
        return None
    s = json.loads(Path(calib_summary).read_text())["all_common"]
    mine, theirs = res["headline"]["all3"]["paired"]["ratio"], s["paired"]["all3"]["batched/one_goal_bare"]["ratio"]
    out = {"calibration_summary": str(calib_summary), "steps_match": s["steps"] == res["steps_common"],
           "ratio_calibration": theirs, "ratio_here": mine, "match": bool(abs(mine - theirs) < 1e-9)}
    if not out["match"] or not out["steps_match"]:
        raise SystemExit(f"headline differs from {calib_summary}: {out}")
    return out


def names_shown(D: dict, shown_path: str | Path, B: int = 2000, seed: int = 4) -> dict:
    """The names-shown one-goal run (``one_goal.py``, view statement) labelled a 300-proof subset of this
    sample.  On steps labelled by all three: agreement of each pair and the adjacent switch rate of each,
    which separates hiding the names from labelling one goal at a time."""
    from . import expert_labels as E

    lab = pd.read_parquet(shown_path)
    lab = lab[(lab["step"] >= 0) & lab["judge"].astype(str).str.endswith("#one_goal")]
    lab = lab.assign(proof_id=lambda d: d["proof_id"].astype(str), step=lambda d: d["step"].astype(int))
    lab = lab.drop_duplicates(KEY).assign(one_goal_shown=lambda d: d["msc"].map(E.norm_code))[KEY + ["one_goal_shown"]]
    st = D["steps"].merge(lab, on=KEY, how="left")
    cols = list(CONDS) + ["one_goal_shown"]
    sub = st[st[cols].notna().all(axis=1)].sort_values(KEY).reset_index(drop=True)
    pu, pidx = np.unique(sub["proof_id"].to_numpy(), return_inverse=True)
    P = len(pu)
    if not P:
        return {"steps": 0}
    W = np.random.default_rng(seed).multinomial(P, np.full(P, 1.0 / P), size=B).astype(float)
    out: dict = {"steps": int(len(sub)), "proofs": P, "agreement": {}, "switch_rate": {}}
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            out["agreement"][f"{a} vs {b}"] = agreement_boot(sub[a].to_numpy(str), sub[b].to_numpy(str), pidx, W)
    same = np.r_[False, sub["proof_id"].to_numpy()[1:] == sub["proof_id"].to_numpy()[:-1]]
    for c in cols:
        v = sub[c].to_numpy(str)
        sw = np.r_[False, v[1:] != v[:-1]] & same
        n = np.bincount(pidx, weights=same.astype(float), minlength=P)
        k = np.bincount(pidx, weights=sw.astype(float), minlength=P)
        out["switch_rate"][c] = {"rate": float(k.sum() / n.sum()), "ci": interval((W @ k) / (W @ n)),
                                 "pairs": int(n.sum())}
    return out


def run(labels: str, out: str, steps: str | None = None, claude_labels: str | None = None,
        expert_path: str | None = "results/calibration/expert/labels.csv", context: list[str] | None = None,
        figures: str | None = None, final: bool = False, B: int = 2000, calib_summary: str | None = None,
        shown: str | None = None, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    D = load(labels, steps, claude_labels)
    res = compare(D, B=B, log=log)
    res["labels"] = str(labels)
    res["model"] = D["sample"].get("model")
    res["run_status"] = D["run_summary"].get("status")
    uk = D["sample"].get("unit_keys")
    res["unit_keys"] = len(uk) if isinstance(uk, list) else uk
    res["headline_check"] = check_headline(res, Path(calib_summary) if calib_summary else None)
    ctx = {}
    for c in context or []:
        name, path = c.split("=", 1)
        if Path(path).exists():
            ctx[name] = Path(path)
    if expert_path and Path(expert_path).exists():
        res["expert"] = expert(D, expert_path, ctx, B=B)
    if shown and Path(shown).exists():
        res["names_shown"] = names_shown(D, shown, B=B)
    partial = None
    if not final:
        ok = (res["run_status"] or {}).get("proofs:one_goal", {}).get("ok")
        partial = (f"labels saved so far ({D['label_rows']['one_goal_bare']:,} names-hidden and "
                   f"{D['label_rows']['batched']:,} batched step labels; {ok} of {res['unit_keys']:,} requests "
                   f"answered so far).")
        (out / "PARTIAL.txt").write_text(partial + "\n")
    elif (out / "PARTIAL.txt").exists():
        (out / "PARTIAL.txt").unlink()
    res["partial"] = partial
    pd.DataFrame(res["splits"]).to_csv(out / "splits.csv", index=False)
    sw = res["switches"]
    pd.DataFrame([{"level": "step" if k != "proof_level" else "proof", "quantity": k, **v}
                  for k, v in sw.items() if isinstance(v, dict) and k != "proof_level"] +
                 [{"level": "proof", "quantity": k, **v} for k, v in sw["proof_level"].items() if isinstance(v, dict)]
                 ).to_csv(out / "switches.csv", index=False)
    if "expert" in res:
        rows = []
        for subset, r in res["expert"]["run"].items():
            for c in CONDS + ("consensus",):
                rows.append({"set": "run items", "subset": subset, "labelling": c, **r[c]})
        for name, v in res["expert"]["context"].items():
            for subset, r in v.items():
                rows.append({"set": "context", "subset": subset, "labelling": name, **r})
        pd.DataFrame(rows).to_csv(out / "expert.csv", index=False)
    (out / "summary.json").write_text(json.dumps(_jsonable(res), indent=1))
    (out / "REPORT.md").write_text(report(res, partial))
    (out / "numbers.tex").write_text(macros(res, partial))
    if figures:
        figure(res, Path(figures), partial)
    log(f"  done in {time.time() - t0:.0f}s -> {out}")
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.names_hidden_compare", description=__doc__.split("\n")[0])
    ap.add_argument("--labels", required=True, help="labels.parquet of the names-hidden run")
    ap.add_argument("--out", default="results/names_hidden_compare")
    ap.add_argument("--steps")
    ap.add_argument("--claude-labels")
    ap.add_argument("--expert", default="results/calibration/expert/labels.csv")
    ap.add_argument("--context", action="append", default=[],
                    help="NAME=labels.parquet (NAME#judge-suffix to pick one judge), other labellings of the expert items")
    ap.add_argument("--calibration-summary", help="calibration.py one-goal summary.json to check the headline against")
    ap.add_argument("--shown", help="labels.parquet of the names-shown one-goal run (one_goal.py, view statement)")
    ap.add_argument("--figures")
    ap.add_argument("--final", action="store_true", help="the run is complete: no PARTIAL marks")
    ap.add_argument("--boot", type=int, default=2000)
    a = ap.parse_args(argv)
    run(a.labels, a.out, a.steps, a.claude_labels, a.expert, a.context, a.figures, a.final, a.boot,
        a.calibration_summary, a.shown)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
