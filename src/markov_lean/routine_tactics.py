"""Does the headline order statistic depend on routine tactics or on the logic / order / computer-science areas?

    python -m markov_lean.routine_tactics --steps data/repro/pilot_steps.parquet \\
        --labels data/repro/pilot_judge_labels.parquet \\
        --extra "Step batched (A)=path.parquet#batched" ... --out results/robustness/routine_tactics

A reviewer asked whether the within-proof matched ratio ``rho_wp`` (``confound.py``; 0.90 [0.87, 0.92] for the
consensus of the two Claude judges with all three goal-similarity measures matched) and the proof-level
prevalence (the share of proofs whose labels change area at least once) are carried by two kinds of label
that say little about the mathematics of a proof:

1. **Routine tactics.**  Automation that discharges side conditions or normalises expressions in any area
   (``linarith``, ``positivity``, ``norm_num``, ``simp`` and similar).  A judge may give such a step the area of
   the inequality or the cast it closes (order, real functions) rather than the area of the proof.
2. **Non-areas.**  MSC 2020 classes 03 (mathematical logic and foundations), 06 (order, lattices) and 68
   (computer science).  Labels in these classes can describe Lean's own logic, an ordering side goal or the
   proof assistant rather than the mathematics.

Each exclusion is applied by removing the excluded steps from a labeller's labelled sequence (so the remaining
steps become each other's neighbours) and recomputing everything from scratch: the pairs up to 10 labelled
positions apart, the three similarity measures, the quantile cells (``Pairs.cells("all3")``) and the matched
ratio.  A second form of the routine exclusion keeps every step in place and drops only the pairs with a
routine step at either end (``pairs:`` rows), so adjacency is the original one.

Routine lists (head tactic, ``bridges.tactic_name``), stated in full in the report:

* ``ROUTINE`` (main): arithmetic and order closers, the ``simp`` family, cast normalisers and general
  automation, listed below;
* ``ARITH`` (narrow): only the arithmetic and order closers;
* ``closing`` (defined from the data, not from names): every step whose tactic leaves fewer goals than it found.

For every labeller (Claude consensus, Haiku, Sonnet on the 8,423 pilot proofs; any extra NVIDIA-hosted judge
label sets passed with ``--extra``, kept to the proofs that the same file labels in its batched condition,
i.e. the run's sample) and every variant: steps and proofs removed, ``rho_wp`` with a 95% proof
bootstrap interval, its ratio to the same labeller's unexcluded ``rho_wp`` (paired bootstrap over the same
resampled proofs), and the proof-level statistics (share of proofs with at least one switch, adjacent switch
rate, share of steps off the proof's most common area) with 95% proof bootstrap intervals.

No API call; reads only saved labels and LeanDojo states.  Outputs: ``summary.json``, ``REPORT.md``,
``variants.csv``, ``tactics.csv``, ``routine_steps.csv``, ``routine_tactics.{pdf,png}``.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as C
from .bridges import read_table, tactic_name
from .context_free import interval, proof_bootstrap
from .switches import KEY

OUT = "results/robustness/routine_tactics"
FIG = "paper/figures/fig_routine_tactics"

# Arithmetic and order side-condition closers: decision procedures and normal-form provers for (in)equalities.
ARITH = frozenset({
    "linarith", "nlinarith", "positivity", "norm_num", "norm_num1", "omega", "decide", "ring", "ring_nf",
    "ring1", "field_simp", "polyrith", "linear_combination", "bound", "abel", "abel_nf", "group",
    "noncomm_ring", "compute_degree", "interval_cases", "zify", "qify", "push_neg"})
# The simp family and cast normalisers: rewrite to a normal form with the simp set or cast lemmas.
SIMP = frozenset({
    "simp", "simp_all", "simpa", "dsimp", "simp_rw", "simp_arith", "norm_cast", "push_cast", "exact_mod_cast",
    "rw_mod_cast", "assumption_mod_cast", "apply_mod_cast", "lift"})
# General automation and one-word closers that do not name a lemma.
AUTO = frozenset({
    "aesop", "aesop_cat", "tauto", "itauto", "trivial", "rfl", "exact_rfl", "assumption", "contradiction",
    "infer_instance", "inferInstance", "continuity", "measurability", "fun_prop", "cc", "exact?", "apply?",
    "simp?", "decide!", "native_decide", "norm_fin", "exacts", "solve_by_elim", "constructorm", "split_ands",
    "exfalso", "absurd"})
ROUTINE = ARITH | SIMP | AUTO
NON_AREAS = ("03", "06", "68")
NON_AREA_NAMES = {"03": "mathematical logic and foundations", "06": "order, lattices, ordered algebraic structures",
                  "68": "computer science"}
VARIANTS = [  # (key, steps dropped by the tactic rule, drop non-area labels, form)
    ("all steps", None, False, "steps"),
    ("no routine", "routine", False, "steps"),
    ("no arithmetic closers", "arith", False, "steps"),
    ("no closing steps", "closing", False, "steps"),
    ("no 03/06/68", None, True, "steps"),
    ("no routine, no 03/06/68", "routine", True, "steps"),
    ("pairs: no routine end", "routine", False, "pairs"),
]


def n_goals(states: pd.Series) -> np.ndarray:
    s = states.fillna("").astype(str)
    g = s.str.count("⊢").to_numpy()
    return np.where(s.str.strip().eq("no goals"), 0, g)


def tactic_flags(steps: pd.DataFrame) -> dict[str, np.ndarray]:
    tn = steps.tactic.map(tactic_name).astype(str)
    nb, na = n_goals(steps.state_before), n_goals(steps.state_after)
    closing = (na < nb) | steps.state_after.fillna("").astype(str).str.strip().eq("no goals").to_numpy()
    return {"name": tn.to_numpy(object), "routine": tn.isin(ROUTINE).to_numpy(), "arith": tn.isin(ARITH).to_numpy(),
            "closing": np.asarray(closing, bool)}


# --------------------------------------------------------------------------- one labeller, one variant


def proof_stats(pr: C.Pairs, adj_keep: np.ndarray | None, W: np.ndarray) -> dict:
    """Proof-level statistics of a ``Pairs`` set: share of proofs with a switch between adjacent labelled steps,
    adjacent switch rate (switches / moves, proof bootstrap of the ratio), share of steps off the proof's most
    common area.  ``adj_keep`` restricts the adjacent pairs (the ``pairs:`` form)."""
    adj = pr.lag == 1
    if adj_keep is not None:
        adj = adj & adj_keep
    P = pr.P
    moves = np.bincount(pr.proof[adj], minlength=P).astype(float)
    sw = np.bincount(pr.proof[adj], weights=pr.switch[adj].astype(float), minlength=P)
    has = (sw > 0).astype(float)
    ok = moves > 0
    K = int(pr.y.max()) + 1 if len(pr.y) else 1
    cnt = np.bincount(pr.pidx * K + pr.y, minlength=P * K).reshape(P, K)
    off = 1.0 - cnt.max(1) / np.maximum(pr.length, 1)
    Wk = W[:, ok]
    has_b = (Wk @ has[ok]) / Wk.sum(1)
    rate_b = (Wk @ sw[ok]) / (Wk @ moves[ok])
    off_b = (Wk @ off[ok]) / Wk.sum(1)
    return {"n_proofs": int(ok.sum()), "n_moves": int(moves.sum()),
            "has_switch": float(has[ok].mean()), "has_switch_ci": interval(has_b),
            "switch_rate": float(sw.sum() / moves.sum()), "switch_rate_ci": interval(rate_b),
            "off_mode": float(off[ok].mean()), "off_mode_ci": interval(off_b)}


def one(steps: pd.DataFrame, label: np.ndarray, M: dict, drop: np.ndarray, form: str, gid: np.ndarray,
        Wg: np.ndarray, n_boot: int, seed: int) -> tuple[dict, dict]:
    """``label`` for every step row (None = unlabelled), ``drop`` the excluded rows, ``gid`` each row's proof
    index in the global proof order of ``Wg`` (the paired bootstrap)."""
    lab = np.asarray(label, dtype=object).copy()
    routine_end = None
    if form == "steps":
        lab[drop] = None
    pr = C.Pairs(steps, lab, M)
    W = proof_bootstrap(pr.P, n_boot, seed)
    keep = None
    if form == "pairs":
        rd = drop[pr.rows]
        keep = ~(rd[pr.I] | rd[pr.J])
        routine_end = keep
    r = C.matched_ratio(pr.switch, pr.lag, pr.cells("all3"), pr.proof, pr.P, keep=keep, W=W)
    A, N, F, _ = r["_per_proof"]
    g = gid[pr.rows][np.searchsorted(pr.pidx, np.arange(pr.P))]       # global index of each proof of pr
    Ag = np.zeros(Wg.shape[1]); Fg = np.zeros(Wg.shape[1])
    np.add.at(Ag, g, A); np.add.at(Fg, g, F)
    out = {"labelled_steps": int(len(pr.rows)), "proofs_2plus": int(pr.P),
           "adjacent_pairs": r["n_adjacent"], "adjacent_matched": r["n_adjacent_matched"],
           "coverage": r["coverage"], "adjacent_rate": r["adjacent_rate"], "far_rate_matched": r["far_rate_matched"],
           "rho_wp": r["ratio_wp"], "rho_wp_ci": r.get("ratio_wp_ci"), "mh_z": r["mh_z"]}
    out.update(proof_stats(pr, routine_end, W))
    return out, {"A": Ag, "F": Fg}


def run_labeller(name: str, steps: pd.DataFrame, label: np.ndarray, M: dict, flags: dict, n_boot: int,
                 seed: int, log=print) -> list[dict]:
    lab = pd.Series(np.asarray(label, dtype=object))
    has_lab = lab.notna().to_numpy() & (lab.astype(str).str.len() > 0).to_numpy()
    pids = steps.proof_id.to_numpy()
    gnames, gid = np.unique(pids, return_inverse=True)
    Wg = proof_bootstrap(len(gnames), n_boot, seed + 1)
    nonarea = has_lab & lab.astype(str).isin(NON_AREAS).to_numpy()
    rows, base = [], None
    for key, rule, na, form in VARIANTS:
        t0 = time.time()
        drop = np.zeros(len(steps), bool)
        if rule:
            drop |= flags[rule]
        if na:
            drop |= nonarea
        r, parts = one(steps, label, M, drop & has_lab if form == "steps" else drop, form, gid, Wg, n_boot, seed)
        r.update({"labeller": name, "variant": key, "form": form,
                  "labelled_steps_removed": int((drop & has_lab).sum()) if form == "steps" else 0,
                  "pairs_rule_steps": int((drop & has_lab).sum()) if form == "pairs" else 0})
        if base is None:
            base = (r, parts)
        else:
            b, bp = base
            r["labelled_steps_removed_share"] = r["labelled_steps_removed"] / max(b["labelled_steps"], 1)
            r["proofs_removed"] = b["proofs_2plus"] - r["proofs_2plus"]
            bb = (Wg @ bp["A"]) / (Wg @ bp["F"])
            vb = (Wg @ parts["A"]) / np.where(Wg @ parts["F"] > 0, Wg @ parts["F"], np.nan)
            r["rho_wp_over_all"] = r["rho_wp"] / b["rho_wp"]
            r["rho_wp_over_all_ci"] = interval(vb / bb)
        rows.append(r)
        log(f"  {name:28s} {key:26s} rho_wp {r['rho_wp']:.3f} {np.round(r['rho_wp_ci'], 3).tolist()} "
            f"has_switch {r['has_switch']:.3f} steps {r['labelled_steps']} ({time.time() - t0:.0f}s)")
    return rows


def paired_vs_consensus(name: str, steps: pd.DataFrame, cons: np.ndarray, other: np.ndarray, M: dict, flags: dict,
                        n_boot: int, seed: int, log=print) -> list[dict]:
    """The consensus and another labeller on the steps both label, with the same exclusions applied to both (a step
    leaves when either label is a non-area), so both use the same pairs and cells; ratio of their ``rho_wp`` with a
    paired proof bootstrap.  With a one-goal labeller (one goal per request) as the second, the ratio is the
    calibrated order effect of ``calibration.run_one_goal``."""
    c = pd.Series(np.asarray(cons, dtype=object))
    o = pd.Series(np.asarray(other, dtype=object))
    common = (c.notna() & o.notna()).to_numpy()
    nonarea = (c.astype(str).isin(NON_AREAS) | o.astype(str).isin(NON_AREAS)).to_numpy()
    rows = []
    for key, rule, na, form in VARIANTS:
        if form != "steps":
            continue
        drop = np.zeros(len(steps), bool)
        if rule:
            drop |= flags[rule]
        if na:
            drop |= nonarea
        keep = common & ~drop
        pc = C.Pairs(steps, np.where(keep, c.to_numpy(object), None), M)
        po = C.Pairs(steps, np.where(keep, o.to_numpy(object), None), M)
        assert pc.P == po.P and len(pc.lag) == len(po.lag)
        W = proof_bootstrap(pc.P, n_boot, seed)
        cell = pc.cells("all3")
        rc_ = C.matched_ratio(pc.switch, pc.lag, cell, pc.proof, pc.P, W=W)
        ro = C.matched_ratio(po.switch, po.lag, cell, po.proof, po.P, W=W)
        pr = C.paired_ratio(rc_, ro, W)
        rows.append({"labeller": name, "variant": key, "steps": int(keep.sum()), "proofs_2plus": int(pc.P),
                     "rho_wp_consensus": rc_["ratio_wp"], "rho_wp_consensus_ci": rc_.get("ratio_wp_ci"),
                     "rho_wp_other": ro["ratio_wp"], "rho_wp_other_ci": ro.get("ratio_wp_ci"),
                     "consensus_over_other": pr["ratio"], "consensus_over_other_ci": pr["ci"]})
        log(f"  paired {name:40s} {key:26s} consensus {rc_['ratio_wp']:.3f} other {ro['ratio_wp']:.3f} "
            f"ratio {pr['ratio']:.3f} {np.round(pr['ci'], 3).tolist()}")
    return rows


# --------------------------------------------------------------------------- descriptive tables


def tactic_table(steps: pd.DataFrame, flags: dict, cons: np.ndarray, top: int = 40) -> pd.DataFrame:
    lab = pd.Series(cons, dtype=object)
    d = pd.DataFrame({"tactic": flags["name"], "closing": flags["closing"], "labelled": lab.notna().to_numpy(),
                      "nonarea": lab.astype(str).isin(NON_AREAS).to_numpy()})
    g = d.groupby("tactic").agg(steps=("closing", "size"), closing_share=("closing", "mean"),
                                consensus_labelled=("labelled", "sum"), non_area_steps=("nonarea", "sum"))
    g["share_of_steps"] = g.steps / len(d)
    g["non_area_share_of_labelled"] = g.non_area_steps / g.consensus_labelled.replace(0, np.nan)
    g["list"] = ["arith" if t in ARITH else "simp" if t in SIMP else "auto" if t in AUTO else "" for t in g.index]
    return g.sort_values("steps", ascending=False).head(top).reset_index()


def routine_steps_table(flags: dict, cons: np.ndarray) -> pd.DataFrame:
    """Area mix of consensus-labelled steps by tactic kind: are routine steps labelled differently?"""
    lab = pd.Series(cons, dtype=object)
    ok = lab.notna().to_numpy()
    kind = np.where(flags["routine"], "routine", "other")
    t = pd.crosstab(lab[ok].astype(str).to_numpy(), kind[ok], normalize="columns")
    t.index.name = "area"
    return t.sort_values("routine", ascending=False).head(12).reset_index()


# --------------------------------------------------------------------------- report and figure


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d=3):
    if not isinstance(v, (list, tuple)) or len(v) != 2 or not all(np.isfinite(v)):
        return "n/a"
    return f"[{v[0]:.{d}f}, {v[1]:.{d}f}]"


def report(S: dict, rows: pd.DataFrame, tac: pd.DataFrame, mix: pd.DataFrame, Pd: pd.DataFrame | None = None) -> str:
    L = ["# Headline ratio and proof-level prevalence without routine tactics or the 03 / 06 / 68 areas", "",
         S["inputs"], "", "## Rules", "",
         f"- Routine tactics (main list, head tactic): {', '.join(sorted(ROUTINE))}.",
         f"- Arithmetic closers (narrow list): {', '.join(sorted(ARITH))}.",
         "- Closing steps (from the data): the tactic leaves fewer goals than it found (count of the turnstile in the "
         "printed state, `no goals` = 0).",
         f"- Non-areas: {', '.join(f'{k} ({v})' for k, v in NON_AREA_NAMES.items())}; a step with such a label is "
         "treated as unlabelled.",
         "- `steps` form: excluded steps leave the labelled sequence, so their neighbours become adjacent; pairs, cells "
         "and ratios are recomputed. `pairs` form: steps stay in place; adjacent and far pairs with a routine step "
         "at either end are dropped.", "",
         "rho_wp: within-proof matched ratio, all three similarity measures (Pairs.cells('all3')); 95% proof "
         "bootstrap. Ratio to all steps: paired bootstrap over the same resampled proofs. Proof-level: share of proofs "
         "(2+ labelled steps) with at least one switch between adjacent labelled steps; adjacent switch rate; share "
         "of a proof's steps off its most common area.", ""]
    for lab in rows.labeller.unique():
        R = rows[rows.labeller == lab]
        L += [f"## {lab}", "",
              "| variant | labelled steps (removed) | proofs 2+ (removed) | adjacent matched (coverage) | rho_wp [95% CI] "
              "| / all steps [95% CI] | proofs with a switch [95% CI] | adjacent switch rate [95% CI] |",
              "|---|---|---|---|---|---|---|---|"]
        for _, r in R.iterrows():
            rem = r.get("labelled_steps_removed", 0) or r.get("pairs_rule_steps", 0)
            remshare = r.get("labelled_steps_removed_share")
            remtxt = (f"{int(r.labelled_steps):,} (-{int(rem):,}, {remshare:.1%})" if r.form == "steps"
                      and isinstance(remshare, float) and np.isfinite(remshare)
                      else f"{int(r.labelled_steps):,}" + (f" ({int(rem):,} routine kept in place)" if r.form == "pairs"
                                                           else ""))
            prm = r.get("proofs_removed")
            prtxt = f"{int(r.proofs_2plus):,}" + (f" (-{int(prm):,})" if isinstance(prm, (int, float)) and
                                                  np.isfinite(prm) and prm else "")
            L.append(f"| {r.variant} | {remtxt} | {prtxt} | {int(r.adjacent_matched):,} ({r.coverage:.0%}) | "
                     f"**{_f(r.rho_wp)}** {_ci(r.rho_wp_ci)} | {_f(r.get('rho_wp_over_all'))} "
                     f"{_ci(r.get('rho_wp_over_all_ci'))} | {_f(r.has_switch)} {_ci(r.has_switch_ci)} | "
                     f"{_f(r.switch_rate)} {_ci(r.switch_rate_ci)} |")
        L.append("")
    if Pd is not None and len(Pd):
        L += ["## Consensus against a one-goal labeller on the same steps", "",
              "Steps labelled by both; a step leaves when either label is 03/06/68; same pairs and cells for both; "
              "paired proof bootstrap. The ratio is the order effect beyond what a labeller reading one goal at a time "
              "shows on the same pairs.", "",
              "| labeller | variant | steps | proofs | consensus rho_wp | other rho_wp | consensus / other [95% CI] |",
              "|---|---|---|---|---|---|---|"]
        for _, r in Pd.iterrows():
            L.append(f"| {r.labeller} | {r.variant} | {int(r.steps):,} | {int(r.proofs_2plus):,} | "
                     f"{_f(r.rho_wp_consensus)} {_ci(r.rho_wp_consensus_ci)} | {_f(r.rho_wp_other)} "
                     f"{_ci(r.rho_wp_other_ci)} | **{_f(r.consensus_over_other)}** {_ci(r.consensus_over_other_ci)} |")
        L.append("")
    L += ["## Most common head tactics (all pilot steps)", "",
          "| tactic | list | steps | share of steps | closing share | consensus-labelled | of which 03/06/68 |",
          "|---|---|---|---|---|---|---|"]
    for _, r in tac.iterrows():
        L.append(f"| `{r.tactic}` | {r['list'] or '-'} | {int(r.steps):,} | {r.share_of_steps:.1%} | "
                 f"{r.closing_share:.0%} | {int(r.consensus_labelled):,} | {_f(r.non_area_share_of_labelled, 3)} |")
    L += ["", "## Area mix of consensus-labelled steps, routine vs other (column shares)", "",
          "| area | routine | other |", "|---|---|---|"]
    for _, r in mix.iterrows():
        L.append(f"| {r.area} | {r.get('routine', 0):.3f} | {r.get('other', 0):.3f} |")
    L.append("")
    return "\n".join(L)


def display_name(labeller: str) -> str:
    """Legend name of a labeller as the paper words it (v24): a ``batched`` label set is the judge reading the whole
    proof, and ``names hidden`` is the run that hides the theorem's name and statement (statement hidden). v26: the
    NVIDIA-hosted ``Step`` label sets are named for the StepFun judge, as in the text."""
    name = labeller.replace("batched", "whole proof").replace("names hidden", "statement hidden")
    return "StepFun " + name[len("Step "):] if name.startswith("Step ") else name


def redraw(out: str = OUT, fig_stem: str | None = FIG) -> None:
    """Redraw the figure from the saved ``summary.json`` rows (no labels or states read)."""
    rows = pd.DataFrame(json.loads((Path(out) / "summary.json").read_text())["rows"])
    figure(rows, Path(out), fig_stem)


def figure(rows: pd.DataFrame, out: Path, fig_stem: str | None) -> None:
    import matplotlib.pyplot as plt

    from . import style
    labs = list(rows.labeller.unique())
    variants = [v[0] for v in VARIANTS]
    roles = {labs[0]: style.ROLE["result"]}
    others = [style.ROLE["baseline"], style.ROLE["secondary"], style.ROLE["control"], style.ROLE["context"],
              (style.COLORS["blue_light"], "P"), (style.COLORS["gray_light"], "X"), (style.COLORS["red_dark"], "*")]
    for k, lab in enumerate(labs[1:]):
        roles[lab] = others[k % len(others)]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 0.42 * len(variants) + 1.3), sharey=True,
                                 layout="constrained")
        off = np.linspace(-0.3, 0.3, len(labs)) if len(labs) > 1 else [0.0]
        for ax, (col, lo_hi, xl) in zip(axes, [("rho_wp", "rho_wp_ci", r"within-proof matched ratio $\rho_{\mathrm{wp}}$"),
                                                ("has_switch", "has_switch_ci", "share of proofs with a switch")]):
            for k, lab in enumerate(labs):
                R = rows[rows.labeller == lab].set_index("variant").reindex(variants)
                y = np.arange(len(variants)) + off[k]
                ci = np.array([v if isinstance(v, (list, tuple)) else [np.nan, np.nan] for v in R[lo_hi]])
                c, m = roles[lab]
                ax.errorbar(R[col], y, xerr=[R[col] - ci[:, 0], ci[:, 1] - R[col]], fmt=m, color=c, ms=4,
                            lw=1, capsize=0, label=display_name(lab))
            if col == "rho_wp":
                ax.axvline(1.0, **style.REFERENCE_LINE)
            ax.set_xlabel(xl)
        axes[0].set_yticks(range(len(variants)), variants)
        axes[0].invert_yaxis()
        h, l = axes[0].get_legend_handles_labels()
        fig.legend(h, l, loc="outside lower center", ncol=3, frameon=False, fontsize=8)
        style.panel_labels(axes, xs=[-0.62, -0.08])
        style.save(fig, out / "routine_tactics")
        if fig_stem:
            style.save(fig, fig_stem, png=False)
        style.check(fig, out / "routine_tactics")
        plt.close(fig)


# --------------------------------------------------------------------------- main


def parse_extra(spec: str) -> tuple[str, str, str, str | None]:
    """``name=path#suffix[@sample.json]``: label rows of ``path`` whose judge ends with ``#suffix``, kept to the
    ``proof_ids`` of the run's ``sample.json`` when given."""
    name, rest = spec.split("=", 1)
    path, suf = rest.rsplit("#", 1)
    sample = None
    if "@" in suf:
        suf, sample = suf.split("@", 1)
    return name.strip(), path, "#" + suf, sample


