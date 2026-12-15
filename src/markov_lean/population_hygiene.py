"""Population checks on existing labels: the 2,000-proof one-goal sample without the expert's two-step proofs,
its stratification and a reweighted estimate, and the headline numbers without the subsampled long proofs.

    PYTHONPATH=src python -m markov_lean.population_hygiene --out results/reframe/population_hygiene

No API call; CPU only.  Three parts:

1. **Without the 114 expert proofs.**  The Claude one-goal run (``data/repro/claude_one_goal``) labelled 2,114
   proofs: the 2,000 proofs of the contexts sample and 114 proofs that hold only two steps of the expert sample.
   Haiku's share of proofs that change area in contexts A (whole proof), B and C, and the differences A minus B and
   A minus C, on the 2,114 proofs and on the 2,000 alone (the proofs of ``data/repro/claude_contexts``).
2. **Stratification of the 2,000.**  The sample is the first 2,000 proofs (two or more shown steps) of
   ``context_control.plan`` with seed 0: proofs are grouped by their proof label (the first judge's proof-level
   MSC label, else the most common step label; ``ollama_judge.proof_strata``), shuffled within each group, and
   taken in an interleaved order that gives each group a share of shown steps proportional to its share in the
   pilot.  The order is rebuilt here and checked against the run's proofs.  Each proof's weight is
   ``N_h / n_h`` (pilot proofs of its group over sampled proofs of its group), and Haiku's prevalence and
   ``rho_wp`` (all-three cells) in A, B and C are reweighted with it (Hajek: weighted sums over weighted sums).
3. **Without the long proofs.**  The judges were shown 48 evenly spaced steps of the 170 proofs with more than 48
   tactics.  The consensus prevalence, the trace ``rho_wp`` and the goal-tree edge ratios (raw and
   classifier-adjusted, ``tree_edges``) with and without them.

Intervals: 95% percentile bootstrap over proofs.  Outputs in ``--out``: ``REPORT.md`` and ``summary.json``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import annotation_matrix as am
from . import goal_tree as gt
from . import tree_edges as te
from .context_free import interval, proof_bootstrap

DEFAULT_OUT = "results/reframe/population_hygiene"
REPRO = Path("data/repro")
HAIKU = "claude-haiku-5-5"
CONTEXT_JUDGE = {"A": None, "B": f"{HAIKU}#one_goal", "C": f"{HAIKU}#one_goal_bare"}
MAX_SHOWN = 48


# --------------------------------------------------------------------------- shared


def pilot_steps() -> pd.DataFrame:
    from . import confound as cf

    return cf.load_pilot(REPRO / "pilot_judge_labels.parquet", REPRO / "pilot_steps.parquet", None)["steps"]


def haiku_columns(st: pd.DataFrame) -> pd.DataFrame:
    """``st`` with columns A (Haiku whole proof, the pilot labels), B and C (Haiku one goal)."""
    st = st.rename(columns={"haiku": "A"})
    for ctx in ("B", "C"):
        d = am.judge_rows(REPRO / "claude_one_goal/labels.parquet", CONTEXT_JUDGE[ctx])
        st = st.merge(d.rename(columns={"area": ctx}), on=["proof_id", "step"], how="left")
    return st.sort_values(["proof_id", "step"]).reset_index(drop=True)


def seq(st: pd.DataFrame, col: str, proofs=None) -> dict:
    d = st if proofs is None else st[st.proof_id.isin(proofs)]
    ok = d[col].notna().to_numpy()
    return am.seq_arrays(d.proof_id.to_numpy()[ok], d[col].to_numpy(object)[ok])


def prevalence(a: dict, W: np.ndarray, w: np.ndarray | None = None) -> dict:
    """Share of proofs with a switch; ``w`` per-proof weights (Hajek)."""
    w = np.ones(len(a["has"])) if w is None else w
    v = float((w * a["has"]).sum() / w.sum())
    return {"value": v, "ci": interval((W @ (w * a["has"])) / (W @ w)), "proofs": int(len(a["has"]))}


def paired_prev(a: dict, b: dict, n_boot: int, seed: int) -> dict:
    """A minus B on the proofs both cover."""
    ia, ib = pd.Index(a["ids"]), pd.Index(b["ids"])
    common = ia.intersection(ib)
    d = a["has"][ia.get_indexer(common)] - b["has"][ib.get_indexer(common)]
    W = proof_bootstrap(len(common), n_boot, seed)
    return {"value": float(d.mean()), "ci": interval((W @ d) / W.sum(1)), "proofs": int(len(common))}


# --------------------------------------------------------------------------- part 1


def part_expert_proofs(st: pd.DataFrame, n_boot: int, seed: int) -> dict:
    ctx = am.judge_rows(REPRO / "claude_contexts/labels.parquet", f"{HAIKU}#neighbours_bare")
    p2000 = set(ctx.proof_id)
    p2114 = set(st.loc[st.B.notna(), "proof_id"])
    out = {"proofs_one_goal": len(p2114), "proofs_contexts": len(p2000), "extra": len(p2114 - p2000),
           "extra_labelled_steps_max": int(st[st.proof_id.isin(p2114 - p2000)].groupby("proof_id").B.count().max())}
    # the contrasts are on the same steps: the whole-proof labels of the steps that have one-goal labels (the 114
    # expert-sample proofs have two such steps each; the 2,000 proofs have one-goal labels on every step)
    shared = st[st.B.notna() & st.C.notna()]
    for name, pop in (("2114", p2114), ("2000", p2000)):
        r = {}
        arrays = {c: seq(shared, c, pop) for c in ("A", "B", "C")}
        W = proof_bootstrap(len(arrays["A"]["has"]), n_boot, seed)
        for c, a in arrays.items():
            Wc = W if len(a["has"]) == W.shape[1] else proof_bootstrap(len(a["has"]), n_boot, seed)
            r[c] = prevalence(a, Wc)
        for c in ("B", "C"):
            r[f"A_minus_{c}"] = paired_prev(arrays["A"], arrays[c], n_boot, seed)
        out[name] = r
    return out


# --------------------------------------------------------------------------- part 2


def strata_and_sample(steps_path=REPRO / "pilot_steps.parquet", labels_path=REPRO / "pilot_judge_labels.parquet"):
    """Proof group of every pilot proof and the 2,000-proof order of the context runs."""
    from . import judge as J
    from . import nim_context_control as ncc
    from . import ollama_judge as oj

    steps = J._read_table(str(steps_path)).assign(proof_id=lambda d: d["proof_id"].astype(str))
    labels = J._read_table(str(labels_path))
    cfg = J.load_config(J.DEFAULT_CONFIG)
    strata = oj.proof_strata(steps, labels, "label")
    order = [p.proof_id for p in ncc.sample_proofs(steps, labels, cfg, 2000, 0)]
    eligible = {p.proof_id for p in J.proofs_from_steps(steps, cfg.max_steps_per_proof, cfg.max_state_chars)
                if len(p.steps) >= 2}
    return strata, order, eligible


def rho_weighted(st: pd.DataFrame, col: str, proofs: set, weight: dict, n_boot: int, seed: int) -> dict:
    """``rho_wp`` (all-three cells) of ``col`` on ``proofs``, unweighted and with per-proof weights."""
    from . import confound as cf

    d = st[st.proof_id.isin(proofs)].reset_index(drop=True)
    M = cf.build_matrices(d, log=lambda *_: None)
    r = am.rho_parts(d, d[col].to_numpy(object), M, cells=("all3",), B=n_boot, seed=seed)
    A, F, W = r["all3"]["_A"], r["all3"]["_F"], r["W"]
    w = np.array([weight[str(p)] for p in r["proof_ids"]], float)
    return {"unweighted": float(A.sum() / F.sum()), "unweighted_ci": interval((W @ A) / (W @ F)),
            "weighted": float((w * A).sum() / (w * F).sum()), "weighted_ci": interval((W @ (w * A)) / (W @ (w * F))),
            "proofs": int(r["P"]), "_A": A, "_F": F, "_ids": r["proof_ids"], "_w": w, "_W": W}


def part_strata(st: pd.DataFrame, n_boot: int, seed: int, log=print) -> dict:
    strata, order, eligible = strata_and_sample()
    ctx = am.judge_rows(REPRO / "claude_contexts/labels.parquet", f"{HAIKU}#neighbours_bare")
    run = set(ctx.proof_id)
    sample = set(order)
    log(f"  rebuilt sample: {len(sample)} proofs, {len(sample & run)} in the context run ({len(run)})")
    pop = pd.Series({p: strata.get(p, "unknown") for p in eligible})
    N = pop.value_counts()
    n = pop[pop.index.isin(sample)].value_counts()
    weight = {p: float(N[h] / n[h]) for p, h in pop.items() if p in sample}
    wv = np.array(list(weight.values()))
    out = {"rebuilt_matches_run": sample == run, "groups": int(len(N)), "groups_sampled": int(len(n)),
           "eligible_proofs": int(len(pop)), "sampled": int(len(sample)),
           "weight_min": float(wv.min()), "weight_max": float(wv.max()),
           "weight_cv": float(wv.std() / wv.mean()),
           "effective_n": float(wv.sum() ** 2 / (wv ** 2).sum()),
           "group_table": [{"group": h, "pilot": int(N[h]), "sampled": int(n.get(h, 0))} for h in N.index]}
    for c in ("A", "B", "C"):
        a = seq(st, c, sample)
        w = np.array([weight[str(p)] for p in a["ids"]], float)
        W = proof_bootstrap(len(w), n_boot, seed)
        out[f"prevalence_{c}"] = {"unweighted": prevalence(a, W), "weighted": prevalence(a, W, w)}
    rr = {c: rho_weighted(st, c, sample, weight, n_boot, seed) for c in ("A", "B", "C")}
    for c in ("B", "C"):
        a, b = rr["A"], rr[c]
        ids = pd.Index(a["_ids"]).intersection(pd.Index(b["_ids"]))
        ia, ib = pd.Index(a["_ids"]).get_indexer(ids), pd.Index(b["_ids"]).get_indexer(ids)
        w = a["_w"][ia]
        W = proof_bootstrap(len(ids), n_boot, seed)

        def ratio(ww, Wm):
            return ((Wm @ (ww * a["_A"][ia])) / (Wm @ (ww * a["_F"][ia]))) / \
                ((Wm @ (ww * b["_A"][ib])) / (Wm @ (ww * b["_F"][ib])))

        one = np.ones((1, len(ids)))
        out[f"rho_A_over_{c}"] = {"unweighted": float(ratio(np.ones(len(ids)), one)[0]),
                                  "unweighted_ci": interval(ratio(np.ones(len(ids)), W)),
                                  "weighted": float(ratio(w, one)[0]), "weighted_ci": interval(ratio(w, W))}
    out["rho"] = {c: {k: v for k, v in r.items() if not k.startswith("_")} for c, r in rr.items()}
    return out


# --------------------------------------------------------------------------- part 3


def tree_ratios(st: pd.DataFrame, cls_lab: np.ndarray, n_boot: int, seed: int, log=print) -> dict:
    """Tree-edge, sibling and trace-neighbour ratios of ``tree_edges`` on the steps ``st``."""
    from . import confound as cf

    T = gt.build_tree(st, lambda *_: None)
    LT = gt.LabelledTree(T, st.consensus.to_numpy(object))
    depth, _ = te.depth_and_size(LT)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    M = cf.build_matrices(st, lambda *_: None)
    content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    sw = (LT.y[i] != LT.y[j]).astype(np.int8)
    cy = pd.factorize(np.asarray(cls_lab, dtype=object)[LT.rows].astype(str))[0]
    cls_sw = (cy[i] != cy[j]).astype(np.int8)
    W = proof_bootstrap(LT.P, n_boot, seed)
    m = te.pair_types(LT, i, j, d, sib, lag, tr, depth)
    out = {"proofs": int(LT.P)}
    for key, adj in (("edge", m["edge"]), ("siblings", m["C"]), ("trace_nonedge", m["F"])):
        r = te.stacked_ratio(key, adj, m["far"], sw, cls_sw, cell, proof, LT.P, W)
        out[key] = {k: r[k] for k in ("rho", "rho_ci", "calibrated", "calibrated_ci", "pairs")}
    tf = tr & (lag >= gt.FAR_MIN)
    r = te.stacked_ratio("trace", tr & (lag == 1), tf, sw, cls_sw, cell, proof, LT.P, W)
    out["trace"] = {k: r[k] for k in ("rho", "rho_ci", "calibrated", "calibrated_ci", "pairs")}
    return out


def part_long(n_boot: int, seed: int, log=print) -> dict:
    from .goal_focus import classifier_labels, load

    st = load(gt.DEFAULT_LABELS, gt.DEFAULT_STEPS)
    n = st.groupby("proof_id").size()
    long_ids = set(n[n > MAX_SHOWN].index)
    log(f"  {len(long_ids)} proofs with more than {MAX_SHOWN} tactics")
    out = {"long_proofs": len(long_ids)}
    cls_all = classifier_labels(st, seed, lambda *_: None)
    keep = ~st.proof_id.isin(long_ids).to_numpy()
    for name, rows in (("all", np.ones(len(st), bool)), ("without_long", keep)):
        s = st[rows].reset_index(drop=True)
        a = seq(s, "consensus")
        W = proof_bootstrap(len(a["has"]), n_boot, seed)
        r = {"prevalence": prevalence(a, W), "off_main_steps": float(a["off"].sum() / a["L"].sum())}
        log(f"  tree ratios, {name}")
        r["tree"] = tree_ratios(s, cls_all[rows], n_boot, seed, log)
        out[name] = r
    return out


# --------------------------------------------------------------------------- report


def _iv(r, k="value", d=3, pct=False):
    f = 100 if pct else 1
    dd = 1 if pct else d
    ci = r.get(k + "_ci") if k != "value" else r.get("ci")
    v = r[k]
    return f"{v * f:.{dd}f} [{ci[0] * f:.{dd}f}, {ci[1] * f:.{dd}f}]"


def markdown(S: dict) -> str:
    L = ["# Population checks on existing labels", "", f"Command: `{S['command']}`. No API call. "
         f"{S['n_boot']} bootstrap resamples over proofs, seed {S['seed']}; {S['seconds']:.0f} s.", ""]
    p = S["expert_proofs"]
    L += ["## 1. The one-goal sample without the expert's two-step proofs", "",
          f"{p['proofs_one_goal']} proofs in the Haiku one-goal run, {p['proofs_contexts']} in the contexts run; "
          f"the {p['extra']} others hold at most {p['extra_labelled_steps_max']} one-goal labels each. All three label "
          "sets are read on the steps that have one-goal labels.", "",
          "| population | A whole (%) | B one goal (%) | C no statement (%) | A minus B (points) "
          "| A minus C (points) |",
          "|---|---|---|---|---|---|"]
    for pop in ("2114", "2000"):
        r = p[pop]
        L.append(f"| {pop} proofs | {_iv(r['A'], pct=True)} | {_iv(r['B'], pct=True)} | {_iv(r['C'], pct=True)} | "
                 f"{_iv(r['A_minus_B'], pct=True)} | {_iv(r['A_minus_C'], pct=True)} |")
    s = S["strata"]
    L += ["", "## 2. Stratification of the 2,000 proofs and a reweighted estimate", "",
          f"Rebuilt order matches the run's proofs: {s['rebuilt_matches_run']}. {s['eligible_proofs']} pilot proofs "
          f"with two or more shown steps in {s['groups']} proof-label groups; {s['sampled']} sampled from "
          f"{s['groups_sampled']} groups. Weights N_h / n_h from {s['weight_min']:.2f} to {s['weight_max']:.2f} "
          f"(coefficient of variation {s['weight_cv']:.2f}; effective sample size {s['effective_n']:.0f}).", "",
          "| Haiku context | prevalence (%) | reweighted (%) | rho_wp | reweighted rho_wp |", "|---|---|---|---|---|"]
    for c in ("A", "B", "C"):
        pv, rh = s[f"prevalence_{c}"], s["rho"][c]
        L.append(f"| {c} | {_iv(pv['unweighted'], pct=True)} | {_iv(pv['weighted'], pct=True)} | "
                 f"{_iv(rh, 'unweighted')} | {_iv(rh, 'weighted')} |")
    for c in ("B", "C"):
        r = s[f"rho_A_over_{c}"]
        L.append(f"| A / {c} | | | {_iv(r, 'unweighted')} | {_iv(r, 'weighted')} |")
    L += ["", "| proof-label group | pilot proofs | sampled |", "|---|---|---|"]
    L += [f"| {g['group']} | {g['pilot']} | {g['sampled']} |" for g in s["group_table"]]
    lg = S["long"]
    L += ["", f"## 3. Without the {lg['long_proofs']} long proofs (more than {MAX_SHOWN} tactics)", "",
          "| population | proofs | prevalence (%) | trace rho_wp | tree edges | tree edges, adjusted | siblings | "
          "trace, not edge |", "|---|---|---|---|---|---|---|---|"]
    for name in ("all", "without_long"):
        r = lg[name]
        t = r["tree"]
        L.append(f"| {name} | {r['prevalence']['proofs']} | {_iv(r['prevalence'], pct=True)} | "
                 f"{_iv(t['trace'], 'rho')} | {_iv(t['edge'], 'rho')} | {_iv(t['edge'], 'calibrated')} | "
                 f"{_iv(t['siblings'], 'rho')} | {_iv(t['trace_nonedge'], 'rho')} |")
    L += ["", "Notes:", "",
          "- Part 3 refits the goal-similarity cells on each population (as tree_edges does on the full one); the "
          "classifier labels are the full population's cross-fitted labels.",
          "- Part 2's weights are the inverse of the sampled share of each proof-label group; the order allocates "
          "shown steps, not proofs, in proportion, so groups of long proofs carry fewer proofs per step."]
    return "\n".join(L) + "\n"


def run(out=DEFAULT_OUT, n_boot: int = 1000, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = haiku_columns(pilot_steps())
    log("part 1: without the expert's two-step proofs")
    S = {"command": f"PYTHONPATH=src python -m markov_lean.population_hygiene --out {out} --n-boot {n_boot} "
                    f"--seed {seed}", "n_boot": n_boot, "seed": seed}
    S["expert_proofs"] = part_expert_proofs(st, n_boot, seed)
    log("part 2: stratification")
    S["strata"] = part_strata(st, n_boot, seed, log)
    log("part 3: without the long proofs")
    S["long"] = part_long(n_boot, seed, log)
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(te._jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    log(f"wrote {out} ({S['seconds']:.0f}s)")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.out, a.n_boot, a.seed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
