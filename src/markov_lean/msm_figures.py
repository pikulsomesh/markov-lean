"""Redraw the six Markov state model figures of the appendix (Appendix ``app:msm``) from real outputs.

Four come straight from a ``markov-lean msm`` run directory (implied timescales, coarse transition
matrix and the two Chapman--Kolmogorov figures). The other two join the run's macrostates with the
judges' consensus labels: a composition heatmap (which consensus areas make up each macrostate) and
the network of moves between consensus areas. Files are written as ``msm_*.pdf``.

    python -m markov_lean.msm_figures --msm <results/pilot3/msm of the mac-results branch> \\
        --labels data/repro/pilot_judge_labels.parquet \\
        --assignments <results/pilot3/msm>/assignments.parquet --out paper/figures

The table of the appendix (NMI against the judges) scores the same run, so draw every figure from it.
The transition matrix is the Chapman--Kolmogorov estimate at the model lag (each microstate weighted by its
macrostate membership), not PCCA+'s coarse-grained matrix, which removes the overlap of the fuzzy memberships and
so shows far more staying than the test's own first points.

No API calls; reads only local files. Prints the caption numbers as JSON.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import figures as fg
from . import paper_figures as pf
from . import style
from .msc import short_title

OTHER = "Other"
# `markov-lean paper` writes the old names into paper/figures on the Mac (untracked); these names keep the two apart
NAMES = {"implied_timescales": "msm_timescales", "transition_matrix": "msm_transitions",
         "chapman_kolmogorov_diagonal": "msm_ck_stay", "chapman_kolmogorov": "msm_ck"}


def one_step_matrix(ck: pd.DataFrame) -> np.ndarray:
    """Macrostate transition probabilities at the shortest lag of a Chapman--Kolmogorov table (its estimates)."""
    sub = ck[ck["lag"] == ck["lag"].min()]
    k = int(max(sub["from_set"].max(), sub["to_set"].max())) + 1
    T = np.zeros((k, k))
    T[sub["from_set"].to_numpy(int), sub["to_set"].to_numpy(int)] = sub["estimated"].to_numpy()
    return T


def composition(macro: pd.Series, area: pd.Series, top: int = 11) -> tuple[pd.DataFrame, pd.Series]:
    """Share of each macrostate's steps in each consensus area (columns sum to 1).

    Rows are the ``top`` areas with the most steps overall, in MSC order, then ``Other``. Also returns
    each macrostate's share of all steps.
    """
    area = area.astype(str)
    keep = area.value_counts().head(top).index
    folded = area.where(area.isin(keep), OTHER)
    tab = pd.crosstab(folded, macro)
    rows = sorted([a for a in tab.index if a != OTHER]) + ([OTHER] if OTHER in tab.index else [])
    tab = tab.loc[rows]
    cols = sorted(tab.columns, key=lambda m: int(m))
    tab = tab[cols]
    share = tab.sum(axis=0) / tab.to_numpy().sum()
    return tab / tab.sum(axis=0), share


def composition_heatmap(comp: pd.DataFrame, share: pd.Series, nmi: float):
    """Areas (rows) by macrostates (columns); a macrostate's column gives its mix of consensus areas."""
    import matplotlib.pyplot as plt
    import seaborn as sns

    fig, ax = plt.subplots(figsize=(style.COLUMN_WIDTH, 3.0), layout="constrained")
    shown = comp.copy()
    shown.index = [a if a == OTHER else short_title(a, with_code=False) for a in shown.index]
    shown.columns = [f"M{int(m) + 1}" for m in shown.columns]
    sns.heatmap(shown, ax=ax, cmap=style.seq_cmap(), vmin=0, vmax=1, linewidths=0.5, linecolor="white",
                cbar_kws={"shrink": 0.6, "pad": 0.02, "aspect": 15}, xticklabels=1, yticklabels=1)
    ax.collections[0].colorbar.ax.tick_params(labelsize=7, length=2)
    ax.set_xticklabels(shown.columns, rotation=90, fontsize=7)
    ax.set_yticklabels(ax.get_yticklabels(), rotation=0, fontsize=8)
    ax.tick_params(length=0)
    big = int(share.idxmax())
    ax.set_xlabel(f"Macrostate (M{big + 1}: {100 * share.max():.0f}% of consensus steps)", fontsize=9)
    ax.set_ylabel("")
    fig.nmi = nmi
    return fig


def main(argv: list[str] | None = None) -> dict:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--msm", type=Path, required=True, help="markov-lean msm run directory")
    ap.add_argument("--labels", type=Path, required=True, help="judge labels (proof_id, step, judge, msc)")
    ap.add_argument("--assignments", type=Path, required=True,
                    help="label-free macrostate of each judged step (proof_id, step, macrostate)")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--top", type=int, default=11, help="areas named in the composition heatmap")
    ap.add_argument("--edges", type=int, default=12, help="flows drawn in the area network")
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    nums: dict = {}

    # implied timescales, coarse matrix and Chapman--Kolmogorov, exactly as `markov-lean paper` draws them
    from .paper import Build, Sources, _build_msm  # noqa: PLC0415
    src = Sources(results=a.msm.parent, msm=a.msm)
    b = Build()
    _build_msm(src, b)
    one = one_step_matrix(pd.read_csv(a.msm / "ck_test.csv"))
    b.figures["transition_matrix"] = (fg.transition_heatmap(one, [f"M{k + 1}" for k in range(len(one))],
                                                            check_stochastic=False), "", "")
    for name, out in NAMES.items():
        fg.save_pdf(b.figures[name][0], a.out / f"{out}.pdf")
    nums.update(stay_one_step=[round(float(x), 3) for x in np.diag(one)])

    cons = pf.consensus_steps(pd.read_parquet(a.labels))
    asg = pd.read_parquet(a.assignments)
    asg = asg[asg["macrostate"] >= 0]
    m = cons.merge(asg[["proof_id", "step", "macrostate"]], on=["proof_id", "step"], how="inner")
    nmi = fg.nmi(m["macrostate"].astype(str).to_numpy(), m["area"].astype(str).to_numpy())
    comp, share = composition(m["macrostate"], m["area"], a.top)
    with style.context():
        fig = composition_heatmap(comp, share, nmi)
    fg.save_pdf(fig, a.out / "msm_areas.pdf")   # outside the context: its rc crops to the ink, this keeps 3.25 in
    nums.update(consensus_steps=int(len(m)), proofs=int(m["proof_id"].nunique()), macro_nmi=round(float(nmi), 4),
                largest_macrostate_share=round(float(share.max()), 3))

    tr = fg.area_transitions(cons, area_col="area")
    fig = fg.area_network(tr, steps=cons["area"].value_counts(), edges=a.edges, label_min=0.3)
    fg.save_pdf(fig, a.out / "msm_area_network.pdf")
    nums.update(net_areas=int(fig.areas_shown), net_flows=int(fig.flows_shown),
                net_coverage_pct=round(100 * fig.moves_shown / fig.moves_total, 1))
    print(json.dumps(nums, indent=1))
    return nums


if __name__ == "__main__":
    main()
