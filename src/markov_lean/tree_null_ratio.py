"""The goal-tree edge ratio measured against its goal-preserving relabel baseline, and split by prompt adjacency.

    PYTHONPATH=src python -m markov_lean.tree_null_ratio --out results/reframe/tree_null_ratio

No API call; existing labels only (``data/repro``).  Reuses the goal tree of ``goal_tree``, the pairs, cells,
matched ratio (``tree_edges.Matched``) and relabel permutation (``tree_edges.permute_within``) of ``tree_edges``.

**Tree-edge ratio.**  As in ``tree_edges``: the switch rate on tree edges (a labelled step and its nearest labelled
ancestor, joined by real links) over the switch rate of pairs 3 to 10 tree edges apart, compared inside the same
proof and goal-similarity cell.

**Relabel baseline.**  Within each proof, the area labels are permuted among labelled steps that share a tree depth
and a goal-similarity bin (``tree_edges`` section 2).  The baseline is the tree-edge ratio expected under this
permutation, ``sum_p A0_p / sum_p F0_p``, where ``A0_p`` and ``F0_p`` are proof ``p``'s permutation means of the
adjacent switches and of the matched expectation from reference pairs.  The *baseline-relative ratio* is the
observed tree-edge ratio over this baseline.

**Interval for the baseline-relative ratio.**  Permutation groups and matching strata both lie inside one proof, so
the permutation expectation of a proof's parts depends on that proof alone, and the baseline of any resample of
proofs is the resample-weighted sum of the per-proof expectations.  Recomputing the permutation baseline inside each
bootstrap resample therefore gives the same quantity as reweighting the per-proof permutation means with the same
resample weights as the observed parts; the two differ only by Monte Carlo error in the per-proof means.  The
module uses the reweighting (paired) form, with 2,000 resamples of proofs, and reports the Monte Carlo standard
error of the baseline (standard deviation of the per-permutation ratios over the square root of their number).
``tests/test_tree_null_ratio.py`` checks the additivity this rests on.

**Prompt adjacency.**  The whole-proof judges saw an even sample of at most 48 steps of each proof, in trace order
(``judge.proofs_from_steps``).  A tree edge is *prompt-adjacent* when its parent and child are consecutive among the
shown steps, so that the prompt puts them side by side, and *not prompt-adjacent* otherwise.  The tree-edge ratio
is reported for each part (both against the same reference pairs), and once more for the non-adjacent part against
reference pairs that are themselves not prompt-adjacent.  One-goal contexts saw one goal per request; for them the
split uses the same whole-proof prompt positions, so the one-goal rows show what the two parts give when the judge
saw neither neighbour.

**Samples.**  (1) Consensus labels of the two Claude judges on all pilot proofs; a goal-only classifier
(``goal_focus.classifier_labels``) gives the calibrated ratio.  (2) The 2,000-proof context sample of
``tree_edges_contexts --set de``: Claude Haiku 5.5 on the same steps in three contexts, A whole proof, B one goal
with the statement shown, C one goal with name and statement hidden.  Only steps that carry a label in all three
contexts enter, so pairs, cells and permutation groups are identical across the three, and the A against B and A
against C contrasts are paired over proofs.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``ratios.csv`` (one row per labelling and pair set) and
``contrasts.csv``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from . import goal_tree as gt
from . import judge as jd
from . import tree_edges as te
from .context_free import interval, proof_bootstrap
from .goal_focus import classifier_labels, load

DEFAULT_OUT = "results/reframe/tree_null_ratio"
HAIKU = "claude-haiku-5-5"
COG = "data/repro/claude_one_goal/labels.parquet"
CTX = "data/repro/claude_contexts/labels.parquet"
CONTEXTS = (("A", "whole proof", None), ("B", "one goal, statement shown", f"{HAIKU}#one_goal"),
            ("C", "one goal, name and statement hidden", f"{HAIKU}#one_goal_bare"))
PAIR_SETS = (("edge", "all tree edges"), ("edge_adj", "prompt-adjacent tree edges"),
             ("edge_nonadj", "tree edges not prompt-adjacent"),
             ("edge_nonadj_refnonadj", "tree edges not prompt-adjacent, reference pairs not prompt-adjacent"),
             ("edge_gap2", "tree edges 2 shown steps apart"), ("edge_gap3_5", "tree edges 3 to 5 shown steps apart"),
             ("edge_gap6", "tree edges 6 or more shown steps apart"))
MAX_SHOWN = 48


# --------------------------------------------------------------------------- prompt positions


def prompt_positions(st: pd.DataFrame, max_steps: int = MAX_SHOWN) -> np.ndarray:
    """Position of each step among the steps the whole-proof prompt showed (``judge._even_sample`` per proof, in
    trace order); -1 for a step that was not shown.  ``st`` is sorted by proof and step."""
    pos = np.full(len(st), -1, np.int64)
    start = 0
    for n in st.groupby("proof_id", sort=False).size().to_numpy():
        keep = jd._even_sample(int(n), max_steps)
        pos[start + np.asarray(keep, np.int64)] = np.arange(len(keep))
        start += n
    return pos


# --------------------------------------------------------------------------- structure


class Structure:
    """Labelled goal tree, pairs, cells, permutation groups and one ``tree_edges.Matched`` per pair set, for a fixed
    set of labelled steps; labellings of those steps are then compared on identical pairs."""

    def __init__(self, st: pd.DataFrame, T: pd.DataFrame, labelled: np.ndarray, shown_pos: np.ndarray, n_boot: int,
                 seed: int, M: dict | None = None, log=print):
        LT = gt.LabelledTree(T, np.where(labelled, "x", None))
        depth, _ = te.depth_and_size(LT)
        i, j, d, sib, lag, tr = gt.union_pairs(LT)
        M = cf.build_matrices(st, log) if M is None else M
        content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
        cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
        proof = LT.pidx[i]
        m = te.pair_types(LT, i, j, d, sib, lag, tr, depth)
        pos = shown_pos[LT.rows]
        if (pos < 0).any():
            raise ValueError("every labelled step must be one the whole-proof prompt showed")
        gap = pos[j] - pos[i]
        edge, far = m["edge"], m["far"]
        far_nonadj = far & (gap != 1)
        masks = {"edge": (edge, far), "edge_adj": (edge & (gap == 1), far), "edge_nonadj": (edge & (gap > 1), far),
                 "edge_nonadj_refnonadj": (edge & (gap > 1), far_nonadj),
                 "edge_gap2": (edge & (gap == 2), far), "edge_gap3_5": (edge & (gap >= 3) & (gap <= 5), far),
                 "edge_gap6": (edge & (gap >= 6), far)}
        self.stats = {}
        for k, (a, f) in masks.items():
            ia, jf = np.flatnonzero(a), np.flatnonzero(f)
            self.stats[k] = te.Matched(i[ia], j[ia], i[jf], j[jf], cell[ia], cell[jf], proof[ia], proof[jf], LT.P)
        jb = te.step_similarity_bin(LT, content)
        D1 = int(depth.max()) + 1
        self.groups = (LT.pidx.astype(np.int64) * D1 + depth) * 6 + jb
        self.LT, self.P, self.rows = LT, LT.P, LT.rows
        self.W = proof_bootstrap(LT.P, n_boot, seed)
        self.counts = {"labelled_steps": int(len(LT.rows)), "proofs": int(LT.P), "tree_edges": int(edge.sum()),
                       "reference_pairs": int(far.sum()),
                       "reference_pairs_prompt_adjacent": int((far & (gap == 1)).sum()),
                       **{f"pairs_{k}": int(a.sum()) for k, (a, _) in masks.items()},
                       **{f"matched_{k}": int(s.n_matched) for k, s in self.stats.items()}}

    def codes(self, labels: np.ndarray) -> np.ndarray:
        """Integer area codes of a labelling (one entry per ``st`` row) on the labelled rows."""
        lab = np.asarray(labels, dtype=object)[self.rows]
        if pd.isna(pd.Series(lab)).any():
            raise ValueError("the labelling must cover every labelled step")
        return pd.factorize(lab.astype(str))[0]


# --------------------------------------------------------------------------- one labelling


def parts(S: Structure, y: np.ndarray, n_perm: int, seed: int) -> dict:
    """Observed per-proof parts, per-proof permutation means and per-permutation ratios for every pair set."""
    obs = {k: m.parts(y) for k, m in S.stats.items()}
    acc = {k: [np.zeros(S.P), np.zeros(S.P)] for k in S.stats}
    draws = {k: np.empty(n_perm) for k in S.stats}
    rng = np.random.default_rng(seed)
    for p in range(n_perm):
        yp = te.permute_within(y, S.groups, rng)
        for k, m in S.stats.items():
            A, F = m.parts(yp)
            acc[k][0] += A
            acc[k][1] += F
            draws[k][p] = A.sum() / F.sum() if F.sum() > 0 else np.nan
    null = {k: (v[0] / n_perm, v[1] / n_perm) for k, v in acc.items()}
    return {"obs": obs, "null": null, "draws": draws}


def summarise(S: Structure, P: dict, W: np.ndarray, cls: dict | None = None) -> dict:
    out = {}
    for k, _ in PAIR_SETS:
        A1, F1 = P["obs"][k]
        A0, F0 = P["null"][k]
        rho, base = A1.sum() / F1.sum(), A0.sum() / F0.sum()
        b1, b0 = te.boot_ratio(W, A1, F1), te.boot_ratio(W, A0, F0)
        dr = P["draws"][k]
        dr = dr[np.isfinite(dr)]
        r = {"pairs": S.counts[f"pairs_{k}"], "matched_pairs": S.counts[f"matched_{k}"],
             "rho": float(rho), "rho_ci": interval(b1),
             "baseline": float(base), "baseline_mc_se": float(dr.std(ddof=1) / np.sqrt(len(dr))),
             "baseline_draw_spread": interval(dr),
             "over_baseline": float(rho / base), "over_baseline_ci": interval(b1 / b0),
             "minus_baseline": float(rho - base), "minus_baseline_ci": interval(b1 - b0)}
        if cls is not None:
            Ac, Fc = cls["obs"][k]
            bc = te.boot_ratio(W, Ac, Fc)
            r["classifier_rho"] = float(Ac.sum() / Fc.sum())
            r["classifier_rho_ci"] = interval(bc)
            r["calibrated"] = float(rho / r["classifier_rho"])
            r["calibrated_ci"] = interval(b1 / bc)
        out[k] = r
    # adjacent against non-adjacent tree edges, same labelling and proofs
    out["nonadj_over_adj"] = ratio_of_ratios(P, P, "edge_nonadj", "edge_adj", W)
    return out


def _rel(P: dict, k: str, W: np.ndarray, baseline: bool):
    A1, F1 = P["obs"][k]
    v = A1.sum() / F1.sum()
    b = te.boot_ratio(W, A1, F1)
    if baseline:
        A0, F0 = P["null"][k]
        v, b = v / (A0.sum() / F0.sum()), b / te.boot_ratio(W, A0, F0)
    return v, b


def ratio_of_ratios(P1: dict, P0: dict, k1: str, k0: str, W: np.ndarray) -> dict:
    """Raw and baseline-relative ratio of pair set ``k1`` under ``P1`` over pair set ``k0`` under ``P0``, with
    paired proof-bootstrap intervals (same resample weights for both)."""
    out = {}
    for name, base in (("raw", False), ("over_baseline", True)):
        v1, b1 = _rel(P1, k1, W, base)
        v0, b0 = _rel(P0, k0, W, base)
        out[name] = {"ratio": float(v1 / v0), "ratio_ci": interval(b1 / b0),
                     "difference": float(v1 - v0), "difference_ci": interval(b1 - b0)}
    return out


# --------------------------------------------------------------------------- inputs


def context_labels(st: pd.DataFrame, pilot: str, cog: str, ctx: str) -> tuple[dict, np.ndarray]:
    """Haiku's A, B and C labels per ``st`` row on the 2,000-proof context sample, and the mask of steps labelled
    in all three contexts."""
    x = pd.read_parquet(ctx)
    proofs = set(x.loc[x.judge == f"{HAIKU}#neighbours_bare", "proof_id"].astype(str)) & set(
        x.loc[x.judge == f"{HAIKU}#premises_bare", "proof_id"].astype(str))
    c = pd.read_parquet(cog)
    p = pd.read_parquet(pilot)
    key = pd.MultiIndex.from_arrays([st.proof_id.astype(str), st.step.astype("int64")])
    labs, mask = {}, np.isin(st.proof_id.astype(str).to_numpy(), list(proofs))
    for code, _, tag in CONTEXTS:
        d = p[p.judge == HAIKU] if tag is None else c[c.judge == tag]
        d = d[d.proof_id.astype(str).isin(proofs) & d.msc.notna()]
        s = pd.Series(d.msc.astype(str).to_numpy(),
                      index=pd.MultiIndex.from_arrays([d.proof_id.astype(str), d.step.astype("int64")]))
        s = s[~s.index.duplicated()]
        v = s.reindex(key).to_numpy(object)
        labs[code] = v
        mask &= pd.notna(v) & (pd.Series(v).astype(str).str.len() > 0).to_numpy()
    return labs, mask


# --------------------------------------------------------------------------- run


def run(labels=gt.DEFAULT_LABELS, steps=gt.DEFAULT_STEPS, out=DEFAULT_OUT, cog=COG, ctx=CTX, *, n_boot: int = 2000,
        n_perm: int = 200, seed: int = 0, classifier: bool = True, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)

    def say(msg):
        log(f"[{time.time() - t0:.0f}s] {msg}")

    st = load(labels, steps)
    say(f"{len(st)} steps, {st.proof_id.nunique()} proofs")
    T = gt.build_tree(st, say)
    pos = prompt_positions(st)
    M = cf.build_matrices(st, say)
    R: dict = {"n_boot": n_boot, "n_perm": n_perm, "seed": seed}
    # ---- consensus, all pilot proofs
    say("consensus structure")
    Sc = Structure(st, T, st.consensus.notna().to_numpy(), pos, n_boot, seed, M, say)
    yc = Sc.codes(st.consensus.to_numpy(object))
    Pc = parts(Sc, yc, n_perm, seed)
    say("consensus permutations done")
    cls = None
    if classifier:
        say("cross-fitting the goal-only classifier")
        lab = classifier_labels(st, seed, say)
        yk = Sc.codes(lab)
        cls = {"obs": {k: m.parts(yk) for k, m in Sc.stats.items()}}
    R["consensus"] = {"counts": Sc.counts, **summarise(Sc, Pc, Sc.W, cls)}
    # ---- Haiku contexts, 2,000-proof sample
    say("context labels")
    labs, mask = context_labels(st, labels, cog, ctx)
    Sx = Structure(st, T, mask, pos, n_boot, seed, M, say)
    PX = {}
    R["contexts"] = {"counts": Sx.counts}
    for code, name, _ in CONTEXTS:
        PX[code] = parts(Sx, Sx.codes(labs[code]), n_perm, seed)
        R["contexts"][code] = {"name": name, **summarise(Sx, PX[code], Sx.W)}
        say(f"context {code} done")
    con = {}
    for other in ("B", "C"):
        for k in ("edge", "edge_adj", "edge_nonadj"):
            con[f"A_over_{other}_{k}"] = ratio_of_ratios(PX["A"], PX[other], k, k, Sx.W)
    R["contexts"]["contrasts"] = con
    # ---- two further labellings that separate the judge from the sample (no contrasts, no classifier)
    say("extra labellings")
    in_ctx = np.isin(st.proof_id.astype(str).to_numpy(), np.unique(st.proof_id.to_numpy()[mask]).astype(str))
    hk, sn = st.haiku.to_numpy(object), st.sonnet.to_numpy(object)
    extra = {"consensus_ctx": ("consensus, context-sample proofs", st.consensus.notna().to_numpy() & in_ctx,
                               st.consensus.to_numpy(object)),
             "haiku_all": ("Haiku whole proof, all pilot proofs", pd.notna(hk), hk),
             "sonnet_all": ("Sonnet whole proof, all pilot proofs", pd.notna(sn), sn)}
    R["extra"] = {}
    for key, (name, msk, lab) in extra.items():
        Se = Structure(st, T, msk, pos, n_boot, seed, M, say)
        R["extra"][key] = {"name": name, "counts": Se.counts,
                           **summarise(Se, parts(Se, Se.codes(lab), n_perm, seed), Se.W)}
    R["command"] = (f"PYTHONPATH=src python -m markov_lean.tree_null_ratio --out {out} --n-boot {n_boot} "
                    f"--n-perm {n_perm} --seed {seed}" + ("" if classifier else " --skip-classifier"))
    R["seconds"] = time.time() - t0
    write(R, out)
    say(f"wrote {out}")
    return R


# --------------------------------------------------------------------------- report


def _ci(v, d=3):
    return "[n/a]" if v is None or not np.all(np.isfinite(v)) else f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def rows_table(R: dict) -> pd.DataFrame:
    rows = []
    blocks = [("consensus", "consensus (all pilot proofs)", R["consensus"])]
    blocks += [(f"haiku_{c}", f"Haiku {c}, {R['contexts'][c]['name']} (2,000 proofs)", R["contexts"][c])
               for c, _, _ in CONTEXTS]
    blocks += [(k, v["name"], v) for k, v in R.get("extra", {}).items()]
    for key, name, B in blocks:
        for k, pname in PAIR_SETS:
            r = B[k]
            row = {"labelling": key, "labelling_name": name, "pair_set": k, "pair_set_name": pname,
                   "pairs": r["pairs"], "matched_pairs": r["matched_pairs"], "rho": r["rho"],
                   "rho_lo": r["rho_ci"][0], "rho_hi": r["rho_ci"][1], "baseline": r["baseline"],
                   "baseline_mc_se": r["baseline_mc_se"], "over_baseline": r["over_baseline"],
                   "over_baseline_lo": r["over_baseline_ci"][0], "over_baseline_hi": r["over_baseline_ci"][1]}
            if "calibrated" in r:
                row.update(calibrated=r["calibrated"], calibrated_lo=r["calibrated_ci"][0],
                           calibrated_hi=r["calibrated_ci"][1])
            rows.append(row)
    return pd.DataFrame(rows)


def contrasts_table(R: dict) -> pd.DataFrame:
    rows = []
    for key, name, c in [("consensus", "consensus", R["consensus"]["nonadj_over_adj"])] + [
            (f"haiku_{x}", f"Haiku {x}", R["contexts"][x]["nonadj_over_adj"]) for x, _, _ in CONTEXTS] + [
            (k, v["name"], v["nonadj_over_adj"]) for k, v in R.get("extra", {}).items()]:
        for kind, v in c.items():
            rows.append({"contrast": f"{name}: not prompt-adjacent over prompt-adjacent tree edges", "labelling": key,
                         "scale": kind, "ratio": v["ratio"], "ratio_lo": v["ratio_ci"][0],
                         "ratio_hi": v["ratio_ci"][1], "difference": v["difference"],
                         "difference_lo": v["difference_ci"][0], "difference_hi": v["difference_ci"][1]})
    for k, c in R["contexts"]["contrasts"].items():
        for kind, v in c.items():
            rows.append({"contrast": k, "labelling": "haiku", "scale": kind, "ratio": v["ratio"],
                         "ratio_lo": v["ratio_ci"][0], "ratio_hi": v["ratio_ci"][1], "difference": v["difference"],
                         "difference_lo": v["difference_ci"][0], "difference_hi": v["difference_ci"][1]})
    return pd.DataFrame(rows)


def markdown(R: dict) -> str:
    C, X = R["consensus"], R["contexts"]
    L = ["# Tree-edge ratio against its relabel baseline, and by prompt adjacency", "",
         f"Command: `{R['command']}` ({R['seconds']:.0f} s). No API call; existing labels only. "
         f"{R['n_boot']} bootstrap resamples over proofs, {R['n_perm']} label permutations within proof, tree depth "
         f"and goal-similarity bin, seed {R['seed']}.", "",
         f"Consensus sample: {C['counts']['labelled_steps']} labelled steps in {C['counts']['proofs']} proofs, "
         f"{C['counts']['tree_edges']} tree edges ({C['counts']['pairs_edge_adj']} prompt-adjacent), "
         f"{C['counts']['reference_pairs']} reference pairs ({C['counts']['reference_pairs_prompt_adjacent']} "
         f"prompt-adjacent).", "",
         f"Context sample: {X['counts']['labelled_steps']} steps labelled in contexts A, B and C in "
         f"{X['counts']['proofs']} proofs, {X['counts']['tree_edges']} tree edges "
         f"({X['counts']['pairs_edge_adj']} prompt-adjacent).", "",
         "## Ratios", "",
         "rho: tree-edge matched ratio against pairs 3 to 10 tree edges apart (same proof and goal-similarity cell). "
         "baseline: the same ratio expected when labels are permuted within proof, tree depth and similarity bin "
         "(Monte Carlo standard error in brackets). over baseline: rho / baseline, paired proof bootstrap.", "",
         "| labelling | pairs | tree edges | rho [95%] | baseline (MC se) | over baseline [95%] | calibrated [95%] |",
         "|---|---|---:|---|---|---|---|"]
    T = rows_table(R)
    for _, r in T.iterrows():
        cal = (f"{r.calibrated:.3f} [{r.calibrated_lo:.3f}, {r.calibrated_hi:.3f}]"
               if "calibrated" in r and pd.notna(r.get("calibrated")) else "")
        L.append(f"| {r.labelling_name} | {r.pair_set_name} | {r.pairs} | {r.rho:.3f} [{r.rho_lo:.3f}, "
                 f"{r.rho_hi:.3f}] | {r.baseline:.3f} ({r.baseline_mc_se:.4f}) | {r.over_baseline:.3f} "
                 f"[{r.over_baseline_lo:.3f}, {r.over_baseline_hi:.3f}] | {cal} |")
    L += ["", "## Contrasts (paired over proofs)", "",
          "| contrast | scale | ratio [95%] | difference [95%] |", "|---|---|---|---|"]
    for _, r in contrasts_table(R).iterrows():
        L.append(f"| {r.contrast} | {r.scale} | {r.ratio:.3f} [{r.ratio_lo:.3f}, {r.ratio_hi:.3f}] | "
                 f"{r.difference:+.3f} [{r.difference_lo:+.3f}, {r.difference_hi:+.3f}] |")
    L += ["", "## Notes", "",
          "- The baseline-relative interval reweights each proof's permutation means with the same bootstrap weights "
          "as its observed parts. Permutation groups and matching strata lie inside one proof, so this equals "
          "recomputing the permutation baseline inside each resample, up to Monte Carlo error in the per-proof "
          "means (the baseline's Monte Carlo standard error is listed and is small against the interval width).",
          "- Prompt adjacency is defined by the whole-proof prompt (the even sample of at most 48 shown steps, in "
          "trace order). Contexts B and C saw one goal per request; their split uses the same positions and shows "
          "what the two parts give without either neighbour in view.",
          "- Contexts A, B and C use the same steps (labelled in all three), pairs, cells and permutation groups."]
    return "\n".join(L) + "\n"


def write(R: dict, out: Path) -> None:
    (out / "summary.json").write_text(json.dumps(te._jsonable(R), indent=1))
    rows_table(R).to_csv(out / "ratios.csv", index=False)
    contrasts_table(R).to_csv(out / "contrasts.csv", index=False)
    (out / "REPORT.md").write_text(markdown(R))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=gt.DEFAULT_LABELS)
    ap.add_argument("--steps", default=gt.DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-perm", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-classifier", action="store_true")
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, n_boot=a.n_boot, n_perm=a.n_perm, seed=a.seed, classifier=not a.skip_classifier)
    return 0


if __name__ == "__main__":
    sys.exit(main())
