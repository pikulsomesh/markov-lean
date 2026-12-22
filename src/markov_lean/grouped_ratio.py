"""Prevalence and the within-proof matched ratio when areas are merged into coarser groups.

    python -m markov_lean.grouped_ratio --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet --out results/robustness/grouped_ratio

The headline statistic (``headline_checks``: consensus labels, ``all3`` cells, adjacent against far pairs 3 to 10
labelled steps apart, proof bootstrap) is recomputed with the two-digit MSC codes merged into

* ``coarse6``: the six coarse groups of ``coherence_checks.COARSE6`` (Table 5 of the paper),
* ``two_cluster``: the two clusters of the switch network (the analysis group 26, 28, 30, 40, 46, 54, 60 against
  every other code; ``transition_structure``, Section 3 of its report), and
* ``api_idioms``: only the codes that Mathlib's API layering may tie together are merged: {26, 28, 54} (real
  functions, measure theory, general topology: ``Filter`` lives in 54, ``Measure`` in 28) and {12, 13, 16}
  (fields, commutative algebra, associative rings); every other code stays as it is.  For this grouping the
  report also gives the share of all adjacent consensus switches (consecutive labelled steps of the headline's
  two-digit consensus) that fall inside each merged group, i.e. that disappear after merging.

Each grouping is applied two ways.  ``before``: codes are merged before the consensus is formed, so a step the
judges put in two codes of one group counts as agreed (the specification curve's ``granularity`` factor).
``headline_steps``: the consensus is formed on two-digit codes and then merged, so the steps are exactly the
headline's (the "headline steps" row of Table 5).  For each, the share of proofs with two or more labelled steps
that change group at least once (prevalence) and the matched ratio with its 95% proof-bootstrap interval.

Existing labels only: no API call, nothing refit.  Outputs in ``--out``: ``summary.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .bridges import read_table
from .coherence_checks import COARSE6
from .confound import build_matrices
from .headline_checks import KEY, PairSet, boot_weights, clean, label_column, paired_labels, wp

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/robustness/grouped_ratio"

ANALYSIS_CLUSTER = ("26", "28", "30", "40", "46", "54", "60")
API_GROUPS = {"api_analysis": ("26", "28", "54"), "api_algebra": ("12", "13", "16")}
ALL_CODES = tuple(f"{i:02d}" for i in range(100))


def group_map(name: str) -> dict | None:
    """Two-digit code -> group, for every code 00 to 99 (``msc2``: no merging)."""
    if name == "msc2":
        return None
    if name == "coarse6":
        return {c: COARSE6.get(c, "logic_other") for c in ALL_CODES}
    if name == "two_cluster":
        return {c: ("analysis" if c in ANALYSIS_CLUSTER else "other") for c in ALL_CODES}
    if name == "api_idioms":
        mp = {c: c for c in ALL_CODES}
        for g, cs in API_GROUPS.items():
            mp.update({c: g for c in cs})
        return mp
    raise ValueError(name)


def adjacent_switches(st: pd.DataFrame, label: pd.Series) -> pd.DataFrame:
    """Codes on both sides of every switch between consecutive labelled steps of a proof (``prevalence``'s pairs)."""
    d = st[KEY].assign(lab=label.to_numpy(object)).dropna(subset=["lab"]).sort_values(KEY)
    prev = d.groupby("proof_id").lab.shift()
    sw = (d.lab != prev) & prev.notna()
    return pd.DataFrame({"a": prev[sw].to_numpy(object), "b": d.lab[sw].to_numpy(object)})


def within_group_switches(st: pd.DataFrame, label: pd.Series, groups: dict = API_GROUPS) -> dict:
    """Share of the adjacent switches of ``label`` (two-digit codes) whose two codes lie in one merged group."""
    s = adjacent_switches(st, label)
    out = {"adjacent_switches": int(len(s))}
    tot = 0
    for g, cs in groups.items():
        k = int((s.a.isin(cs) & s.b.isin(cs)).sum())
        tot += k
        out[g] = {"codes": list(cs), "switches": k, "share": k / len(s) if len(s) else np.nan}
    out["merged_total"] = {"switches": tot, "share": tot / len(s) if len(s) else np.nan}
    return out


def prevalence(st: pd.DataFrame, label: pd.Series) -> dict:
    """Share of proofs with 2+ labelled steps whose labels change between consecutive labelled steps."""
    d = st[KEY].assign(lab=label.to_numpy(object)).dropna(subset=["lab"]).sort_values(KEY)
    d = d[d.groupby("proof_id").step.transform("size") >= 2]
    prev = d.groupby("proof_id").lab.shift()
    sw = (d.lab != prev) & prev.notna()
    has = sw.groupby(d.proof_id).any()
    return {"proofs": int(len(has)), "steps": int(len(d)), "share_with_switch": float(has.mean()) if len(has) else np.nan}


def grouped_label(p: pd.DataFrame, grouping: str, how: str) -> pd.Series:
    """Consensus labels under ``grouping``, merged ``before`` the consensus or on the ``headline_steps``."""
    mp = group_map(grouping)
    if how == "before" or mp is None:
        return label_column(p, "consensus", mp)
    if how == "headline_steps":
        return label_column(p, "consensus", None).map(lambda c: mp.get(c, c) if isinstance(c, str) else c)
    raise ValueError(how)


def matched_ratio(st, label, M, *, n_boot: int, seed: int, max_lag: int = 10, far_min: int = 3) -> dict:
    """The headline matched ratio (``all3`` cells) for one label column, with a proof bootstrap."""
    ps = PairSet(st, label, M, max_lag)
    pr = ps.pr
    m = ps.subset(max_lag)
    lag = pr.lag[m]
    W = boot_weights(ps.P, n_boot, seed)
    return clean(wp(pr.switch[m], lag == 1, lag >= far_min, ps.cells("all3", m), pr.proof[m], ps.P, W))


VARIANTS = (("msc2", "before"), ("coarse6", "before"), ("coarse6", "headline_steps"),
            ("two_cluster", "before"), ("two_cluster", "headline_steps"),
            ("api_idioms", "before"), ("api_idioms", "headline_steps"))


def markdown(S: dict) -> str:
    lines = ["# Prevalence and matched ratio under coarser area groups", "", S["inputs"], "",
             "| grouping | merged | proofs (2+ steps) | change group | matched ratio [95% CI] | adjacent pairs matched | proofs with a matched pair |",
             "|---|---|---|---|---|---|---|"]
    for r in S["rows"]:
        lines.append(f"| {r['grouping']} | {r['how']} | {r['proofs']} | {100 * r['share_with_switch']:.1f}% | "
                     f"{r['ratio']:.3f} [{r['lo']:.3f}, {r['hi']:.3f}] | {r['n_adjacent_matched']} of {r['n_adjacent']} "
                     f"({100 * r['coverage']:.1f}%) | {r['n_proofs']} |")
    lines += ["", "msc2/before is the headline (two-digit codes); it should reproduce 0.897 [0.874, 0.919] and 35.9%.",
              "coarse6: six groups of Table 5; two_cluster: analysis {26, 28, 30, 40, 46, 54, 60} against all other codes.",
              "api_idioms: {26, 28, 54} and {12, 13, 16} merged (Mathlib API layering), other codes unchanged.",
              "before: codes merged before the consensus; headline_steps: consensus on two-digit codes, then merged.", ""]
    w = S.get("api_within")
    if w:
        n = w["adjacent_switches"]
        lines += ["## Switches inside the API-idiom groups", "",
                  f"Of the {n} switches between consecutive labelled steps of the headline's two-digit consensus "
                  "(the pairs behind the prevalence), these lie inside one merged group and disappear after merging:",
                  "",
                  "| group | codes | switches | share of all adjacent switches |", "|---|---|---|---|"]
        for g in API_GROUPS:
            r = w[g]
            lines.append(f"| {g} | {', '.join(r['codes'])} | {r['switches']} | {100 * r['share']:.1f}% |")
        t = w["merged_total"]
        lines += [f"| both | | {t['switches']} | {100 * t['share']:.1f}% |", ""]
        rows = {(r["grouping"], r["how"]): r for r in S["rows"]}
        base, api, c6 = rows.get(("msc2", "before")), rows.get(("api_idioms", "headline_steps")), \
            rows.get(("coarse6", "headline_steps"))
        if base and api and c6:
            lines += [f"Reading: on the headline steps, merging the two API-idiom groups lowers the share of proofs "
                      f"that change area from {100 * base['share_with_switch']:.1f}% to "
                      f"{100 * api['share_with_switch']:.1f}% (coarse6: {100 * c6['share_with_switch']:.1f}%), and the "
                      f"matched ratio moves from {base['ratio']:.3f} to {api['ratio']:.3f} "
                      f"[{api['lo']:.3f}, {api['hi']:.3f}] (coarse6: {c6['ratio']:.3f}).", ""]
    return "\n".join(lines)


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, *, n_boot: int = 2000, seed: int = 0,
        log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = read_table(steps)[["proof_id", "step", "file_path", "tactic", "state_before"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    p = st[KEY].merge(paired_labels(labels), on=KEY, how="left")
    log("building matrices")
    M = build_matrices(st, log)
    rows = []
    for grouping, how in VARIANTS:
        lab = grouped_label(p, grouping, how)
        r = {"grouping": grouping, "how": how, **prevalence(st, lab), **matched_ratio(st, lab, M, n_boot=n_boot, seed=seed)}
        log(f"  {grouping}/{how}: prevalence {r['share_with_switch']:.4f} of {r['proofs']}, "
            f"ratio {r['ratio']:.4f} [{r['lo']:.4f}, {r['hi']:.4f}]")
        rows.append(r)
    w = within_group_switches(st, grouped_label(p, "msc2", "before"))
    log(f"  api_idioms: {w['merged_total']['share']:.4f} of {w['adjacent_switches']} adjacent switches inside a group")
    S = {"seed": seed, "n_boot": n_boot, "analysis_cluster": list(ANALYSIS_CLUSTER),
         "api_groups": {g: list(cs) for g, cs in API_GROUPS.items()}, "api_within": w, "rows": rows,
         "inputs": (f"Inputs: `{labels}`, `{steps}`: {len(st)} steps of {st.proof_id.nunique()} proofs. Headline "
                    f"specification (consensus, all3 cells, far lags 3-10), {n_boot} proof-bootstrap resamples, "
                    f"seed {seed}. No API call."),
         "seconds": time.time() - t0}
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text(markdown(S))
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
