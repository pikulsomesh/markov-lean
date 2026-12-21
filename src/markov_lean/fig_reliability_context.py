"""Main-text figure on how much the labels depend on the labeller and what it reads, and how one expert's labels
compare with the judges' (``paper/figures/fig_reliability_context.pdf``).

    PYTHONPATH=src python -m markov_lean.fig_reliability_context

One command: it draws the figure from committed results files, and first computes panel A's results file from the
saved labels in ``data/repro`` when that file is missing (or with ``--recompute``; about two minutes on a laptop,
no API call).  Every plotted number is read from a results file; none is typed here.

Panels:

A. Share of Mathlib proofs whose labels change area at least once (the *prevalence*) under four labelling rules, on
   one proof set: the 7,781 proofs of 8 or more tactics with two or more consensus-labelled steps (the main text's
   consensus population), so the four bars differ only by rule.  Rules: the consensus (the area both Claude judges
   give a step; steps they disagree on are dropped), the two-judge latent-class model (``two_judge``: both judges
   as noisy observers of one unobserved true area per step; each step takes its most probable area), Haiku alone and
   Sonnet alone.  Computed by ``compute_panel_a`` into ``results/rebuild/fig_reliability_context/panel_a.json``
   with the data, model, starts and bootstrap of ``two_judge.run`` (same seed, same resample weights), so the
   all-proofs values reproduce ``results/robustness/two_judge/summary.json``.  The latent-class row keeps two
   brackets: the 95% bootstrap interval with the fitted model held fixed, and the range over refits in each
   resample from the six best optima (the appendix's bracket, which it calls a range over fits, not a confidence
   interval).  The same file reconciles Haiku's 60.3% (8,423 proofs, every labelled step) with Figure 2B's 60.7%
   (8,191 proofs, nested tactic blocks counted once).  The annotation on the latent-class row, the share of its
   picks on disagreement steps that change when the three other-family judges are added as raters, is read from
   ``results/robustness/two_judge/summary.json`` (``model.ds3_same_pick_on_disagreements``).
B. Haiku's within-proof matched ratio rho_wp (adjacent switch rate over that of equally similar steps 3 to 10
   positions apart in the same proof; 1 is no order) in three reading contexts on 2,000 random proofs and on the
   1,826 stratified proofs labelled in full (``results/rebuild/gap_share_ci``), and, set apart because it is another
   quantity, the classifier-adjusted tree-edge ratio of Haiku's whole-proof labels on 2,000 of the stratified proofs
   (``results/reframe/tree_edges_contexts_de/summary.csv``).
C. One expert's labels against the judges': the corrected adjacent switch rate of the first pass (goal, tactic and
   statement shown; ``results/robustness/ppi_exact/summary.json``) and of the second, blind pass (goal alone;
   ``results/reframe/blind_check/summary.json``) with exact 95% intervals, against the judges' rate over all 83,269
   adjacent moves (a population count, no interval); and the blind pass's agreement with the consensus area on the
   same goals (Wilson 95% intervals), as in Section 4.

Writes the PDF at print size to ``paper/figures/fig_reliability_context.pdf`` and, under
``results/rebuild/fig_reliability_context/``, a PNG preview, grayscale and deuteranopia previews and
``fig_reliability_context.json`` with every plotted value, its interval, its n and the source file and field.
"""
from __future__ import annotations

import argparse
import csv
import json
import time
from pathlib import Path

import numpy as np

from . import style

OUT_PDF = Path("paper/figures/fig_reliability_context.pdf")
OUT_DIR = Path("results/rebuild/fig_reliability_context")
PANEL_A = OUT_DIR / "panel_a.json"
LABELS = Path("data/repro/pilot_judge_labels.parquet")
STEPS = Path("data/repro/pilot_steps.parquet")
TWO_JUDGE = Path("results/robustness/two_judge/summary.json")
MATHLIB_JUDGES = Path("results/reframe/annotation_matrix/mathlib_judges.csv")
PAIRS = Path("results/reframe/annotation_matrix/pairs.csv")
TREE_CTX = Path("results/reframe/tree_edges_contexts_de/summary.csv")
PPI = Path("results/robustness/ppi_exact/summary.json")
BLIND = Path("results/reframe/blind_check/summary.json")
GAP = Path("results/rebuild/gap_share_ci/gap_share.json")
# panel B top: the two reading contexts of the style module and the one-step-per-request run (hollow red circle)
READINGS = {"A": style.READING_CONTEXTS["A"], "C": style.READING_CONTEXTS["C"],
            "PV": ("one step per request", "o", style.COLORS["red"], False)}
