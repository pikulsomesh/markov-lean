"""Noise-matched comparison of Claude Haiku's whole-proof and one-goal labels (``noise_lag`` Part 1 on Haiku).

    PYTHONPATH=src python -m markov_lean.haiku_noise --out results/reframe/haiku_noise

No API call.  Inputs: the pilot steps and Haiku's whole-proof labels (``haiku/A``, ``data/repro``) and Haiku's
one-goal labels of the Claude one-goal run (``data/repro/claude_one_goal/labels.parquet``): ``haiku/B``
(goal + statement), ``haiku/C`` (goal only) and their repeat calls ``haiku/B-r2``, ``haiku/C-r2`` (the same
requests sent a second time), all registered in ``annotation_matrix.default_registry``.

For each one-goal context (B, C) this runs ``noise_lag``'s noise-matched comparison on the steps both the
whole-proof and that context's first call labelled (the same pairs and goal-similarity cells for both, built from
the goal-text matrices of the run's 2,114 proofs as ``annotation_matrix`` builds them): noise is added to the
whole-proof labels (draws from all steps, from the same proof, or from the same proof's one-goal labels) until the
far-pair switch rate, the adjacent switch rate, or the disagreement with the clean labels equals the one-goal
value, and ``rho_wp`` is recomputed (``noise_lag.noise_config``).  A fourth target sets the disagreement with the
clean labels to the disagreement of the two calls of the same one-goal request (``repeat``): noise as large as
the call-to-call instability Haiku's one-goal labels show.  Two calls each carry their own noise, so under
symmetric noise one call's noise is about half that disagreement and this target is generous.  The reverse direction
(``noise_lag.denoise``) uses the repeat call as the second call: here the two calls are the same request, so
their disagreement measures call-to-call noise itself, not an upper bound as in ``noise_lag``.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``noise.csv``, ``run.log``.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import annotation_matrix as AM
from . import confound as C
from . import noise_lag as NL
from .context_free import interval, proof_bootstrap

DEFAULT_OUT = "results/reframe/haiku_noise"
WHOLE = "whole"
CONTEXTS = {"B": "goal + statement", "C": "goal only"}
REPEAT = "repeat"          # disagreement target set to the two calls' disagreement of the same one-goal request
KIND_TEXT = {**NL.TARGET_TEXT, REPEAT: "disagreement with clean labels = repeat-call disagreement"}
KEYS = {WHOLE: "haiku/A", "B": "haiku/B", "B_r2": "haiku/B-r2", "C": "haiku/C", "C_r2": "haiku/C-r2"}


def load(log=print) -> pd.DataFrame:
    """The steps of the Claude one-goal run's proofs (the ``cog`` universe of ``annotation_matrix``, in
    (proof, step) order) with one column per Haiku label set (``KEYS``)."""
    AM.default_registry()
    missing = [k for k in KEYS.values() if k not in AM.REGISTRY]
    if missing:
        raise SystemExit(f"label sets not registered (is data/repro/claude_one_goal present?): {missing}")
    sets = [AM.REGISTRY["haiku/A"]] + [ls for ls in AM.REGISTRY.values() if ls.universe == "cog"]
    data = AM.load_data(AM.default_paths(), sets, log)
    st = data.st.iloc[data.universes["cog"]].reset_index(drop=True)
    st = st.rename(columns={v: k for k, v in KEYS.items()})
    keep = [c for c in st.columns if c not in {ls.key for ls in sets}]
    return st[keep]


def base_stats(d, W: np.ndarray, clean: str, ref: str, extra: tuple[str, ...] = ()) -> dict:
    """``rho_wp`` of both labellings on the same matched pairs, their paired gap, and the switch rates."""
    m = NL.Matcher(d, d.lag == 1, (d.lag >= NL.FAR[0]) & (d.lag <= NL.FAR[1]))
    Ac, Fc = m.parts(NL.switches(d, d.codes[clean]))
    Ar, Fr = m.parts(NL.switches(d, d.codes[ref]))
    bc, br = NL.boot_ratio(W, Ac, Fc), NL.boot_ratio(W, Ar, Fr)
    out = {"steps": d.n_common, "steps_in_pairs": len(d.rows), "proofs": int(d.P),
           "rho_clean": float(Ac.sum() / Fc.sum()), "rho_clean_ci": interval(bc),
           "rho_ref": float(Ar.sum() / Fr.sum()), "rho_ref_ci": interval(br),
           "gap": float(Ar.sum() / Fr.sum() - Ac.sum() / Fc.sum()), "gap_ci": interval(br - bc),
           "clean_adjacent": NL.observed_stat(d, d.codes[clean], "adjacent"),
           "clean_far": NL.observed_stat(d, d.codes[clean], "far"),
           "ref_adjacent": NL.observed_stat(d, d.codes[ref], "adjacent"),
           "ref_far": NL.observed_stat(d, d.codes[ref], "far"),
           "disagreement": float((d.codes[clean] != d.codes[ref]).mean()),
           "n_adjacent_matched": int(m.N.sum()), "coverage": float(m.N.sum() / max(m.n_near, 1))}
    for e in extra:                       # e.g. the repeat call, on the steps it labelled within the design
        x = d.codes[e]
        out[f"{e}_steps"] = int((x >= 0).sum())
    return out


def run(out: str | Path = DEFAULT_OUT, *, reps: int = 1000, n_boot: int = 2000, seed: int = 0, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(log)
    log(f"steps: {len(st):,} in {st['proof_id'].nunique():,} proofs")
    log("goal-text matrices")
    M = C.build_matrices(st, log=lambda *_: None)
    S: dict = {"reps": reps, "n_boot": n_boot, "seed": seed,
               "inputs": ("Inputs: `data/repro/pilot_steps.parquet`, `data/repro/pilot_judge_labels.parquet` (Haiku "
                          "whole-proof labels, haiku/A) and `data/repro/claude_one_goal/labels.parquet` (Haiku one "
                          "goal per request: haiku/B goal + statement, haiku/C goal only, and their repeat calls -r2). "
                          f"Pairs of labelled steps of one proof up to {C.MAX_LAG} labelled positions apart; cells: "
                          f"confound's all-three-measures cells on the run's {st['proof_id'].nunique():,} proofs; "
                          f"seed {seed}."),
               "noise": {}, "denoise": {}}
    rows = []
    for ctx in CONTEXTS:
        rep = f"{ctx}_r2"
        d = NL.design(st, [WHOLE, ctx], M, extra_cols=(rep,))
        W = proof_bootstrap(d.P, n_boot, seed)
        base = base_stats(d, W, WHOLE, ctx, extra=(rep,))
        log(f"{ctx}: {base['steps']:,} steps, {base['proofs']:,} proofs; rho whole {base['rho_clean']:.3f}, "
            f"one goal {base['rho_ref']:.3f}")
        log(f"reverse direction {ctx}")
        S["denoise"][ctx] = dn = NL.denoise(d, W, one=ctx, second=rep, clean=WHOLE)
        configs = []
        plan = [(t, dist, None) for t in NL.TARGETS for dist in NL.DISTS]
        plan += [("disagreement", dist, dn["disagreement_two_calls"]) for dist in NL.DISTS]
        for target, dist, value in plan:
            kind = REPEAT if value is not None else target
            log(f"noise {ctx}: {kind}, {dist}")
            r = NL.noise_config(d, WHOLE, ctx, W, dist, target, reps=reps, seed=seed, value=value)
            r["kind"] = kind
            configs.append(r)
            rows.append({"context": ctx, **{k: v for k, v in r.items() if not isinstance(v, (list, dict))},
                         **{f"{k}_lo": v[0] for k, v in r.items() if isinstance(v, list)},
                         **{f"{k}_hi": v[1] for k, v in r.items() if isinstance(v, list)},
                         **{f"achieved_{k}": v for k, v in r["achieved"].items()}})
        S["noise"][ctx] = {"base": base, "configs": configs}
        del d, W
    S["seconds"] = time.time() - t0
    S = NL._jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(report(S))
    pd.DataFrame(rows).to_csv(out / "noise.csv", index=False)
    log(f"done in {time.time() - t0:.0f}s")
    return S


# --------------------------------------------------------------------------- report

_f, _ci, _pct = NL._f, NL._ci, NL._pct


def _share(r: dict, key: str = "share") -> str:
    return f"{_pct(r[key], 0)} {_ci([100 * x for x in r[key + '_ci']], 0)}"


def report(S: dict) -> str:
    L = ["# Label noise and Haiku's whole-proof vs one-goal gap", "", S["inputs"], "",
         "Method: `noise_lag` Part 1 (see its REPORT.md) on Haiku's own labels.  Independent noise is added to the "
         "whole-proof labels: each label replaced with probability q by the label of a random step (all steps; same "
         "proof; or the one-goal label of a random step of the same proof).  q is set in closed form so that the "
         "expected far-pair (lag 3 to 10) switch rate, adjacent switch rate, or disagreement with the clean labels "
         "equals the one-goal labels' value.  rho_wp over "
         f"{S['reps']} seeded noise replicates (mean, 2.5-97.5% range); 95% percentile intervals from {S['n_boot']} "
         "proof bootstrap resamples.  Share of gap = (rho noised - rho whole) / (rho one goal - rho whole); "
         "'all noise' is the share at q = 1 (rho_wp = 1 in expectation).  The last three rows of each table set the "
         "disagreement with the clean labels to the disagreement of the two calls of the same one-goal request "
         "(repeat call): noise as large as the call-to-call instability of Haiku's one-goal labels.", ""]
    for ctx, name in CONTEXTS.items():
        N = S["noise"][ctx]
        b = N["base"]
        L += [f"## Whole proof vs one goal, {name} (haiku/A vs haiku/{ctx}; {b['steps']:,} steps, {b['proofs']:,} "
              "proofs)", "",
              f"rho_wp whole proof {_f(b['rho_clean'])} {_ci(b['rho_clean_ci'])}; one goal {_f(b['rho_ref'])} "
              f"{_ci(b['rho_ref_ci'])}; gap {_f(b['gap'])} {_ci(b['gap_ci'])} ({b['n_adjacent_matched']:,} matched "
              f"adjacent pairs, {_pct(b['coverage'])} of adjacent pairs).  Whole proof: adjacent switch "
              f"{_pct(b['clean_adjacent'])}, far switch {_pct(b['clean_far'])}; one goal: adjacent "
              f"{_pct(b['ref_adjacent'])}, far {_pct(b['ref_far'])}; step disagreement {_pct(b['disagreement'])}.", "",
              "| target | noise from | q | adjacent / far switch, disagreement after noise | rho_wp mean "
              "[2.5-97.5% of replicates] | rho_wp [95% CI] | share of gap [95% CI] | gap left [95% CI] |",
              "|---|---|---|---|---|---|---|---|"]
        for r in N["configs"]:
            a = r["achieved"]
            head = f"| {KIND_TEXT[r['kind']]} = {_pct(r['target_value'])} | {NL.DIST_TEXT[r['dist']]} | "
            if not r["reached"]:
                L.append(head + f"not reached: q = 1 gives {_pct(a['adjacent'])} / {_pct(a['far'])}, "
                         f"{_pct(a['disagreement'])} | | | | |")
                continue
            L.append(head + f"{_f(r['q'])} | {_pct(a['adjacent'])} / {_pct(a['far'])}, {_pct(a['disagreement'])} | "
                     f"{_f(r['rho_noised_mean'])} {_ci(r['rho_noised_range'])} | {_f(r['rho_noised_expected'])} "
                     f"{_ci(r['rho_noised_ci'])} | {_share(r)} | {_f(r['gap_left'])} {_ci(r['gap_left_ci'])} |")
        r0 = N["configs"][0]
        L += ["", f"All noise (q = 1): share {_share(r0, 'share_full_noise')}.", ""]
        dn = S["denoise"][ctx]
        pa = dn["pairs_both_agree"]
        L += [f"### Reverse direction: the repeat call (haiku/{ctx}-r2)", "",
              f"Steps with both calls: {dn['steps_with_second_call']:,} ({dn['proofs_with_second_call']:,} proofs).  "
              f"The two calls of the same request disagree on {_pct(dn['disagreement_two_calls'])} "
              f"{_ci([100 * x for x in dn['disagreement_two_calls_ci']], 1)} of steps.  Moment correction "
              "rho = (a - d) / (f - d): one-goal rho_wp "
              f"{_f(dn['rho_one'])} {_ci(dn['rho_one_ci'])} becomes {_f(dn['rho_denoised'])} "
              f"{_ci(dn['rho_denoised_ci'])}; gap to the whole-proof labels {_f(dn['gap'])} {_ci(dn['gap_ci'])} "
              f"before, {_f(dn['gap_denoised'])} {_ci(dn['gap_denoised_ci'])} after.", "",
              f"Matched adjacent pairs whose two steps got the same area from both calls: "
              f"{pa[WHOLE]['n_near_matched']:,} ({pa[WHOLE]['n_proofs_matched']:,} proofs); whole proof "
              f"{_f(pa[WHOLE]['ratio'])} {_ci(pa[WHOLE]['ci'])}, one goal {_f(pa[ctx]['ratio'])} {_ci(pa[ctx]['ci'])}, "
              f"whole over one goal {_f(pa['paired_clean_over_one']['ratio'])} "
              f"{_ci(pa['paired_clean_over_one']['ci'])}.", ""]
    L += [f"Run time {S.get('seconds', 0):.0f} s.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--reps", type=int, default=1000)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    logf = open(out / "run.log", "w")

    def log(msg):
        line = f"[{time.strftime('%H:%M:%S')}] {msg}"
        print(line, flush=True)
        logf.write(line + "\n")
        logf.flush()

    run(a.out, reps=a.reps, n_boot=a.n_boot, seed=a.seed, log=log)
    return 0


if __name__ == "__main__":
    sys.exit(main())
