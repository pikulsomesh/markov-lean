"""Two follow-ups from existing data: paired goal-tree contrasts between reading contexts, and the no-order
reference for rho_wp as a function of the off-by-one shift share.

    PYTHONPATH=src python -m markov_lean.paired_stats tree  [--n-boot 2000]
    PYTHONPATH=src python -m markov_lean.paired_stats shift --cache E.pkl [--reps 200 --jobs 4]
    PYTHONPATH=src python -m markov_lean.paired_stats report   (or: figure, which also draws fig_paired_stats)

CPU only, no API call, no network.  Outputs in ``results/reframe/paired_stats``.

**Part 1, paired goal-tree contrasts.**  ``tree_edges_contexts`` gives, for each reading context of Claude Haiku
5.5 (A whole proof, B goal and statement, C goal only, D goal with the previous and next goal, E goal with the
names of the lemmas its tactic cites), the tree-edge ratio: the within-proof matched ratio of area switches on
goal-tree edges against pairs 3 to 10 tree edges apart in the same proof and goal-similarity cell, and that ratio
divided by the same ratio of a goal-only classifier trained on the context's own labels (the *calibrated* ratio).
Those intervals are per context.  Here the per-proof parts (adjacent switches ``A`` and matched expectation ``F``)
of every context are put on one proof index, and one set of proof resamples is used for all contexts, so the
contrasts whole over X and whole minus X (X = B, C, D, E) are paired: both sides of a contrast use the same
resampled proofs.  95% percentile intervals.

**Part 2, the no-order reference by shift share.**  ``no_order_null`` simulates labels with no order effect
(goal-only content from one of three goal-only labellers, then error runs and off-by-one shifts).  Here the error
settings are fixed (none, weakest, central, strongest, as in ``no_order_null``) and the share of labels shifted one
step early runs over a grid; for each labeller and setting the mean rho_wp over replicates is reported, with the
share at which the range over labellers reaches a target value (linear interpolation on the grid).
"""
from __future__ import annotations

import argparse
import json
import pickle
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("results/reframe/paired_stats")
CONTEXT_NAME = {"haiku_A": "A, whole proof", "haiku_B": "B, goal and statement", "haiku_C": "C, goal only",
                "haiku_D": "D, goal and neighbouring goals", "haiku_E": "E, goal and cited lemma names"}
SHIFTS = (0.0, 0.02, 0.046, 0.075, 0.10, 0.15, 0.20)
ERROR_SETTINGS = ("none", "weakest", "central", "strongest")
TARGETS = (0.90, 0.897)


# --------------------------------------------------------------------------- generic paired contrasts


def ratio(A: np.ndarray, F: np.ndarray) -> float:
    return float(A.sum() / F.sum())


def boot(W: np.ndarray, A: np.ndarray, F: np.ndarray) -> np.ndarray:
    f = W @ F
    return (W @ A) / np.where(f > 0, f, np.nan)


def interval(x: np.ndarray) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [float("nan"), float("nan")]
    return [float(v) for v in np.quantile(x, [0.025, 0.975])]


def paired_contrast(W: np.ndarray, base: dict, other: dict) -> dict:
    """Contrasts of two contexts on one proof index.  ``base`` and ``other`` hold per-proof parts ``A``, ``F``
    (labels) and ``cA``, ``cF`` (goal-only classifier trained on the same labels); ``W`` holds proof resample
    counts (rows), the same for both sides."""
    r1, r0 = ratio(base["A"], base["F"]), ratio(other["A"], other["F"])
    b1, b0 = boot(W, base["A"], base["F"]), boot(W, other["A"], other["F"])
    out = {"rho_base": r1, "rho_other": r0, "ratio": r1 / r0, "ratio_ci": interval(b1 / b0),
           "difference": r1 - r0, "difference_ci": interval(b1 - b0)}
    if "cA" in base and "cA" in other:
        c1 = r1 / ratio(base["cA"], base["cF"])
        c0 = r0 / ratio(other["cA"], other["cF"])
        k1 = b1 / boot(W, base["cA"], base["cF"])
        k0 = b0 / boot(W, other["cA"], other["cF"])
        out.update({"cal_base": c1, "cal_other": c0, "cal_ratio": c1 / c0, "cal_ratio_ci": interval(k1 / k0),
                    "cal_difference": c1 - c0, "cal_difference_ci": interval(k1 - k0)})
    return out