RULES = [("consensus", "Consensus"), ("ds", "Latent-class\nmodel"),
         ("haiku", "Haiku alone"), ("sonnet", "Sonnet alone")]


def _ci(s: str) -> tuple[float, float]:
    a, b = s.strip("[]").split(",")
    return float(a), float(b)


def _rows(path: Path) -> list[dict]:
    with Path(path).open() as f:
        return list(csv.DictReader(f))


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    return o


# --------------------------------------------------------------------------- panel A: computed from saved labels


def prevalence_on(hs: np.ndarray, keep: np.ndarray, W: np.ndarray) -> dict:
    """Share of the proofs in ``keep`` with ``hs == 1``, and its percentile interval over the resample weights
    ``W`` (rows: resamples of all proofs; proofs outside ``keep`` get weight 0)."""
    from .two_judge import interval

    Wk = W * keep[None]
    return {"value": float(hs[keep].mean()), "n_proofs": int(keep.sum()),
            "ci": interval((Wk @ hs) / Wk.sum(1))}


def compute_panel_a(labels: Path = LABELS, steps: Path = STEPS, out: Path = PANEL_A, *, n_boot: int = 1000,
                    n_starts: int = 20, seed: int = 0, log=print) -> dict:
    """Panel A's prevalences on the common proof set, with the data, fit and bootstrap of ``two_judge.run``."""
    from . import two_judge as TJ

    t0 = time.time()
    st = TJ.load(str(labels), str(steps))
    codes = np.array(sorted(set(st.h.dropna()) | set(st.s.dropna())))
    cidx = {c: i for i, c in enumerate(codes)}
    h = st.h.map(cidx).fillna(-1).astype(np.int64).to_numpy()
    s = st.s.map(cidx).fillna(-1).astype(np.int64).to_numpy()
    ch, cs = st.ch.to_numpy(float), st.cs.to_numpy(float)
    proof_ids, pidx = np.unique(st.proof_id.to_numpy(), return_inverse=True)
    P = len(proof_ids)
    both = (h >= 0) & (s >= 0)
    fit = TJ.fit_variant("ds", h, s, ch, cs, pidx, K=len(codes), n_starts=n_starts)
    lab = {"consensus": np.where(both & (h == s), h, -1), "haiku": h, "sonnet": s, "ds": fit.step_map()}
    W = np.random.default_rng([seed, 1]).multinomial(P, np.full(P, 1.0 / P), size=n_boot).astype(float)
    per = {}
    for k, y in lab.items():
        m = y >= 0
        per[k] = (TJ.has_switch(y[m], pidx[m], P), np.bincount(pidx[m], minlength=P) >= 2)
    common = per["consensus"][1].copy()
    for k in per:
        common &= per[k][1]
    res: dict = {"command": "python -m markov_lean.fig_reliability_context --recompute",
                 "inputs": {"labels": str(labels), "steps": str(steps)}, "seed": seed, "n_boot": n_boot,
                 "n_starts": n_starts,
                 "proof_set": "Mathlib pilot proofs of 8 or more tactics with two or more consensus-labelled steps "
                              "(every step that at least one Claude judge labelled, nested tactic blocks kept)",
                 "data": {"steps": int(len(st)), "proofs_with_two_labelled_steps": int(P),
                          "common_proofs": int(common.sum())},
                 "common_set": {}, "all_proofs": {}}
    for k, _ in RULES:
        hs, ok = per[k]
        res["common_set"][k] = prevalence_on(hs, common, W)
        res["all_proofs"][k] = prevalence_on(hs, ok, W)
    # the latent-class model refitted in every resample, from the six best optima (as two_judge.run)
    bc, ba = np.empty(n_boot), np.empty(n_boot)
    for b in range(n_boot):
        mb = fit.refit(W[b][pidx], max_iter=300, n_modes=6)
        hs_b = TJ.has_switch(fit.step_map(mb), pidx, P)
        bc[b] = (W[b] * common) @ hs_b / (W[b] * common).sum()
        ba[b] = W[b] @ hs_b / W[b].sum()
    for key, arr in (("common_set", bc), ("all_proofs", ba)):
        res[key]["ds"]["ci_fixed_model"] = res[key]["ds"]["ci"]
        res[key]["ds"]["range_over_refits"] = TJ.interval(arr)
        res[key]["ds"]["ci_kind"] = ("ci_fixed_model: 95% percentile bootstrap over proofs, fitted model held fixed; "
                                     "range_over_refits: 2.5% to 97.5% over resamples refitted from the six best "
                                     "optima (two_judge's bracket, a range over fits)")
    log(f"panel A: {common.sum()} common proofs; "
        + ", ".join(f"{k} {res['common_set'][k]['value']:.4f}" for k, _ in RULES) + f" ({time.time() - t0:.0f}s)")
    res["reconciliation_haiku"] = reconcile_haiku(labels, steps, W_seed=seed, n_boot=n_boot)
    res["seconds"] = round(time.time() - t0, 1)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(_jsonable(res), indent=1))
    return res


