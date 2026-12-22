"""Figure 2 of the paper: one research proof as a goal tree, and how many proofs change area by project and by
what the labeller reads.

    PYTHONPATH=src python -m markov_lean.tree_view_figure [--out paper/figures/fig_tree_view]

Panels:

A. One proof from the sphere-packing project drawn as its goal tree (``goal_tree.link_proof`` on the traced
   states), each goal coloured by its consensus area (the area both Claude judges give) with the MSC code written
   in the node, so colour is never the only cue.  The proof is picked by a fixed rule (``pick_proof``), never by
   hand: among the project's proofs of 8 to 14 tactics (nested blocks counted once, as in ``projects_compare``)
   whose every step has a consensus label and a goal-tree parent, the one with the most area switches on edges
   out of a step that created several goals, then the fewest steps, then the first by name.  The step and label
   tables come from ``data/repro/case_labels`` (copied from the case-labels branch), else from the
   ``archive/mac-results`` tag through ``annotation_matrix.extract_cases`` (read-only).
B. Share of proofs (8 or more tactics) that change area at least once, for Mathlib and each research project,
   under the consensus and each Claude judge alone: ``results/reframe/annotation_matrix/projects.csv``, and for
   Mathlib's two judges alone ``mathlib_judges.csv`` (``annotation_matrix --mathlib-judges``).  Judges are told
   apart by marker shapes that no reading context uses (consensus: circle, as whole-proof labels).
C. Change in that share on the same Mathlib proofs when a judge reads goal + statement, goal only, goal +
   neighbours or goal + lemmas instead of the whole proof, with the paired 95% bootstrap interval:
   ``results/reframe/annotation_matrix/pairs.csv``.  Rows and markers name the reading context as
   ``style.READING_CONTEXTS`` does, so Figures 1 to 3 print the same names with the same markers.

Writes ``<out>.pdf``, ``.png`` and ``<out>.json`` with every drawn value, the chosen proof and its tactics.
No number is typed here.
"""
from __future__ import annotations

import argparse
import csv
import json
import tempfile
from pathlib import Path

import numpy as np

from . import style

AM = Path("results/reframe/annotation_matrix")
CASES_REF = "archive/mac-results"
TREE_PROJECT = "sphere_packing"
MIN_TAC, MAX_TAC = 8, 14
LEAF_GAP = 5.4           # horizontal space between leaves of the drawn tree (room for the tactic names)
AREA_NAMES = {"03": "logic", "05": "combinatorics", "11": "number theory", "15": "linear algebra",
              "20": "group theory", "26": "real functions", "28": "measure, integration",
              "30": "complex functions", "35": "PDEs", "42": "harmonic analysis", "54": "general topology",
              "60": "probability"}
PROJECT_ORDER = [("mathlib", "Mathlib"), ("pnt", "PNT+"), ("carleson", "Carleson"),
                 ("sphere_packing", "Sphere packing"), ("pfr", "PFR"), ("navier_stokes", "Navier-Stokes"),
                 ("euler", "Euler")]
GROUP = {"mathlib": "Library", "pnt": "Human-written", "carleson": "Human-written",
         "sphere_packing": "Human-written", "pfr": "Human-written", "navier_stokes": "AI-written, one repository",
         "euler": "AI-written, one repository"}
# (row label, whole-proof key, other key, context of the other key)
CONTEXT_ROWS = [("Haiku", "haiku/A", "haiku/B", "B"), ("Haiku", "haiku/A", "haiku/C", "C"),
                ("Haiku", "haiku/A", "haiku/D", "D"), ("Haiku", "haiku/A", "haiku/E", "E"),
                ("Sonnet", "sonnet/A", "sonnet/B", "B"), ("Sonnet", "sonnet/A", "sonnet/C", "C"),
                ("StepFun", "step/A-nh", "step/C", "C"), ("StepFun", "step/A-og", "step/B", "B")]