def proof_weights(P: int, n_boot: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.multinomial(P, np.full(P, 1.0 / P), size=n_boot).astype(float)


# --------------------------------------------------------------------------- Part 1: tree-edge parts per context


def context_parts(labels: pd.DataFrame, seed: int = 0, log=print) -> dict:
    """Per-proof parts of the tree-edge ratio for one labelling (both judge names, as ``tree_edges_contexts``
    writes it), with the goal-only classifier cross-fitted on the same labels, as ``tree_edges.run`` does."""
    import tempfile

    from . import confound as cf
    from . import goal_tree as gt
    from . import tree_edges as te
    from .goal_focus import classifier_labels, load

    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "labels.parquet"
        labels.to_parquet(f)
        st = load(str(f), gt.DEFAULT_STEPS)
    T = gt.build_tree(st, lambda *_: None)
    cls = classifier_labels(st, seed, log)
    LT = gt.LabelledTree(T, st.consensus.to_numpy(object))
    depth, _ = te.depth_and_size(LT)
    i, j, d, sib, lag, tr = gt.union_pairs(LT)
    M = cf.build_matrices(st, lambda *_: None)
    content = gt.Content(M).fit(LT.rows[i[tr]], LT.rows[j[tr]])
    cell = content.cells(LT.rows[i], LT.rows[j], own_edges=False)
    proof = LT.pidx[i]
    m = te.pair_types(LT, i, j, d, sib, lag, tr, depth)
    ea, fa = np.flatnonzero(m["edge"]), np.flatnonzero(m["far"])
    P = LT.P
    mt = te.Matched(i[ea], j[ea], i[fa], j[fa], cell[ea], cell[fa], proof[ea], proof[fa], P)
    A, F = mt.parts(LT.y)
    cy = pd.factorize(np.asarray(cls, dtype=object)[LT.rows].astype(str))[0]
    cA, cF = mt.parts(cy)
    pids = np.asarray(st.proof_id.to_numpy())[LT.rows]
    proof_ids = pd.Series(pids).groupby(LT.pidx).first().reindex(range(P)).to_numpy().astype(str)
    key = pd.DataFrame({"p": pids[i[ea]], "s": st.step.to_numpy()[LT.rows][i[ea]],
                        "t": st.step.to_numpy()[LT.rows][j[ea]]})
    return {"proof_ids": proof_ids, "A": A, "F": F, "cA": cA, "cF": cF, "tree_edges": int(len(ea)),
            "reference_pairs": int(len(fa)), "matched_edges": mt.n_matched, "labelled_steps": int(len(LT.rows)),
            "edge_keys": key}


def align(parts: dict[str, dict]) -> tuple[list[str], dict[str, dict]]:
    """Put every context's per-proof parts on the proof ids common to all of them."""
    common = sorted(set.intersection(*(set(p["proof_ids"]) for p in parts.values())))
    out = {}
    for k, p in parts.items():
        pos = pd.Series(np.arange(len(p["proof_ids"])), index=p["proof_ids"]).reindex(common).to_numpy()
        out[k] = {f: np.asarray(p[f])[pos] for f in ("A", "F", "cA", "cF")}
    return common, out


def common_steps(labs: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Keep only the (proof, step) rows with a label in every context, so that all contexts share the same
    labelled steps, goal trees and pairs."""
    key = ["proof_id", "step"]
    keys = None
    for d in labs.values():
        k = d.loc[d["msc"].notna(), key].drop_duplicates()
        keys = k if keys is None else keys.merge(k, on=key)
    return {c: d.merge(keys, on=key).reset_index(drop=True) for c, d in labs.items()}


def tree_contrasts(set_name: str, n_boot: int, seed: int, log=print) -> tuple[pd.DataFrame, dict]:
    from . import tree_edges_contexts as tec

    if set_name == "de":
        x = pd.read_parquet(tec.CTX)
        proofs = set(x.loc[x["judge"] == f"{tec.HAIKU}#neighbours_bare", "proof_id"]) & set(
            x.loc[x["judge"] == f"{tec.HAIKU}#premises_bare", "proof_id"])
        contexts = list(tec.DE_CONTEXTS)
    else:
        proofs, contexts = None, list(tec.CONTEXTS)
    labs = {c: tec.labels_for(c, proofs=proofs) for c in contexts}
    labs = common_steps(labs)
    parts = {}
    for c in contexts:
        t = time.time()
        parts[c] = context_parts(labs[c], seed, log)
        log(f"  {set_name} {c}: {parts[c]['tree_edges']} tree edges, rho "
            f"{ratio(parts[c]['A'], parts[c]['F']):.4f} ({time.time() - t:.0f}s)")
    same = all(parts[c]["edge_keys"].equals(parts[contexts[0]]["edge_keys"]) for c in contexts)
    common, al = align(parts)
    W = proof_weights(len(common), n_boot, seed)
    rows = []
    for c in contexts:
        p = al[c]
        r = boot(W, p["A"], p["F"])
        k = r / boot(W, p["cA"], p["cF"])
        rows.append({"set": set_name, "contrast": "single", "context": c, "proofs": len(common),
                     "tree_edges": parts[c]["tree_edges"], "rho": ratio(p["A"], p["F"]), "rho_ci": interval(r),
                     "calibrated": ratio(p["A"], p["F"]) / ratio(p["cA"], p["cF"]), "calibrated_ci": interval(k)})
    for c in contexts[1:]:
        rows.append({"set": set_name, "contrast": f"haiku_A vs {c}", "context": c, "proofs": len(common),
                     **paired_contrast(W, al["haiku_A"], al[c])})
    meta = {"set": set_name, "proofs": len(common), "n_boot": n_boot, "seed": seed, "identical_edges": bool(same),
            "contexts": {c: {k: parts[c][k] for k in ("tree_edges", "reference_pairs", "matched_edges",
                                                      "labelled_steps")} for c in contexts}}
    return pd.DataFrame(rows), meta


# --------------------------------------------------------------------------- Part 2: shift sweep


def crossing(xs, ys, target: float) -> float | None:
    """Smallest x at which the piecewise-linear curve through (xs, ys) first falls to ``target`` or below;
    None if it never does on the grid."""
    xs, ys = np.asarray(xs, float), np.asarray(ys, float)
    if ys[0] <= target:
        return float(xs[0])
    for k in range(1, len(xs)):
        if ys[k] <= target:
            y0, y1 = ys[k - 1], ys[k]
            return float(xs[k - 1] + (y0 - target) / (y0 - y1) * (xs[k] - xs[k - 1]))
    return None


def sweep_setting(cal: dict, setting: str, shift: float) -> dict:
    """Error parameters of a setting with its early shift replaced by ``shift`` (no late shift)."""
    from . import no_order_null as non

    if setting == "none":
        par = {"eps": 0.0, "pi": 0.0, "early": 0.0, "late": 0.0}
    else:
        par = non.fixed_setting(cal, setting)
    return {**par, "early": float(shift), "late": 0.0}


_E, _CAL, _TABLE = None, None, None


def _shift_job(args):
    from . import no_order_null as non

    setting, shift, content, rep, seed = args
    sd = int(np.random.SeedSequence([seed, ERROR_SETTINGS.index(setting), int(round(shift * 1e4)),
                                     non.CONTENTS.index(content), rep]).generate_state(1)[0])
    par = sweep_setting(_CAL, setting, shift)
    s = non.interp_start(_TABLE, par["eps"], par["pi"]) if par["eps"] > 0 else 0.0
    r = non.replicate(_E, content, par, s, sd, None)
    return {"setting": setting, "shift": shift, "content": content, "rep": rep, **par, "rho": r["rho_all"],
            "far": r["far_all"]}


def shift_tasks(reps: int, seed: int, shifts=SHIFTS, settings=ERROR_SETTINGS) -> list[tuple]:
    from . import confound_sim as cs

    t = []
    for s in settings:
        for sh in shifts:
            for c in cs.CONTENTS:
                n = 1 if (s == "none" and sh == 0 and c in cs.DETERMINISTIC) else reps
                t += [(s, sh, c, r, seed) for r in range(n)]
    return t


def shift_sweep(cache: str, reps: int, jobs: int, seed: int, log=print) -> pd.DataFrame:
    from . import no_order_null as non

    global _E, _CAL, _TABLE
    S = json.loads(Path(non.DEFAULT_OUT, "summary.json").read_text())
    _CAL = non.calibration(S, json.loads(Path(non.DEFAULT_ALIGNMENT).read_text()),
                           pd.read_csv(non.DEFAULT_GOLD))["claude"]
    _E = pickle.loads(Path(cache).read_bytes())
    _TABLE = non.start_table(_E.pos)
    tasks = shift_tasks(reps, seed)
    log(f"{len(tasks)} replicates")
    rows, t0 = [], time.time()
    if jobs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(jobs) as pool:
            for k, r in enumerate(pool.imap_unordered(_shift_job, tasks, chunksize=8), 1):
                rows.append(r)
                if k % 500 == 0:
                    log(f"  {k}/{len(tasks)} ({time.time() - t0:.0f}s)")
    else:
        rows = [_shift_job(t) for t in tasks]
    return pd.DataFrame(rows).sort_values(["setting", "shift", "content", "rep"]).reset_index(drop=True)


def shift_cells(R: pd.DataFrame) -> pd.DataFrame:
    g = R.groupby(["setting", "shift", "content"], sort=False)
    C = g.agg(reps=("rho", "size"), rho_mean=("rho", "mean"), rho_sd=("rho", "std"),
              rho_q025=("rho", lambda v: float(np.quantile(v, 0.025))),
              rho_q975=("rho", lambda v: float(np.quantile(v, 0.975))), far=("far", "mean"),
              eps=("eps", "first"), pi=("pi", "first")).reset_index()
    C["rho_mcse"] = (C.rho_sd / np.sqrt(C.reps)).fillna(0.0)
    return C


def shift_ranges(C: pd.DataFrame, targets=TARGETS) -> tuple[pd.DataFrame, dict]:
    """Range over labellers of the mean rho_wp per setting and shift, and the shares at which it reaches each
    target: the low end (first labeller) and the high end (all three labellers)."""
    rows = []
    for (s, sh), d in C.groupby(["setting", "shift"], sort=False):
        row = {"setting": s, "shift": sh, "lo": float(d.rho_mean.min()), "hi": float(d.rho_mean.max()),
               **{f"mean_{c}": float(v) for c, v in zip(d.content, d.rho_mean)}}
        if "rho_q025" in d:
            row.update({"q025": float(d.rho_q025.min()), "q975": float(d.rho_q975.max()),
                        "mcse_max": float(d.rho_mcse.max())})
        rows.append(row)
    Rg = pd.DataFrame(rows)
    order = {s: k for k, s in enumerate(ERROR_SETTINGS)}
    Rg = Rg.sort_values(["setting", "shift"], key=lambda v: v.map(order) if v.name == "setting" else v)
    Rg = Rg.reset_index(drop=True)
    cross = {}
    for s, d in Rg.groupby("setting", sort=False):
        cross[s] = {}
        for t in targets:
            cross[s][f"{t:.3f}"] = {"low_end": crossing(d["shift"], d["lo"], t),
                                    "high_end": crossing(d["shift"], d["hi"], t),
                                    **{c: crossing(d["shift"], d[f"mean_{c}"], t)
                                       for c in ("sampled", "argmax", "target")}}
    return Rg, cross


# --------------------------------------------------------------------------- report


def _f(x, d=3):
    return "n/a" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d=3):
    return f"[{_f(v[0], d)}, {_f(v[1], d)}]"


def report(out: Path = OUT) -> dict:
    from . import error_persistence as ep

    S: dict = {}
    L = ["# Paired goal-tree contrasts and the no-order reference by shift share", "",
         "`PYTHONPATH=src python -m markov_lean.paired_stats tree|shift|report`. CPU only, existing data, no API "
         "call.", ""]
    tp = out / "tree_contrasts.csv"
    if tp.exists():
        T = pd.read_csv(tp, converters={k: json.loads for k in ("rho_ci", "calibrated_ci", "ratio_ci",
                                                                "difference_ci", "cal_ratio_ci",
                                                                "cal_difference_ci")})
        meta = json.loads((out / "tree_meta.json").read_text())
        S["tree"] = {"meta": meta, "rows": T.to_dict("records")}
        L += ["## Part 1: paired goal-tree contrasts between reading contexts", "",
              "Tree-edge ratio: within-proof matched ratio of area switches on goal-tree edges against pairs 3 to 10 "
              "tree edges apart (same proof and goal-similarity cell), as in `tree_edges`. Calibrated: that ratio "
              "over the same ratio of the goal-only classifier trained on the same context's labels. Contrasts use "
              "the proofs common to both contexts and one set of proof resamples for both sides (paired); 95% "
              "percentile intervals.", ""]
        for m in meta:
            L += [f"Set `{m['set']}`: {m['proofs']} proofs, {m['n_boot']} resamples, seed {m['seed']}; tree-edge "
                  f"pairs identical in every context: {m['identical_edges']}.", ""]
        L += ["| set | context | tree edges | ratio [95%] | calibrated [95%] |", "|---|---|---:|---|---|"]
        for r in T[T.contrast == "single"].itertuples():
            L.append(f"| {r.set} | {CONTEXT_NAME[r.context]} | {int(r.tree_edges):,} | {_f(r.rho)} {_ci(r.rho_ci)} | "
                     f"{_f(r.calibrated)} {_ci(r.calibrated_ci)} |")
        L += ["", "| set | whole over / minus | ratio: A / X | A - X | calibrated: A / X | A - X |",
              "|---|---|---|---|---|---|"]
        for r in T[T.contrast != "single"].itertuples():
            L.append(f"| {r.set} | {CONTEXT_NAME[r.context]} | {_f(r.ratio)} {_ci(r.ratio_ci)} | "
                     f"{_f(r.difference)} {_ci(r.difference_ci)} | {_f(r.cal_ratio)} {_ci(r.cal_ratio_ci)} | "
                     f"{_f(r.cal_difference)} {_ci(r.cal_difference_ci)} |")
        L.append("")
    sp = out / "shift_cells.csv"
    if sp.exists():
        C = pd.read_csv(sp)
        Rg, cross = shift_ranges(C)
        Rg.to_csv(out / "shift_ranges.csv", index=False)
        meta = json.loads((out / "shift_meta.json").read_text())
        S["shift"] = {"meta": meta, "ranges": Rg.to_dict("records"), "crossings": cross}
        L += ["## Part 2: the no-order reference by off-by-one shift share", "",
              f"`no_order_null`'s replicate with the error settings of its Part 3 and the share of labels shifted one "
              f"step early set to each value below (no late shift). {meta['reps']} replicates per labeller, setting "
              f"and share (one for a deterministic labeller with no errors and no shift), seed {meta['seed']}. "
              f"Cells: mean rho_wp (all three measures) over replicates; range = lowest to highest of the three "
              f"labellers' means. Error settings (eps, pi): "
              + "; ".join(f"{s} {meta['settings'][s]['eps']:.4f}, {meta['settings'][s]['pi']:.3f}"
                          for s in ERROR_SETTINGS) + ".", ""]
        head = ("| errors | shift | " + " | ".join(ep.NAME[c] for c in ("sampled", "argmax", "target"))
                + " | range of means | replicates, 2.5% to 97.5% |")
        L += [head, "|---|---|---|---|---|---|---|"]
        for r in Rg.itertuples():
            L.append(f"| {r.setting} | {r.shift:.3f} | {_f(r.mean_sampled)} | {_f(r.mean_argmax)} | "
                     f"{_f(r.mean_target)} | {_f(r.lo)} to {_f(r.hi)} | {_f(r.q025)} to {_f(r.q975)} |")
        L += ["", f"Largest Monte Carlo standard error of a mean: {Rg.mcse_max.max():.4f}. Observed consensus "
              f"rho_wp {meta['observed']:.3f} [{meta['observed_ci'][0]:.3f}, {meta['observed_ci'][1]:.3f}]."]
        L += ["", "Shift share at which the mean reaches each target (linear between grid points; n/a: not reached "
              "by 0.20):", "", "| errors | target | low end of range | high end (all three) | soft full-state | "
              "full-state | target only |", "|---|---|---|---|---|---|---|"]
        for s, d in cross.items():
            for t, v in d.items():
                L.append(f"| {s} | {t} | {_f(v['low_end'])} | {_f(v['high_end'])} | {_f(v['sampled'])} | "
                         f"{_f(v['argmax'])} | {_f(v['target'])} |")
        L.append("")
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text("\n".join(L))
    return S


def draw(S: dict, out: Path = OUT, figures: str | None = "paper/figures") -> None:
    """A: paired calibrated contrasts, whole proof over each other context (2,000-proof set). B: mean no-order
    rho_wp by off-by-one shift share at the central error setting, one line per goal-only labeller."""
    import matplotlib.pyplot as plt

    from . import error_persistence as ep
    from . import style

    T = pd.DataFrame(S["tree"]["rows"])
    T = T[(T.set == "de") & (T.contrast != "single")]
    Rg = pd.DataFrame(S["shift"]["ranges"])
    obs, obs_ci = S["shift"]["meta"]["observed"], S["shift"]["meta"]["observed_ci"]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.4), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.15]})
        ax = axes[0]
        for k, r in enumerate(T.itertuples()):
            key = r.context[-1]
            name, mk, color, filled = style.READING_CONTEXTS[key]
            y = len(T) - 1 - k
            for v, ci, dy, c, m, lab in ((r.cal_ratio, r.cal_ratio_ci, 0.13, style.COLORS["red"], "o", "calibrated"),
                                         (r.ratio, r.ratio_ci, -0.13, style.COLORS["blue"], "s", "raw")):
                ax.plot(ci, [y + dy, y + dy], color=c, lw=1.3)
                ax.plot(v, y + dy, marker=m, color=c, ms=4.5, ls="", label=lab if k == 0 else None)
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_yticks(range(len(T)), [f"over {style.context_name(c[-1])}" for c in T.context[::-1]])
        ax.set_xlabel("tree-edge ratio, whole proof\nover the other context")
        ax.set_ylim(-0.6, len(T) + 0.2)
        ax.legend(frameon=False, loc="upper center", ncol=2, handlelength=1.0, borderaxespad=0.0,
                  bbox_to_anchor=(0.5, 1.02), columnspacing=1.0)
        ax = axes[1]
        d = Rg[Rg.setting == "central"].sort_values("shift")
        sty = {"sampled": ("o", "-", style.COLORS["red"]), "argmax": ("s", "--", style.COLORS["blue"]),
               "target": ("^", ":", style.COLORS["gray_dark"])}
        ax.axhspan(obs_ci[0], obs_ci[1], color=style.COLORS["gray_bg"], zorder=0)
        ax.axhline(obs, color=style.COLORS["gray_dark"], lw=0.9, ls="--")
        for c, (m, ls, color) in sty.items():
            ax.plot(100 * d["shift"], d[f"mean_{c}"], marker=m, ls=ls, color=color, ms=4, lw=1.2, label=ep.NAME[c])
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xlabel("labels shifted one step early (%)")
        ax.set_ylabel(r"no-order $\rho_{\mathrm{wp}}$")
        ax.text(20.5, obs + 0.004, f"observed {obs:.3f}", ha="right", va="bottom", fontsize=style.TICK_PT,
                color=style.COLORS["gray_dark"])
        ax.legend(frameon=False, loc="upper right", handlelength=1.6, borderaxespad=0.1, bbox_to_anchor=(1.0, 0.97))
        style.panel_labels(axes, xs=[-0.55, -0.2])
    style.save(fig, out / "paired_stats")
    style.check(fig, out / "paired_stats")
    if figures:
        style.save(fig, Path(figures) / "fig_paired_stats", png=False)
    plt.close(fig)


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("part", choices=("tree", "shift", "report", "figure"))
    ap.add_argument("--out", type=Path, default=OUT)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--sets", default="de,abc")
    ap.add_argument("--cache", default=None, help="pickle of confound_sim.prepare's inputs")
    ap.add_argument("--reps", type=int, default=200)
    ap.add_argument("--jobs", type=int, default=1)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)

    def log(msg):
        print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)

    if a.part == "tree":
        frames, metas = [], []
        for s in a.sets.split(","):
            T, m = tree_contrasts(s, a.n_boot, a.seed, log)
            frames.append(T)
            metas.append(m)
        T = pd.concat(frames, ignore_index=True)
        for k in ("rho_ci", "calibrated_ci", "ratio_ci", "difference_ci", "cal_ratio_ci", "cal_difference_ci"):
            T[k] = T[k].map(lambda v: json.dumps(v) if isinstance(v, list) else "null")
        T.to_csv(a.out / "tree_contrasts.csv", index=False)
        (a.out / "tree_meta.json").write_text(json.dumps(metas, indent=1))
    elif a.part == "shift":
        from . import no_order_null as non

        R = shift_sweep(a.cache, a.reps, a.jobs, a.seed, log)
        R.to_csv(a.out / "shift_reps.csv.gz", index=False)
        shift_cells(R).to_csv(a.out / "shift_cells.csv", index=False)
        S = json.loads(Path(non.DEFAULT_OUT, "summary.json").read_text())
        cal = non.calibration(S, json.loads(Path(non.DEFAULT_ALIGNMENT).read_text()),
                              pd.read_csv(non.DEFAULT_GOLD))["claude"]
        (a.out / "shift_meta.json").write_text(json.dumps(
            {"reps": a.reps, "seed": a.seed, "shifts": list(SHIFTS), "observed": S["real_rho"],
             "observed_ci": S["real_rho_ci"],
             "settings": {s: sweep_setting(cal, s, 0.0) for s in ERROR_SETTINGS}}, indent=1))
    S = report(a.out)
    if a.part == "figure":
        draw(S, a.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