def reconcile_haiku(labels: Path = LABELS, steps: Path = STEPS, *, W_seed: int = 0, n_boot: int = 1000) -> dict:
    """Haiku's prevalence on 8,423 proofs (every step, as pairs.csv and two_judge) against Figure 2B's on 8,191
    (``annotation_matrix.mathlib_judges``: nested tactic blocks counted once, proofs of 8 or more tactics after
    that), split into the change of proof set and the change of steps."""
    from . import projects_compare as PC

    d = PC.load_project("mathlib", Path("."), {"labels": str(labels), "steps": str(steps), "premises": None})
    out = {}
    stats = {}
    for name, denest in (("nested_kept", False), ("nested_counted_once", True)):
        st = PC.prepare(d["steps"], d["labels"], denest=denest)
        ps = PC.ProofStats(st, "haiku")
        ps = ps.subset(ps.n_tactics >= PC.MIN_TACTICS)
        stats[name] = dict(zip(ps.ids, ps.has))
    a, b = stats["nested_kept"], stats["nested_counted_once"]
    ids_b = sorted(b)
    out["haiku_every_step_all_proofs"] = {"proofs": len(a), "prevalence": float(np.mean(list(a.values())))}
    out["haiku_every_step_on_fig2b_proofs"] = {"proofs": len(ids_b),
                                                "prevalence": float(np.mean([a[i] for i in ids_b]))}
    out["haiku_nested_once_on_fig2b_proofs"] = {"proofs": len(ids_b), "prevalence": float(np.mean(list(b.values())))}
    dropped = [i for i in a if i not in b]
    out["proofs_dropped_by_counting_nested_once"] = {
        "proofs": len(dropped), "prevalence_every_step": float(np.mean([a[i] for i in dropped])) if dropped else None}
    out["fig2b_proofs_switch_status_changed"] = {
        "gain": int(sum(1 for i in ids_b if b[i] and not a[i])), "loss": int(sum(1 for i in ids_b if a[i] and not b[i]))}
    out["note"] = ("Both values are Haiku-alone prevalences of the same labels.  60.3% counts every labelled step of "
                   "the 8,423 pilot proofs of 8+ tactics.  Figure 2B (annotation_matrix.mathlib_judges) first drops "
                   "nested-parent steps (projects_compare.prepare(denest=True), the rule used for the research "
                   "repositories), then keeps proofs that still have 8+ tactics: 8,191 proofs.")
    return out


# --------------------------------------------------------------------------- readers (no number typed)


