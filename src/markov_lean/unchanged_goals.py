"""Judge switches on steps whose goal did not change, and the within-proof matched ratio when they count as noise.

    python -m markov_lean.unchanged_goals --out results/robustness/unchanged_goals

No API call; reads the saved pilot (``data/repro``). Terms:

- An *adjacent pair* is two labelled steps of one proof with no labelled step between them, as in the
  paper's within-proof matched ratio (Equation ``eq:within-proof``); a *far pair* is 3 to 10 labelled
  positions apart. A pair *switches* when its two steps carry different areas.
- *Same state*: the two goal states (hypotheses and targets) are identical strings.
- *Same target*: the targets (the statements after the turnstiles) are identical, as in the ``identical
  target`` bin of the matched ratio's cells; the hypotheses may differ (``have``, ``obtain`` and similar
  add hypotheses without touching the target).
- *Consecutive*: the two labelled steps are also consecutive tactics (no unlabelled tactic between them).

Three ways to count switches between equal goals as noise, each applied to the consensus labels and to each
Claude judge alone, all with the headline's cells (``all3``), far lags 3-10 and a bootstrap over proofs:

1. *zero*: a pair whose two goals are equal never switches (adjacent and far pairs alike);
2. *drop*: pairs whose two goals are equal leave the statistic (adjacent and far alike);
3. *subtract*: the switch rate between equal goals is taken as a noise rate ``c`` present on every pair, and
   removed from both sides, ``(sum A - c N) / (sum F - c N)``. This is Proposition ``prop:noise``'s
   correction with the noise rate measured on equal goals, and it assumes the noise is the same on every pair.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .confound import build_matrices
from .headline_checks import PairSet, boot_weights, clean, label_column, paired_labels, wp

KEY = ["proof_id", "step"]
DEF_STEPS = "data/repro/pilot_steps.parquet"
DEF_LABELS = "data/repro/pilot_judge_labels.parquet"
SOURCES = ("consensus", "haiku", "sonnet")


def _share(num: np.ndarray, den: np.ndarray, proof: np.ndarray, P: int, W: np.ndarray) -> dict:
    """Ratio of sums with a bootstrap over proofs."""
    n = np.bincount(proof, weights=num.astype(float), minlength=P)
    d = np.bincount(proof, weights=den.astype(float), minlength=P)
    b = (W @ n) / np.where(W @ d > 0, W @ d, np.nan)
    lo, hi = np.nanquantile(b, [0.025, 0.975])
    return {"est": float(n.sum() / d.sum()) if d.sum() else np.nan, "lo": float(lo), "hi": float(hi),
            "n": int(den.sum())}


def pair_flags(st: pd.DataFrame, ps: PairSet) -> dict:
    pr = ps.pr
    ri, rj = pr.rows[pr.I], pr.rows[pr.J]
    sb = st.state_before.fillna("").astype(str).to_numpy()
    step = st.step.to_numpy()
    return {"same_state": sb[ri] == sb[rj], "same_target": np.asarray(pr.identical, bool),
            "consecutive": (step[rj] - step[ri]) == 1}


def switch_rates(ps: PairSet, F: dict, W: np.ndarray, source: str) -> list[dict]:
    pr = ps.pr
    adj = pr.lag == 1
    rows = []
    for scope, base in (("adjacent labelled steps", adj), ("consecutive tactics", adj & F["consecutive"])):
        groups = {"goal changed (target differs)": base & ~F["same_target"],
                  "same target, hypotheses differ": base & F["same_target"] & ~F["same_state"],
                  "same target (any hypotheses)": base & F["same_target"],
                  "same state (identical goal)": base & F["same_state"],
                  "all": base}
        for g, m in groups.items():
            r = _share(pr.switch * m, m, pr.proof, ps.P, W)
            rows.append({"source": source, "pairs": scope, "group": g, "pairs_n": r["n"],
                         "share_of_pairs": float(m.sum() / max(base.sum(), 1)),
                         "switch_rate": r["est"], "lo": r["lo"], "hi": r["hi"]})
    sw_adj = pr.switch * adj
    same_sw = pr.switch * adj & F["same_target"]
    r = _share(same_sw, sw_adj, pr.proof, ps.P, W)
    rows.append({"source": source, "pairs": "adjacent labelled steps", "group": "share of switches on same target",
                 "pairs_n": r["n"], "share_of_pairs": np.nan, "switch_rate": r["est"], "lo": r["lo"], "hi": r["hi"]})
    return rows


def _subtract(A: np.ndarray, N: np.ndarray, F: np.ndarray, c: np.ndarray | float, W: np.ndarray) -> dict:
    if np.ndim(c) == 0:
        num, den = A.sum() - c * N.sum(), F.sum() - c * N.sum()
        est = float(num / den) if den > 0 else np.nan
    else:
        est = np.nan
    cc = np.broadcast_to(np.asarray(c, float), (len(W),)) if np.ndim(c) == 0 else c
    bn = W @ A - cc * (W @ N)
    bd = W @ F - cc * (W @ N)
    b = bn / np.where(bd > 0, bd, np.nan)
    lo, hi = np.nanquantile(b, [0.025, 0.975])
    return {"ratio": est, "lo": float(lo), "hi": float(hi)}


def ratios(ps: PairSet, F: dict, W: np.ndarray, source: str) -> list[dict]:
    pr, P = ps.pr, ps.P
    m = ps.subset(10)
    sw, lag, proof = pr.switch[m].astype(np.int8), pr.lag[m], pr.proof[m]
    cell = ps.cells("all3", m)
    adj, far = lag == 1, lag >= 3
    out = []
    base = wp(sw, adj, far, cell, proof, P, W)
    out.append({"source": source, "treatment": "as labelled (paper)", "definition": "", **clean(base)})
    for dname in ("same_target", "same_state"):
        eq = F[dname][m]
        z = wp(np.where(eq, 0, sw), adj, far, cell, proof, P, W)
        out.append({"source": source, "treatment": "zero: equal goals never switch", "definition": dname, **clean(z)})
        d = wp(sw, adj & ~eq, far & ~eq, cell, proof, P, W)
        out.append({"source": source, "treatment": "drop pairs with equal goals", "definition": dname, **clean(d)})
        # noise rate c: switch rate of adjacent pairs with equal goals, per bootstrap resample too
        a_eq = np.bincount(proof, weights=(sw * (adj & eq)).astype(float), minlength=P)
        n_eq = np.bincount(proof, weights=(adj & eq).astype(float), minlength=P)
        c = a_eq.sum() / n_eq.sum() if n_eq.sum() else np.nan
        cb = (W @ a_eq) / np.where(W @ n_eq > 0, W @ n_eq, np.nan)
        A, N, Fp = base["_parts"]
        s = _subtract(A, N, Fp, c, W)
        sb = _subtract(A, N, Fp, cb, W)   # c re-estimated in every resample
        out.append({"source": source, "treatment": "subtract noise rate c from every pair", "definition": dname,
                    "ratio": s["ratio"], "lo": sb["lo"], "hi": sb["hi"], "noise_rate_c": float(c),
                    "adjacent_rate": base["adjacent_rate"], "far_rate": base["far_rate"],
                    "n_adjacent_matched": base["n_adjacent_matched"], "coverage": base["coverage"]})
    # the identical-target cell alone: adjacent vs far between equal targets
    eq = F["same_target"][m]
    e = wp(sw, adj & eq, far & eq, cell, proof, P, W)
    out.append({"source": source, "treatment": "only pairs with the same target", "definition": "same_target",
                **clean(e)})
    return out


def report(S: dict, rates: pd.DataFrame, rat: pd.DataFrame) -> str:
    def t(df, cols):
        lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for r in df[cols].itertuples(index=False):
            lines.append("| " + " | ".join(f"{v:.3f}" if isinstance(v, float) else str(v) for v in r) + " |")
        return "\n".join(lines)
    return "\n".join([
        "# Judge switches between equal goals", "",
        __doc__.split("\n\n", 2)[2].strip(), "",
        f"Inputs: {S['inputs']}", "",
        "## Switch rates", "",
        t(rates, ["source", "pairs", "group", "pairs_n", "share_of_pairs", "switch_rate", "lo", "hi"]), "",
        "## Within-proof matched ratio with switches between equal goals counted as noise", "",
        t(rat.fillna(""), ["source", "treatment", "definition", "ratio", "lo", "hi", "adjacent_rate", "far_rate",
                           "noise_rate_c", "n_adjacent_matched"]), "",
        "## Reproduce", "", "```", "PYTHONPATH=src python -m markov_lean.unchanged_goals", "```", ""])


def run(steps=DEF_STEPS, labels=DEF_LABELS, out="results/robustness/unchanged_goals", *, n_boot=1000, seed=0,
        log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = pd.read_parquet(steps)[["proof_id", "step", "file_path", "tactic", "state_before"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    p = st[KEY].merge(paired_labels(labels), on=KEY, how="left")
    log("matrices")
    M = build_matrices(st, log)
    rate_rows, ratio_rows = [], []
    for src in SOURCES:
        log(src)
        ps = PairSet(st, label_column(p, src, None), M, 10)
        W = boot_weights(ps.P, n_boot, seed)
        F = pair_flags(st, ps)
        rate_rows += switch_rates(ps, F, W, src)
        ratio_rows += ratios(ps, F, W, src)
    rates, rat = pd.DataFrame(rate_rows), pd.DataFrame(ratio_rows)
    rates.to_csv(out / "switch_rates.csv", index=False)
    rat.to_csv(out / "ratios.csv", index=False)
    S = {"inputs": f"`{steps}`, `{labels}`: {len(st)} steps of {st.proof_id.nunique()} proofs; {n_boot} bootstrap "
                   f"resamples over proofs, seed {seed}", "seconds": round(time.time() - t0, 1)}
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(report(S, rates, rat))
    log(f"done in {S['seconds']} s")
    return S


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--steps", default=DEF_STEPS)
    ap.add_argument("--labels", default=DEF_LABELS)
    ap.add_argument("--out", default="results/robustness/unchanged_goals")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.steps, a.labels, a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
