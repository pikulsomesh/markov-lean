"""Which side of rho_wp moves between reading contexts: the matched adjacent switch rate or the matched far rate.

    PYTHONPATH=src python -m markov_lean.adjacent_far [--out results/reframe/adjacent_far] [--n-boot 2000] [--seed 0]

CPU only, no API call, no network.  The within-proof matched ratio ``rho_wp`` (``confound.matched_ratio``,
all-three-measures cells) is the switch count at adjacent labelled steps divided by the switch count expected at
far pairs (3 to 10 labelled positions apart in the same proof) of the same goal-similarity cell.  Dividing both by
the number of matched adjacent pairs gives two rates whose ratio is ``rho_wp``:

* the *matched adjacent switch rate* ``a = sum A / sum N`` (share of matched adjacent pairs whose two labels differ);
* the *matched far switch rate* ``f = sum F / sum N`` (the far pairs' switch share in the same proof and cell,
  weighted by the adjacent pairs of that stratum).

For every pair of label sets of Table contexts (``progression_figure.TABLE_ROWS``: one judge read whole and in one
one-goal context, on the steps both labelled) this module rebuilds the pairs exactly as
``annotation_matrix.pair`` does (same universe, goal-text matrices and cells), reports ``a``, ``f`` and ``rho_wp``
for both sides, the paired differences whole minus one-goal in ``a`` and in ``f``, and splits the change in
``log rho_wp`` into its adjacent part ``log a_whole - log a_one`` and its far part ``-(log f_whole - log f_one)``.
The matched adjacent pairs ``N`` are the same for both sides of a pair (the cells depend on the goals only), so the
two differences are on one denominator.  Intervals: 95% percentile bootstrap over proofs, one set of resampled
proofs for both sides of a pair.

The unmatched rates (all adjacent pairs; all pairs 3 to 10 apart, no cell weighting) are given beside them,
since other appendices quote rates of that kind.

Outputs in ``--out``: ``rates.csv`` (one row per label set and pair), ``contrasts.csv`` (one row per pair),
``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/reframe/adjacent_far")
TABLE = Path("paper/figures/tab_contexts.tex")
# (judge, whole-proof key, one-goal key, one-goal context): the pairs behind every cell of Table contexts
CONTRASTS = [
    ("Haiku", "haiku/A", "haiku/B", "B"),
    ("Haiku", "haiku/A", "haiku/C", "C"),
    ("Haiku", "haiku/A", "haiku/D", "D"),
    ("Haiku", "haiku/A", "haiku/E", "E"),
    ("Sonnet", "sonnet/A", "sonnet/B", "B"),
    ("Sonnet", "sonnet/A", "sonnet/C", "C"),
    ("StepFun", "step/A-nh", "step/C", "C"),
    ("StepFun", "step/A-og", "step/B", "B"),
]


def _div(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return np.divide(a, b, out=np.full(np.broadcast(a, b).shape, np.nan), where=b > 0)


def interval(x, level: float = 0.95) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [float("nan"), float("nan")]
    q = (1 - level) / 2
    return [float(np.quantile(x, q)), float(np.quantile(x, 1 - q))]


def rates(A: np.ndarray, N: np.ndarray, F: np.ndarray, W: np.ndarray | None = None) -> dict:
    """Matched adjacent rate, matched far rate and rho_wp from per-proof parts; one value per row of ``W``
    (bootstrap weights over proofs), or the point values when ``W`` is None."""
    W = np.ones((1, len(A))) if W is None else W
    a, n, f = W @ A, W @ N, W @ F
    return {"adjacent": _div(a, n), "far": _div(f, n), "rho": _div(a, f)}


def contrast(whole: tuple, one: tuple, W: np.ndarray) -> dict:
    """Paired comparison of two labellings of the same matched pairs: ``whole`` and ``one`` are ``(A, N, F)``
    per proof on one proof index; ``W`` is a ``(B, P)`` matrix of bootstrap weights."""
    pw, po = rates(*whole), rates(*one)
    bw, bo = rates(*whole, W=W), rates(*one, W=W)
    out = {}
    for side, p, b in (("whole", pw, bw), ("one", po, bo)):
        for k in ("adjacent", "far", "rho"):
            out[f"{k}_{side}"] = float(p[k][0])
            out[f"{k}_{side}_ci"] = interval(b[k])
    for k in ("adjacent", "far", "rho"):
        out[f"{k}_diff"] = float(pw[k][0] - po[k][0])
        out[f"{k}_diff_ci"] = interval(bw[k] - bo[k])
    # log rho_whole - log rho_one = (log a_w - log a_o) - (log f_w - log f_o)
    la = np.log(pw["adjacent"][0]) - np.log(po["adjacent"][0])
    lf = -(np.log(pw["far"][0]) - np.log(po["far"][0]))
    lab = np.log(bw["adjacent"]) - np.log(bo["adjacent"])
    lfb = -(np.log(bw["far"]) - np.log(bo["far"]))
    out.update({"dlog_rho": float(la + lf), "dlog_rho_ci": interval(lab + lfb),
                "dlog_adjacent": float(la), "dlog_adjacent_ci": interval(lab),
                "dlog_far": float(lf), "dlog_far_ci": interval(lfb),
                "share_adjacent": float(la / (la + lf)) if la + lf != 0 else float("nan"),
                "share_far": float(lf / (la + lf)) if la + lf != 0 else float("nan")})
    return out


def pair_parts(data, a, b, log=print):
    """The per-proof parts (A, N, F) of two label sets on the steps both labelled, built as
    ``annotation_matrix.pair`` builds its rho_wp (smaller universe, its goal-text matrices, all3 cells)."""
    from . import annotation_matrix as AM
    from . import confound as C

    st = data.st
    common = (st[a.key].notna() & st[b.key].notna()).to_numpy()
    u = a.universe if len(data.universes[a.universe]) <= len(data.universes[b.universe]) else b.universe
    rows_u = data.universes[u]
    st_u = st.iloc[rows_u].reset_index(drop=True)
    M = AM.matrices(data, u, log)
    cu = common[rows_u]
    parts, rows, pids, raw = [], None, None, []
    for ls in (a, b):
        lab = np.where(cu, st[ls.key].to_numpy(object)[rows_u], None)
        lab = pd.Series(lab).where(lambda s: s.notna(), None).to_numpy(object)
        pr = C.Pairs(st_u, lab, M)
        r = C.matched_ratio(pr.switch, pr.lag, pr.cells("all3"), pr.proof, pr.P)
        A, N, F, _ = r["_per_proof"]
        parts.append((A, N, F))
        far = pr.lag >= C.FAR_MIN
        raw.append((float(pr.switch[pr.lag == 1].mean()), float(pr.switch[far].mean())))
        if rows is None:
            rows, pids = pr.rows, pr.proof_ids
        elif not np.array_equal(rows, pr.rows):
            raise RuntimeError(f"{a.key} and {b.key}: different labelled rows on the shared steps")
    if not np.allclose(parts[0][1], parts[1][1]):
        raise RuntimeError(f"{a.key} and {b.key}: matched adjacent pairs differ")
    return parts[0], parts[1], pids, raw


def table_values(path: Path = TABLE) -> dict:
    """rho_wp of every cell of the committed Table contexts, keyed by (row index, context)."""
    out = {}
    if not path.exists():
        return out
    rows = [ln for ln in path.read_text().splitlines() if ln and not ln.startswith(("%", "\\"))]
    for i, ln in enumerate(rows):
        cells = [c.strip() for c in ln.rstrip("\\ ").split("&")]
        if "tree" in cells[0]:
            continue
        for ctx, c in zip("ABCDE", cells[2:]):
            if c != "--":
                out[(i, ctx)] = float(c.split()[0])
    return out


# Table contexts row of each contrast (progression_figure.TABLE_ROWS order); the A cell sits in the row's first pair
TABLE_ROW = {("haiku/A", "haiku/B"): 0, ("haiku/A", "haiku/C"): 0, ("haiku/A", "haiku/D"): 1,
             ("haiku/A", "haiku/E"): 1, ("sonnet/A", "sonnet/B"): 2, ("sonnet/A", "sonnet/C"): 2,
             ("step/A-nh", "step/C"): 3, ("step/A-og", "step/B"): 4}


def run(out: Path = OUT, B: int = 2000, seed: int = 0, log=print) -> dict:
    from . import annotation_matrix as AM
    from .context_free import proof_bootstrap

    t0 = time.time()
    AM.default_registry()
    data = AM.load_data(AM.default_paths(), log=lambda *_: None)
    keys = {ls.key: ls for ls in data.sets}
    tab = table_values()
    rate_rows, con_rows = [], []
    for judge, wk, ok, ctx in CONTRASTS:
        whole, one, pids, raw = pair_parts(data, keys[wk], keys[ok], log)
        W = proof_bootstrap(len(pids), B, seed)
        c = contrast(whole, one, W)
        n_adj = int(whole[1].sum())
        row_i = TABLE_ROW[(wk, ok)]
        con_rows.append({"judge": judge, "whole": wk, "one_goal": ok, "context": ctx, "proofs": len(pids),
                         "matched_adjacent_pairs": n_adj, "table_rho_whole": tab.get((row_i, "A")),
                         "table_rho_one": tab.get((row_i, ctx)), **c})
        for (side, key, cx), (raw_a, raw_f) in zip((("whole", wk, "A"), ("one", ok, ctx)), raw):
            rate_rows.append({"judge": judge, "pair": f"{wk} vs {ok}", "label_set": key, "context": cx,
                              "proofs": len(pids), "matched_adjacent_pairs": n_adj,
                              "adjacent": c[f"adjacent_{side}"], "adjacent_ci": c[f"adjacent_{side}_ci"],
                              "far": c[f"far_{side}"], "far_ci": c[f"far_{side}_ci"],
                              "rho_wp": c[f"rho_{side}"], "rho_wp_ci": c[f"rho_{side}_ci"],
                              "table_rho_wp": tab.get((row_i, cx)),
                              "unmatched_adjacent": raw_a, "unmatched_far": raw_f})
        log(f"  {wk} vs {ok}: a {c['adjacent_whole']:.4f}/{c['adjacent_one']:.4f}, "
            f"f {c['far_whole']:.4f}/{c['far_one']:.4f}, rho {c['rho_whole']:.4f}/{c['rho_one']:.4f} "
            f"({time.time() - t0:.0f}s)")
    out.mkdir(parents=True, exist_ok=True)
    R, Cn = pd.DataFrame(rate_rows), pd.DataFrame(con_rows)
    R.to_csv(out / "rates.csv", index=False)
    Cn.to_csv(out / "contrasts.csv", index=False)
    S = {"command": f"PYTHONPATH=src python -m markov_lean.adjacent_far --out {out} --n-boot {B} --seed {seed}",
         "n_boot": B, "seed": seed, "cells": "all3", "rates": rate_rows, "contrasts": con_rows,
         "max_abs_diff_vs_table": float(np.nanmax(np.abs(
             np.array([r["rho_wp"] - r["table_rho_wp"] for r in rate_rows if r["table_rho_wp"] is not None]))))}
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text(report(S))
    return S


def _ci(v, ci, d=3, pct=False):
    if pct:
        return f"{100 * v:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"
    return f"{v:.{d}f} [{ci[0]:.{d}f}, {ci[1]:.{d}f}]"


def report(S: dict) -> str:
    L = ["# Adjacent and far switch rates behind rho_wp by reading context", "",
         f"Command: `{S['command']}`. 95% percentile bootstrap over proofs ({S['n_boot']} resamples, seed "
         f"{S['seed']}), one resample set for both sides of each pair. Cells: all three goal-similarity measures.",
         "", "## Rates by label set (on the steps both label sets of the pair share)", "",
         "| Judge | Pair | Context | Proofs | Adjacent rate | Far rate (matched) | rho_wp | Table 1 "
         "| Unmatched adjacent / far |",
         "|---|---|---|---|---|---|---|---|---|"]
    for r in S["rates"]:
        L.append(f"| {r['judge']} | {r['pair']} | {r['context']} | {r['proofs']:,} | "
                 f"{_ci(r['adjacent'], r['adjacent_ci'], pct=True)} | {_ci(r['far'], r['far_ci'], pct=True)} | "
                 f"{_ci(r['rho_wp'], r['rho_wp_ci'])} | {r['table_rho_wp']} | "
                 f"{100 * r['unmatched_adjacent']:.1f}% / {100 * r['unmatched_far']:.1f}% |")
    L += ["", f"Largest absolute difference between a recomputed rho_wp and Table 1: {S['max_abs_diff_vs_table']:.4f}"
          " (Table 1 rounds to three decimals; its intervals use 1,000 resamples).", "",
          "Unmatched rates: share of all adjacent pairs, and of all pairs 3 to 10 labelled positions apart, whose "
          "labels differ, with no cell matching or weighting (the rates quoted in Appendix haiku_noise are of this "
          "kind, on its own step set).", "",
          "## Paired differences, whole proof minus one-goal context", "",
          "| Judge | One-goal | Adjacent diff (pp) | Far diff (pp) | rho_wp diff | dlog rho | dlog from adjacent "
          "| dlog from far | Share adjacent / far |", "|---|---|---|---|---|---|---|---|---|"]
    for c in S["contrasts"]:
        L.append(f"| {c['judge']} | {c['one_goal']} | {_ci(c['adjacent_diff'], c['adjacent_diff_ci'], pct=True)} | "
                 f"{_ci(c['far_diff'], c['far_diff_ci'], pct=True)} | {_ci(c['rho_diff'], c['rho_diff_ci'])} | "
                 f"{_ci(c['dlog_rho'], c['dlog_rho_ci'])} | {_ci(c['dlog_adjacent'], c['dlog_adjacent_ci'])} | "
                 f"{_ci(c['dlog_far'], c['dlog_far_ci'])} | {c['share_adjacent']:.2f} / {c['share_far']:.2f} |")
    L += ["", "dlog rho = log rho_whole - log rho_one = (log a_whole - log a_one) - (log f_whole - log f_one); "
          "the adjacent part is the first term, the far part the second (with its sign), and the shares are each "
          "part over dlog rho (they add to 1; a share above 1 means the other part moved rho the opposite way).", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    S = run(a.out, a.n_boot, a.seed)
    print(f"max |rho_wp - Table 1| = {S['max_abs_diff_vs_table']:.4f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