def panel_a(path: Path = PANEL_A, two_judge: Path = TWO_JUDGE) -> dict:
    S = json.loads(Path(path).read_text())
    T = json.loads(Path(two_judge).read_text())
    rows = []
    for k, label in RULES:
        r = S["common_set"][k]
        row = {"rule": k, "label": label, "value": r["value"], "ci": tuple(r["ci"]), "n": r["n_proofs"],
               "source": f"{path}: common_set.{k}.value/ci/n_proofs",
               "all_proofs": S["all_proofs"][k]}
        if k == "ds":
            row["range"] = tuple(r["range_over_refits"])
            row["source"] += "; common_set.ds.range_over_refits (ci is ci_fixed_model)"
        rows.append(row)
    moved = 1.0 - float(T["model"]["ds3_same_pick_on_disagreements"])
    return {"rows": rows, "proof_set": S["proof_set"], "n": S["data"]["common_proofs"],
            "other_family": {"share_of_picks_changed": moved, "disagreement_steps": T["data"]["disagree"],
                             "proofs": T["data"]["proofs"],
                             "source": f"{two_judge}: 1 - model.ds3_same_pick_on_disagreements"},
            "reconciliation": S["reconciliation_haiku"]}


def panel_b(pairs: Path = PAIRS, tree: Path = TREE_CTX, gap: Path = GAP) -> list[dict]:
    """Top: Haiku's rho_wp under three readings on two samples (one bootstrap over proofs for all three readings,
    steps all three label; ``gap_share_ci``). Bottom: the classifier-adjusted tree-edge ratio of its whole-proof
    labels."""
    P = {(r["a"], r["b"]): r for r in _rows(pairs)}
    G = json.loads(Path(gap).read_text())
    keys = {"random_2000": ("haiku/A", "haiku/PV-wide", "haiku/C-all"),
            "stratified_1826": ("whole", "proof_view", "goal")}
    titles = {"random_2000": "random sample", "stratified_1826": "stratified sample"}
    rows = []
    for s, (w, pv, g) in keys.items():
        r = G[s]
        for k, ctx in ((w, "A"), (pv, "PV"), (g, "C")):
            rows.append({"key": ctx, "sample": s, "sample_title": titles[s], "label": READINGS[ctx][0],
                         "value": float(r["rho"][k]["ratio"]), "ci": tuple(r["rho"][k]["ci"]), "n": int(r["proofs"]),
                         "share": float(r["share"]), "share_ci": tuple(r["share_ci"]), "quantity": "rho_wp",
                         "source": f"{gap}: {s} rho[{k}]"})
    T = {r["context"]: r for r in _rows(tree)}["haiku_A"]
    rows.append({"key": "tree", "label": "tree edges, whole proof", "value": float(T["calibrated"]),
                 "ci": _ci(T["calibrated_ci"]), "n": int(float(P[("haiku/A", "haiku/D")]["rho_proofs"])),
                 "edges": int(T["tree_edge_pairs"]), "quantity": "classifier-adjusted tree-edge ratio",
                 "source": f"{tree}: context=haiku_A calibrated, calibrated_ci, tree_edge_pairs; proofs from {pairs}: "
                           "a=haiku/A,b=haiku/D rho_proofs (the run uses the goal + neighbours proofs)"})
    return rows