def _ci(s: str) -> tuple[float, float]:
    a, b = s.strip("[]").split(",")
    return float(a), float(b)


def _rows(path: Path) -> list[dict]:
    with path.open() as f:
        return list(csv.DictReader(f))


# --------------------------------------------------------------------------- data


def case_steps(project: str = TREE_PROJECT, dest: Path | None = None):
    """The project's kept steps with consensus labels (``projects_compare.prepare``), or None if the ref is
    missing."""
    import pandas as pd

    from . import annotation_matrix as am
    from . import projects_compare as PC

    lab, stp = am.CASE_FILES[project]
    repro = am.CASE_LABELS
    if not dest and (repro / lab).exists() and (repro / stp).exists():  # the committed copy on main
        return PC.prepare(pd.read_parquet(repro / stp), pd.read_parquet(repro / lab))
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(dest) if dest else Path(tmp)
        missing = am.extract_cases(".", CASES_REF, root, log=lambda *_: None)
        if project in missing:
            return None
        return PC.prepare(pd.read_parquet(root / stp), pd.read_parquet(root / lab))


def pick_proof(st) -> dict | None:
    """The fixed rule of the module docstring; returns the proof's steps, parents and labels."""
    from . import goal_tree as gt

    best = None
    for pid, g in st.groupby("proof_id", sort=True):
        n = len(g)
        if not (MIN_TAC <= n <= MAX_TAC) or (g.consensus == "").any():
            continue
        par, _, _, ncr = gt.link_proof(list(g.state_before), list(g.state_after))
        if (par[1:] < 0).any():
            continue
        lab = g.consensus.to_numpy()
        split_sw = sum(lab[t] != lab[par[t]] and ncr[par[t]] >= 2 for t in range(1, n))
        if split_sw == 0:
            continue
        key = (-split_sw, n, pid)
        if best is None or key < best[0]:
            best = (key, {"proof_id": pid, "parent": [int(x) for x in par], "created": [int(x) for x in ncr],
                          "area": [str(x) for x in lab], "tactic": [str(x) for x in g.tactic],
                          "theorem": str(g.theorem.iloc[0]) if "theorem" in g else pid})
    return None if best is None else best[1]


def project_shares(am: Path = AM) -> list[dict]:
    rows = _rows(am / "projects.csv")
    # Mathlib's per-judge rows (projects.csv keeps Mathlib's consensus row only)
    if (am / "mathlib_judges.csv").exists():
        rows += [r for r in _rows(am / "mathlib_judges.csv") if r["labels"] != "consensus"]
    out = []
    for key, name in PROJECT_ORDER:
        for r in rows:
            if r["project"] != key:
                continue
            out.append({"project": key, "name": name, "group": GROUP[key], "labels": r["labels"],
                        "proofs": int(r["proofs"]), "value": float(r["prevalence"]),
                        "ci": _ci(r["prevalence_ci"])})
    return out


def context_shifts(am: Path = AM) -> list[dict]:
    pairs = {(r["a"], r["b"]): r for r in _rows(am / "pairs.csv")}
    out = []
    for judge, a, b, ctx in CONTEXT_ROWS:
        r = pairs.get((a, b))
        if r is None:
            continue
        lo, hi = _ci(r["prevalence_diff_ci"])   # a minus b
        out.append({"judge": judge, "context": ctx, "proofs": int(float(r["proofs"])),
                    "whole": float(r["prevalence_a"]), "other": float(r["prevalence_b"]),
                    "value": -float(r["prevalence_diff"]), "ci": (-hi, -lo)})
    return out


# --------------------------------------------------------------------------- drawing


