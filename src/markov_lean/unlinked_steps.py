"""The goal-tree edge ratio with the unlinked steps handled two other ways.

    PYTHONPATH=src python -m markov_lean.unlinked_steps --out results/robustness/unlinked_steps

``goal_tree`` links each traced step to the step that created its goal; about 8.7% of the steps after a proof's
first are linked by no rule (goals made inside terms, such as ``(by positivity)`` or ``<;>`` children).  The
headline tree-edge statistic (``tree_edges``: consensus labels, tree edges A and B against pairs 3 to 10 tree
edges apart in the same proof and goal-similarity cell, with the goal-only classifier's calibration) hangs each
unlinked step under the step just before it in the trace, for distances only; an edge through such a step is
never a tree edge.  Two alternatives:

* ``drop_proofs``: proofs with any unlinked step are left out (the trees that are fully linked);
* ``unlinked_roots``: each unlinked step starts a tree of its own (``goal_tree.LabelledTree(hang_unlinked=False)``),
  so a proof is a forest and pairs in different trees have no tree distance.  The tree edges are the same as in the
  headline (an edge through an unlinked step was never one); only the reference pairs change.

Each variant rebuilds the labelled tree, its pairs and the cells (quantile edges from its own trace pairs, as in
``tree_edges``) and uses the same cross-fitted goal-only classifier.  Intervals: 95% percentile bootstrap over
proofs.  Existing labels only, no API call.  Outputs in ``--out``: ``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from . import goal_tree as gt
from .context_free import proof_bootstrap
from .goal_focus import classifier_labels, load
from .tree_edges import depth_and_size, pair_types, stacked_ratio

DEFAULT_OUT = "results/robustness/unlinked_steps"
VARIANTS = (("headline", "unlinked steps hung under their trace predecessor (the paper's)"),
            ("drop_proofs", "proofs with any unlinked step left out"),
            ("unlinked_roots", "unlinked steps start trees of their own"))


def unlinked_proofs(T: pd.DataFrame) -> set:
    """Proofs in which some step after the first is linked by no rule."""
    return set(T.loc[T.rule.to_numpy() == "none", "proof_id"])


def tree_edge_ratio(st, T, lab, M, cls_lab, *, hang_unlinked: bool, n_boot: int, seed: int) -> dict:
    LT = gt.LabelledTree(T, lab, hang_unlinked=hang_unlinked)
    P = LT.P
    depth, _ = depth_and_size(LT)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    sw = (LT.y[i] != LT.y[j]).astype(np.int8)
    lc = np.asarray(cls_lab, dtype=object)[LT.rows]
    cy = pd.factorize(lc.astype(str))[0]
    cls_sw = (cy[i] != cy[j]).astype(np.int8)
    W = proof_bootstrap(P, n_boot, seed)
    m = pair_types(LT, i, j, d, sib, lag, tr, depth)
    r = stacked_ratio("tree edges (A and B)", m["edge"], m["far"], sw, cls_sw, cell, proof, P, W)
    r.update({"proofs": int(P), "labelled_steps": int(len(LT.rows)), "reference_pairs": int(m["far"].sum()),
              "unlinked_labelled_steps": int((T.rule.to_numpy()[LT.rows] == "none").sum())})
    return r


def run(labels=gt.DEFAULT_LABELS, steps=gt.DEFAULT_STEPS, out=DEFAULT_OUT, *, n_boot: int = 1000, seed: int = 0,
        log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(labels, steps)
    T = gt.build_tree(st, log)
    first = np.r_[True, T.proof_id.to_numpy()[1:] != T.proof_id.to_numpy()[:-1]]
    unl = T.rule.to_numpy() == "none"
    bad = unlinked_proofs(T)
    log(f"{unl.sum()} unlinked steps ({unl.sum() / (~first).sum():.1%} of steps after the first) in {len(bad)} of "
        f"{st.proof_id.nunique()} proofs")
    M = cf.build_matrices(st, log)
    log("cross-fitting the goal-only classifier")
    cls_lab = classifier_labels(st, seed, log)
    cons = st.consensus.to_numpy(object)
    rows = []
    for key, name in VARIANTS:
        lab = cons
        if key == "drop_proofs":
            lab = np.where(st.proof_id.isin(bad).to_numpy(), None, cons)
        r = tree_edge_ratio(st, T, lab, M, cls_lab, hang_unlinked=(key != "unlinked_roots"), n_boot=n_boot,
                            seed=seed)
        rows.append({"variant": key, "description": name, **r})
        log(f"  {key}: rho {r['rho']:.3f} {r['rho_ci']}, calibrated {r['calibrated']:.3f} {r['calibrated_ci']} "
            f"({r['pairs']} edges, {r['reference_pairs']} reference pairs, {r['proofs']} proofs)")
    S = {"seed": seed, "n_boot": n_boot, "rows": rows,
         "unlinked": {"steps": int(unl.sum()), "share_of_steps_after_first": float(unl.sum() / (~first).sum()),
                      "proofs_with_unlinked_step": len(bad), "proofs": int(st.proof_id.nunique())},
         "inputs": (f"Inputs: `{labels}`, `{steps}`: {len(st)} tactic steps of {st.proof_id.nunique()} proofs, "
                    f"consensus labels. {n_boot} proof-bootstrap resamples, seed {seed}. No API call."),
         "command": (f"PYTHONPATH=src python -m markov_lean.unlinked_steps --labels {labels} --steps {steps} "
                     f"--out {out} --n-boot {n_boot} --seed {seed}")}
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text(markdown(S))
    log(f"done in {S['seconds']:.0f}s")
    return S


def _ci(v, d=3):
    return f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def markdown(S: dict) -> str:
    u = S["unlinked"]
    L = ["# Goal-tree edge ratio and unlinked steps", "", S["inputs"], "", "Command:", "", "```", S["command"], "```",
         "", f"{u['steps']} steps ({100 * u['share_of_steps_after_first']:.1f}% of the steps after a proof's first) "
             f"are linked by no rule; {u['proofs_with_unlinked_step']} of {u['proofs']} proofs hold at least one.", "",
         "Tree edges (A and B) against pairs 3-10 tree edges apart, same proof and goal-similarity cell; calibrated: "
         "divided by the goal-only classifier's ratio on the same pairs.", "",
         "| variant | proofs | labelled steps | tree edges | reference pairs | matched edges (coverage) | rho [95% CI] "
         "| classifier rho | calibrated [95% CI] |", "|---|---|---|---|---|---|---|---|---|"]
    for r in S["rows"]:
        L.append(f"| {r['description']} | {r['proofs']} | {r['labelled_steps']} | {r['pairs']} | "
                 f"{r['reference_pairs']} | {r['matched_pairs']} ({100 * r['coverage']:.1f}%) | {r['rho']:.3f} "
                 f"{_ci(r['rho_ci'])} | {r['classifier_rho']:.3f} | {r['calibrated']:.3f} {_ci(r['calibrated_ci'])} |")
    h = {r["variant"]: r for r in S["rows"]}
    a, b, c = h["headline"], h["drop_proofs"], h["unlinked_roots"]
    L += ["", "## Reading", "",
          f"The headline row should reproduce `results/reframe/tree_edges` (0.680 [0.653, 0.709], calibrated 0.745 "
          f"[0.700, 0.794]). Leaving out the proofs with an unlinked step gives {b['rho']:.3f} {_ci(b['rho_ci'])}, "
          f"calibrated {b['calibrated']:.3f} {_ci(b['calibrated_ci'])}, on {b['proofs']} of {a['proofs']} proofs; "
          f"treating unlinked steps as roots gives {c['rho']:.3f} {_ci(c['rho_ci'])}, calibrated {c['calibrated']:.3f} "
          f"{_ci(c['calibrated_ci'])}, with the same {c['pairs']} tree edges and {c['reference_pairs']} reference "
          f"pairs instead of {a['reference_pairs']}.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.unlinked_steps", description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=gt.DEFAULT_LABELS)
    ap.add_argument("--steps", default=gt.DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