def panel_c(ppi: Path = PPI, blind: Path = BLIND) -> dict:
    E = json.loads(Path(ppi).read_text())
    B = json.loads(Path(blind).read_text())
    main = E["main"]
    cor = B["corrected"]
    ag = B["agreement"]
    rates = [
        {"key": "judges", "label": "Judges (consensus)", "value": float(B["judge_switch_rate"]), "ci": None,
         "n": int(E["n_moves"]), "n_unit": "adjacent moves",
         "source": f"{blind}: judge_switch_rate; n from {ppi}: n_moves"},
        {"key": "expert_first", "label": "Expert, first pass", "short": "Expert,\nfirst pass", "value": float(main["estimate"]),
         "ci": tuple(main["exact"]), "n": int(sum(main["n"])), "n_unit": "pairs",
         "alt_ci": {"stratified_bootstrap": main["stratified_bootstrap"], "jeffreys": main["jeffreys"]},
         "source": f"{ppi}: main.estimate, main.exact, sum(main.n)"},
        {"key": "expert_blind", "label": "Expert, blind (goal only)", "short": "Expert,\nblind", "value": float(cor["rate"]),
         "ci": tuple(cor["exact_ci"]), "n": int(sum(cor["n"].values())), "n_unit": "pairs",
         "alt_ci": {"bootstrap": cor["ci"], "jeffreys": cor["jeffreys_ci"]},
         "source": f"{blind}: corrected.rate, corrected.exact_ci, sum(corrected.n)"},
    ]
    agree = [
        {"key": "stays", "label": "Steps where judges stay", "short": "Judges\nstay", "value": float(ag["stays"]["consensus"][0]),
         "ci": tuple(ag["stays"]["consensus"][1]), "n": int(ag["stays"]["n"]), "n_unit": "steps",
         "source": f"{blind}: agreement.stays.consensus, agreement.stays.n (Wilson interval)"},
        {"key": "switch_ends", "label": "Steps at a judge switch", "short": "Judge\nswitch", "value": float(ag["switch_ends"]["consensus"][0]),
         "ci": tuple(ag["switch_ends"]["consensus"][1]), "n": int(ag["switch_ends"]["n"]), "n_unit": "steps",
         "source": f"{blind}: agreement.switch_ends.consensus, agreement.switch_ends.n (Wilson interval)"},
        {"key": "confirm", "label": "Judge switches the expert also switches", "short": "", "value": float(cor["confirm_A1"][0]),
         "ci": tuple(cor["confirm_A1"][1]), "n": int(cor["n"]["A1"]), "n_unit": "switches",
         "source": f"{blind}: corrected.confirm_A1, corrected.n.A1 (Wilson interval)"},
    ]
    return {"rates": rates, "agreement": agree}


# --------------------------------------------------------------------------- drawing


def _point(ax, x, y, ci, color, marker="o", mfc=None, ms=4.5, lw=1.2, cap=2.2):
    """A point with its interval drawn as a line with end caps, so the interval shows even where the marker is wider
    than it."""
    if ci is not None:
        ax.plot(ci, [y, y], color=color, lw=lw, solid_capstyle="butt", zorder=2)
        ax.plot(ci, [y, y], ls="", marker="|", color=color, ms=2 * cap + 1, mew=lw, zorder=2)
    ax.plot([x], [y], marker, color=color, mfc=mfc or color, ms=ms, zorder=3, ls="")