def _tree_layout(parent: list[int]) -> tuple[np.ndarray, np.ndarray]:
    """x by leaf order (children in trace order), a step above its first child; y by depth."""
    n = len(parent)
    kids: dict[int, list[int]] = {i: [] for i in range(n)}
    for t in range(1, n):
        kids[parent[t]].append(t)
    x, y = np.zeros(n), np.zeros(n)
    nxt = [0.0]

    def walk(u, d):
        y[u] = d
        if not kids[u]:
            x[u] = nxt[0]
            nxt[0] += LEAF_GAP
            return
        for v in kids[u]:
            walk(v, d + 1)
        x[u] = x[kids[u][0]]

    walk(0, 0)
    return x, y


def _text_color(hex_color: str) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return "white" if 0.2126 * r + 0.7152 * g + 0.0722 * b < 0.5 else "black"


def draw(T: dict | None, P: list[dict], C: list[dict]):
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    red, blue, dark = style.COLORS["red"], style.COLORS["blue"], style.COLORS["gray_dark"]
    with style.context():
        # the tree takes the left column at full height, so every tactic name has room beside its node; the two
        # dot plots share the right column and keep their long row labels
        fig, ax_d = plt.subplot_mosaic([["A", "B"], ["A", "C"]], figsize=(style.TEXT_WIDTH, 4.0),
                                       layout="constrained", width_ratios=[1.0, 1.05],
                                       height_ratios=[1.0, 1.05])
        axes = [ax_d["A"], ax_d["B"], ax_d["C"]]

        # ------------------------------------------------------------ A: one proof as a goal tree
        ax = axes[0]
        ax.set_axis_off()
        if T is not None:
            x, y = _tree_layout(T["parent"])
            codes = sorted(set(T["area"]), key=T["area"].index)
            fill = {c: [red, blue, style.COLORS["gray_light"], style.COLORS["red_light"]][k % 4]
                    for k, c in enumerate(codes)}
            for t in range(1, len(x)):
                p = T["parent"][t]
                sw = T["area"][t] != T["area"][p]
                ax.plot([x[p], x[t]], [-y[p], -y[t]], color=dark if sw else style.COLORS["gray_light"],
                        lw=2.2 if sw else 0.9, ls="-", zorder=1, solid_capstyle="round")
            for t in range(len(x)):
                c = T["area"][t]
                ax.scatter(x[t], -y[t], s=150, color=fill[c], edgecolor="white", lw=0.8, zorder=3)
                ax.text(x[t], -y[t], c, ha="center", va="center", fontsize=6.5, fontweight="bold",
                        color=_text_color(fill[c]), zorder=4)
                tac = T["tactic"][t].split()[0] if T["tactic"][t].split() else ""
                # every tactic name to the right of its node, clear of the node and of the next leaf
                ax.text(x[t] + 0.8, -y[t], tac, ha="left", va="center", fontsize=6, color=dark,
                        family="monospace", zorder=4)
            ax.set_xlim(x.min() - 0.9, x.max() + 3.6)
            ax.set_ylim(-y.max() - 0.75, 0.5)
            handles = [Line2D([], [], marker="o", ls="", color=fill[c], ms=7) for c in codes]
            handles.append(Line2D([], [], color=dark, lw=2.2))
            ax.legend(handles, [f"{c} {AREA_NAMES.get(c, '')}" for c in codes] + ["area changes"],
                      loc="upper right", bbox_to_anchor=(1.1, 1.06), frameon=False, fontsize=6.5,
                      handletextpad=0.3, labelspacing=0.3)
        else:
            ax.text(0.5, 0.5, "case data not available", ha="center", va="center", transform=ax.transAxes)

        # ------------------------------------------------------------ B: share of proofs that change area
        ax = axes[1]
        # judges by shapes no reading context uses; the consensus keeps the whole-proof circle
        mk = {"consensus": ("o", red, True), "haiku": ("X", dark, True), "sonnet": ("P", style.COLORS["gray"], True)}
        names = [n for _, n in PROJECT_ORDER if any(r["name"] == n for r in P)]
        ys = {n: len(names) - 1 - k for k, n in enumerate(names)}
        off = {"consensus": 0.0, "haiku": 0.22, "sonnet": -0.22}
        for r in P:
            m, col, filled = mk[r["labels"]]
            yy = ys[r["name"]] + off[r["labels"]]
            err = [[100 * (r["value"] - r["ci"][0])], [100 * (r["ci"][1] - r["value"])]]
            ax.errorbar(100 * r["value"], yy, xerr=err,
                        fmt=m, color=col, mfc=col if filled else "white", ms=4.5 if r["labels"] == "consensus" else 4,
                        capsize=0, lw=1.0)
        prev = None
        for n in names:
            g = next(r["group"] for r in P if r["name"] == n)
            if prev is not None and g != prev:
                ax.axhline(ys[n] + 0.5, color=style.COLORS["gray_light"], lw=0.6)
            prev = g
        ax.set_yticks([ys[n] for n in names], names)
        ax.set_ylim(-0.6, len(names) - 0.4)
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 25, 50, 75, 100])
        ax.set_xlabel("Proofs that change area (%)")
        ax.tick_params(axis="y", length=0, labelsize=8)
        ax.legend([Line2D([], [], marker=mk[k][0], color=mk[k][1], mfc=mk[k][1] if mk[k][2] else "white", ls="")
                   for k in ("consensus", "haiku", "sonnet")], ["Consensus", "Haiku", "Sonnet"],
                  loc="lower left", bbox_to_anchor=(-0.02, 1.0), ncol=3, frameon=False, fontsize=7,
                  handletextpad=0.05, columnspacing=0.6, borderaxespad=0.1)

        # ------------------------------------------------------------ C: what the labeller reads
        ax = axes[2]
        cm = {k: v[1:] for k, v in style.READING_CONTEXTS.items()}
        ys = list(range(len(C)))[::-1]
        ax.axvline(0, **style.REFERENCE_LINE)
        for y, r in zip(ys, C):
            m, col, filled = cm[r["context"]]
            err = [[100 * (r["value"] - r["ci"][0])], [100 * (r["ci"][1] - r["value"])]]
            # caps keep a short interval visible behind its marker
            ax.errorbar(100 * r["value"], y, xerr=err, fmt=m, color=col, mfc=col if filled else "white",
                        ms=4 if m != "D" else 3.6, capsize=2, capthick=1.0, lw=1.0)
        # proof counts are in the caption, so the row labels stay short enough for panel A
        ax.set_yticks(ys, [f"{r['judge']}, {style.context_name(r['context'])}" for r in C])
        ax.set_ylim(-0.6, len(C) - 0.4)
        ax.set_xlim(-30, 30)
        ax.set_xticks([-20, 0, 20])
        ax.set_xlabel("Change from whole proof (points)")
        ax.tick_params(axis="y", length=0, labelsize=8)

        style.panel_labels(axes, xs=[0.0, -0.42, -0.62], y=1.02)
    return fig


def build(out: Path, cases_dest: Path | None = None) -> dict:
    st = case_steps(TREE_PROJECT, cases_dest)
    T = pick_proof(st) if st is not None else None
    P, C = project_shares(), context_shifts()
    fig = draw(T, P, C)
    style.save(fig, out)
    style.check(fig, out.parent / "preview" / out.name)
    vals = {"tree_project": TREE_PROJECT, "tree": T, "projects": P, "contexts": C, "font": style.font_in_use()}
    out.with_suffix(".json").write_text(json.dumps(vals, indent=1, default=list, ensure_ascii=False))
    return vals


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, default=Path("paper/figures/fig_tree_view"))
    ap.add_argument("--cases", type=Path, default=None, help="folder with the extracted case tables (else a temp dir)")
    a = ap.parse_args(argv)
    v = build(a.out, a.cases)
    print(json.dumps({"proof": (v["tree"] or {}).get("proof_id"), "contexts": v["contexts"]}, indent=1,
                     default=list, ensure_ascii=False)[:2000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