def git_sha() -> str:
    try:
        return subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    except Exception:
        return ""


def run(steps_path: str, labels_path: str, extra: list[str], out: str = OUT, fig: str | None = FIG,
        n_boot: int = 2000, seed: int = 0, notes: list[str] | None = None, log=print) -> dict:
    from .expert_labels import norm_code

    t0 = time.time()
    out_p = Path(out)
    out_p.mkdir(parents=True, exist_ok=True)
    D = C.load_pilot(labels_path, steps_path, None)
    st = D["steps"]
    sa = read_table(steps_path)[["proof_id", "step", "state_after"]].copy()
    sa["proof_id"] = sa.proof_id.astype(str)
    sa["step"] = pd.to_numeric(sa.step).astype("int64")
    st = st.merge(sa.drop_duplicates(KEY), on=KEY, how="left")
    labellers = {"Claude consensus": st.consensus.to_numpy(object), "Haiku": st.haiku.to_numpy(object),
                 "Sonnet": st.sonnet.to_numpy(object)}
    extra_info = {}
    for spec in extra or []:
        name, path, suf, sample_path = parse_extra(spec)
        lab = read_table(path)
        lab = lab[(pd.to_numeric(lab.step) >= 0) & lab.judge.astype(str).str.endswith(suf)].copy()
        lab["proof_id"] = lab.proof_id.astype(str)
        lab["step"] = pd.to_numeric(lab.step).astype("int64")
        lab = lab.drop_duplicates(KEY)
        sample = set(map(str, json.loads(Path(sample_path).read_text())["proof_ids"])) if sample_path else set()
        if sample:   # keep the run's proof sample (one-goal files also hold single expert-check steps of other proofs)
            lab = lab[lab.proof_id.isin(sample)]
        lab["area"] = lab.msc.map(norm_code)
        m = st[KEY].merge(lab[KEY + ["area"]], on=KEY, how="left")
        labellers[name] = m.area.to_numpy(object)
        extra_info[name] = {"path": Path(path).name, "judge_suffix": suf, "label_rows": int(len(lab)),
                            "rows_matched_to_pilot_steps": int(m.area.notna().sum()),
                            "proofs": int(lab.proof_id.nunique()), "sample_proofs": len(sample)}
        log(f"{name}: {extra_info[name]}")
    log("building similarity matrices")
    M = C.build_matrices(st, log=log)
    flags = tactic_flags(st)
    rows = []
    for name, lab in labellers.items():
        rows += run_labeller(name, st, lab, M, flags, n_boot, seed, log=log)
    R = pd.DataFrame(rows)
    paired = []
    for name in [n for n in labellers if "one goal" in n]:
        paired += paired_vs_consensus(name, st, labellers["Claude consensus"], labellers[name], M, flags, n_boot,
                                      seed, log=log)
    Pd = pd.DataFrame(paired)
    tac = tactic_table(st, flags, labellers["Claude consensus"])
    mix = routine_steps_table(flags, labellers["Claude consensus"])
    S = {"seed": seed, "n_boot": n_boot, "git": git_sha(), "extra": extra_info, "notes": notes or [],
         "routine": sorted(ROUTINE), "arith": sorted(ARITH), "simp": sorted(SIMP), "auto": sorted(AUTO),
         "non_areas": NON_AREA_NAMES,
         "step_shares": {"routine": float(flags["routine"].mean()), "arith": float(flags["arith"].mean()),
                         "closing": float(flags["closing"].mean()), "n_steps": int(len(st)),
                         "n_proofs": int(st.proof_id.nunique())},
         "inputs": (f"Inputs: `{steps_path}`, `{labels_path}`"
                    + (f"; NVIDIA-hosted Step label sets: {', '.join(extra_info)}" if extra_info else "")
                    + f". {len(st):,} steps of {st.proof_id.nunique():,} pilot proofs. Pairs up to 10 labelled "
                      f"positions apart; adjacent = lag 1, far = lag 3-10. {n_boot} proof bootstrap resamples, "
                      f"seed {seed}." + (" " + " ".join(notes) if notes else "")),
         "rows": json.loads(R.to_json(orient="records")),
         "paired_vs_consensus": json.loads(Pd.to_json(orient="records")) if len(Pd) else []}
    S["seconds"] = round(time.time() - t0)
    (out_p / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    flat = R.copy()
    for c in [c for c in flat.columns if c.endswith("_ci")]:
        flat[c + "_lo"] = flat[c].map(lambda v: v[0] if isinstance(v, list) else np.nan)
        flat[c + "_hi"] = flat[c].map(lambda v: v[1] if isinstance(v, list) else np.nan)
        flat = flat.drop(columns=c)
    flat.to_csv(out_p / "variants.csv", index=False)
    tac.to_csv(out_p / "tactics.csv", index=False)
    mix.to_csv(out_p / "routine_steps.csv", index=False)
    if len(Pd):
        Pd.assign(**{k + "_lo": Pd[k].map(lambda v: v[0]) for k in Pd.columns if k.endswith("_ci")},
                  **{k + "_hi": Pd[k].map(lambda v: v[1]) for k in Pd.columns if k.endswith("_ci")}
                  ).drop(columns=[k for k in Pd.columns if k.endswith("_ci")]).to_csv(out_p / "paired.csv", index=False)
    text = report(S, R, tac, mix, Pd)
    (out_p / "REPORT.md").write_text(text)
    try:
        figure(R, out_p, fig)
    except Exception as e:  # the numbers stand without the figure
        log(f"figure failed: {e!r}")
    log(text)
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--extra", action="append", default=[], help="name=path#judge-suffix (repeatable)")
    ap.add_argument("--out", default=OUT)
    ap.add_argument("--figure", default=FIG, help="paper figure stem ('' for none)")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--note", action="append", default=[])
    a = ap.parse_args(argv)
    run(a.steps, a.labels, a.extra, a.out, a.figure or None, n_boot=a.n_boot, seed=a.seed, notes=a.note,
        log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