def draw(A: dict, B: list[dict], C: dict):
    import matplotlib.pyplot as plt

    red, blue, dark = style.COLORS["red"], style.COLORS["blue"], style.COLORS["gray_dark"]
    small = 6.5
    with style.context():
        fig = plt.figure(figsize=(style.TEXT_WIDTH, 2.25), layout="constrained")
        gs = fig.add_gridspec(1, 3, width_ratios=[0.72, 1.1, 1.0])
        axA = fig.add_subplot(gs[0])
        gb = gs[1].subgridspec(2, 1, height_ratios=[3.4, 1.0])
        axB1 = fig.add_subplot(gb[0])
        axB2 = fig.add_subplot(gb[1])
        gc = gs[2].subgridspec(2, 1, height_ratios=[1.0, 1.0])
        axC1 = fig.add_subplot(gc[0])
        axC2 = fig.add_subplot(gc[1])

        # A: prevalence by labelling rule on one proof set (the other-family note is in the caption, not the panel)
        ax = axA
        rows = A["rows"]
        gap: dict = {}
        ys, yv = [], 0.0
        for r in rows[::-1]:
            ys.append(yv)
            yv += 1.0 + gap.get(r["rule"], 0.0)
        ys = ys[::-1]
        col = {"consensus": red, "ds": blue, "haiku": dark, "sonnet": dark}
        mk = {"consensus": "o", "ds": "s", "haiku": "^", "sonnet": "v"}
        for y, r in zip(ys, rows):
            v = 100 * r["value"]
            if "range" in r:
                ax.plot([100 * x for x in r["range"]], [y, y], color=style.COLORS["blue_light"], lw=4.0,
                        solid_capstyle="butt", zorder=1)
            _point(ax, v, y, [100 * x for x in r["ci"]], col[r["rule"]], mk[r["rule"]])
            hi = 100 * max(r["ci"][1], r.get("range", r["ci"])[1])
            ax.text(hi + 1.0, y, f"{v:.1f}", ha="left", va="center", fontsize=7.5, color=col[r["rule"]])
        ax.set_yticks(ys, [r["label"] for r in rows])
        ax.set_ylim(-0.6, ys[0] + 0.6)
        ax.set_xlim(30, 70)
        ax.set_xticks([30, 40, 50, 60, 70])
        ax.set_xlabel("Proofs that change area (%)")
        ax.set_title(f"{A['n']:,} Mathlib proofs", fontsize=8, loc="left")
        ax.tick_params(axis="y", length=0, labelsize=7.5)

        # B top: Haiku's rho_wp by reading context; B bottom, its own axis: the tree-edge ratio, another quantity
        rho = [r for r in B if r["quantity"] == "rho_wp"]
        tree = [r for r in B if r["quantity"] != "rho_wp"]
        ax = axB1
        samples = list(dict.fromkeys(r["sample"] for r in rho))
        ys_r, y, heads = [], 0.0, []
        for s in samples[::-1]:
            grp = [r for r in rho if r["sample"] == s]
            for r in grp[::-1]:
                ys_r.append((r, y))
                y += 1.0
            heads.append((grp[0], y - 0.35))
            y += 0.9
        for r, yy in ys_r:
            _, m, c, filled = READINGS[r["key"]]
            _point(ax, r["value"], yy, r["ci"], c, m, mfc=c if filled else "white")
            ax.text(r["ci"][1] + 0.008, yy, f"{r['value']:.3f}", ha="left", va="center", fontsize=6.5, color=c,
                    bbox={"fc": "white", "ec": "none", "pad": 0.3})
        for r, yy in heads:
            ax.text(0.605, yy, f"{r['sample_title']}, {r['n']:,} proofs", ha="left", va="bottom", fontsize=small,
                    color=dark, bbox={"fc": "white", "ec": "none", "pad": 0.3}, zorder=5)
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_yticks([yy for _, yy in ys_r], [r["label"] for r, _ in ys_r])
        ax.set_ylim(-0.6, y - 0.35)
        ax.set_xlim(0.6, 1.15)
        ax.set_xticks([0.6, 0.7, 0.8, 0.9, 1.0, 1.1])
        ax.set_xlabel(r"Haiku's $\rho_{\mathrm{wp}}$ (1 = no order)", fontsize=8, labelpad=1)
        ax.tick_params(axis="y", length=0, labelsize=7)
        ax.tick_params(axis="x", labelsize=7)
        ax = axB2
        for r in tree:
            _, m, c, filled = style.READING_CONTEXTS["A"]
            _point(ax, r["value"], 0, r["ci"], c, "D", mfc="white")
            ax.text(r["ci"][1] + 0.01, 0, f"{r['value']:.3f}", ha="left", va="center", fontsize=7, color=c)
        ax.axvline(1, **style.REFERENCE_LINE)
        # v26 (Dec 20): the tree-edge proofs are 2,000 of the stratified sample, not the random 2,000 above
        ax.set_yticks([0], [f"whole proof,\n{tree[0]['n']:,} stratified proofs"])
        ax.set_ylim(-0.6, 0.6)
        ax.set_xlim(0.6, 1.15)
        ax.set_xticks([0.6, 0.7, 0.8, 0.9, 1.0, 1.1])
        ax.set_xlabel("Classifier-adjusted tree-edge ratio", fontsize=8, labelpad=1)
        ax.tick_params(axis="y", length=0, labelsize=7)
        ax.tick_params(axis="x", labelsize=7)

        # C: expert against judges; top: adjacent switch rate, bottom: agreement with the consensus area
        ax = axC1
        rates = C["rates"]
        judge = [r for r in rates if r["ci"] is None][0]
        exp = [r for r in rates if r["ci"] is not None]
        ys = list(range(len(exp)))[::-1]
        ax.axvline(judge["value"], color=red, lw=0.9, ls=":", zorder=0)
        ax.text(judge["value"] + 0.003, len(exp) - 0.45, f"judges {judge['value']:.3f}", fontsize=small, color=red,
                va="center", ha="left")
        for y, r in zip(ys, exp):
            _point(ax, r["value"], y, r["ci"], blue, "s", mfc=blue if r["key"] == "expert_blind" else "white", ms=4)
            ax.text(r["ci"][1] + 0.006, y, f"{r['value']:.3f} (n={r['n']})", fontsize=small, color=blue,
                    va="center", ha="left")
        ax.set_yticks(ys, [r["short"] for r in exp])
        ax.set_ylim(-0.6, len(exp) - 0.1)
        ax.set_xlim(0, 0.22)
        ax.set_xticks([0, 0.05, 0.10, 0.15, 0.20], ["0", "", "0.1", "", "0.2"])
        ax.set_xlabel("Adjacent switch rate", fontsize=8, labelpad=1)
        ax.tick_params(axis="both", labelsize=7)
        ax.tick_params(axis="y", length=0)

        ax = axC2
        ag = [r for r in C["agreement"] if r["key"] != "confirm"]
        ys = list(range(len(ag)))[::-1]
        for y, r in zip(ys, ag):
            _point(ax, r["value"], y, r["ci"], blue, "s", ms=3.5)
            ax.text(r["ci"][1] + 0.03, y, f"{100 * r['value']:.0f}% (n={r['n']})", fontsize=small, color=blue,
                    va="center", ha="left")
        ax.set_yticks(ys, [r["short"] for r in ag])
        ax.set_ylim(-0.6, len(ag) - 0.4)
        ax.set_xlim(0, 1.45)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", "", "0.5", "", "1"])
        ax.set_xlabel("Share with consensus area", fontsize=8, labelpad=1)
        ax.tick_params(axis="both", labelsize=7)
        ax.tick_params(axis="y", length=0)
        ax.spines["right"].set_visible(False)

        style.panel_labels([axA, axB1, axC1], xs=[-0.36, -0.62, -0.34], y=1.03)
    return fig


def build(out_pdf: Path = OUT_PDF, out_dir: Path = OUT_DIR, panel_a_path: Path = PANEL_A) -> dict:
    import matplotlib
    import matplotlib.pyplot as plt

    A, B, C = panel_a(panel_a_path), panel_b(), panel_c()
    fig = draw(A, B, C)
    style.save(fig, Path(out_pdf).with_suffix(""), png=False)
    out_dir.mkdir(parents=True, exist_ok=True)
    png = out_dir / "fig_reliability_context.png"
    with matplotlib.rc_context(style.rc()):
        fig.savefig(png, dpi=300, bbox_inches="tight", pad_inches=0.02)
    style.check(fig, out_dir / "preview" / "fig_reliability_context")
    plt.close(fig)
    vals = {"pdf": str(out_pdf), "png": str(png), "font": style.font_in_use(),
            "A": A, "B": B, "C": C,
            "interval_notes": {
                "A": "95% percentile bootstrap over proofs (1,000 resamples, seed 0, two_judge's weights); latent-class "
                     "row: line with the fitted model held fixed, light bar the range over refits from the six best "
                     "optima (two_judge's bracket, a range over fits, not a confidence interval)",
                "B": "95% percentile bootstrap over proofs (pairs.csv; tree_edges_contexts, 500 resamples)",
                "C": "rates: exact 95% intervals (ppi_exact inversion); the appendix's bootstrap alternative is under "
                     "alt_ci of each rate (the first pass's stratified bootstrap is the one numbers/expert.tex and "
                     "appendix I use); agreement: Wilson 95%"}}
    (out_dir / "fig_reliability_context.json").write_text(json.dumps(_jsonable(vals), indent=1))
    return vals


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=OUT_PDF)
    ap.add_argument("--out-dir", type=Path, default=OUT_DIR)
    ap.add_argument("--recompute", action="store_true", help="recompute panel A's results file from data/repro")
    ap.add_argument("--n-boot", type=int, default=1000)
    a = ap.parse_args(argv)
    pa = a.out_dir / "panel_a.json"
    if a.recompute or not pa.exists():
        compute_panel_a(out=pa, n_boot=a.n_boot)
    v = build(a.out, a.out_dir, pa)
    print(json.dumps({"A": [(r["rule"], round(r["value"], 4), r["ci"]) for r in v["A"]["rows"]],
                      "B": [(r["key"], round(r["value"], 4), r["ci"]) for r in v["B"]],
                      "C": [(r["key"], round(r["value"], 4), r["ci"]) for r in v["C"]["rates"] + v["C"]["agreement"]]},
                     default=list))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
