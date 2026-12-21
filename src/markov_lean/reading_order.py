"""Does a judge carry an area along the order it reads?  The reading-order test on the shuffled relabel.

    python -m markov_lean.reading_order          # inputs in data/repro, output in results/robustness/reading_order

In the shuffled-order control (``claude_context_control``) both Claude judges labelled 300 proofs a second
time with the steps shown in a random order and with random step ids, so the judge could not read the true
position of a step.  The permutation is stored (``shown_order`` in ``manifest.json``: the true step numbers
in the order shown) and is the same for both judges (``context_control.shuffled_view``, seeded by proof).
The Qwen and NVIDIA-hosted controls used the same permutation.

Because the reading order was drawn at random, independently of the proof, it separates two distances
that coincide in every in-order labelling:

* the **reading distance** ``d_read``: how many shown positions apart the judge read two steps;
* the **proof distance** ``d_proof``: how many positions apart the two steps are in the proof (positions
  among the steps shown for that proof, in true order).

Two within-proof matched ratios, both with the estimator of the paper's Equation 3
(``confound.matched_ratio``: adjacent switch rate over the far switch rate reweighted to the adjacent
pairs' strata; strata are proof x stratum cell; "adjacent" is distance 1, "far" is distance 3 to 10):

* ``rho_read``: adjacent versus far **in reading order**, with strata = proof x proof-distance band x
  goal-similarity cell.  The proof distance is held fixed and the reading distance is randomized, so
  ``rho_read`` below 1 means the judge gives steps it read one after the other the same area more often
  than equally similar steps it read far apart, at the same distance in the proof: carry-over along the
  reading (context or repeated errors).  ``rho_read`` near 1 means no such carry-over.
  ``rho_read_far`` keeps only pairs 3 or more positions apart in the proof.
* ``rho_proof``: adjacent versus far **in proof order**, with strata = proof x reading-distance band x
  goal-similarity cell: the order effect in the proofs with the judge's reading distance held fixed.

Reference: the same ``rho_proof`` without the reading-distance bands on the fresh in-order labels of the
same proofs (reading order = proof order there, so the two effects cannot be told apart).

Goal similarity cells are the paper's "all three" cells (10 full-goal cosine x 5 target cosine quantile
bins x the target Jaccard bins of ``confound``), with quantile edges and TF-IDF weights from the shown
steps of these proofs (the main analysis fits them on the whole step sample).  Distances count shown
steps, labelled or not, because the judge read every shown step.  Proof-distance and reading-distance
bands: 1, 2, 3-4, 5-8, 9-16, 17+.  95% intervals from one bootstrap over proofs shared by every estimate
(so differences are paired).

Sensitivity to carry-over: copying the area of the previously read step onto a share ``q`` of steps, along
the reading order, into the observed shuffled labels shows how far ``rho_read`` moves for a given amount of
carry-over, and so which amounts the interval leaves room for.

Outputs in ``--out``: ``summary.json``, ``REPORT.md``, ``estimates.csv``, ``raw_by_read_distance.csv``,
``carryover.csv``, and ``reading_order.{pdf,png}`` (also ``--figures/fig_reading_order.pdf``).  Inputs: the
control's manifest and labels, copied unchanged from ``origin/mac-results:results/context_control/`` into
``data/repro/context_control/`` (``claude/manifest.json``, ``claude/labels.parquet``, the Qwen and the two
NVIDIA-hosted judges' ``labels.parquet``), and ``data/repro/pilot_steps.parquet``.  No API call.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .confound import build_matrices, jaccard_bin, matched_ratio, pair_jaccard, qbin
from .context_free import interval, proof_bootstrap, row_cosine_distance

PROOF_LEVEL_STEP = -1
FAR_MIN, FAR_MAX = 3, 10
BAND_EDGES = (1, 2, 3, 5, 9, 17)          # bands 1, 2, 3-4, 5-8, 9-16, 17+
BAND_NAMES = ("1", "2", "3-4", "5-8", "9-16", "17+")
CLAUDE = {"haiku": "claude-haiku-5-5", "sonnet": "claude-sonnet-5-5"}
DEFAULT_OUT = "results/robustness/reading_order"
REPRO = "data/repro/context_control"     # copies of the control's files from the mac-results branch
OTHERS = {"qwen": f"{REPRO}/qwen_labels.parquet", "step": f"{REPRO}/step_labels.parquet",
          "glm": f"{REPRO}/glm_labels.parquet"}
DEFAULT_FIGURES = "paper/figures"


# --------------------------------------------------------------------------- reading orders


def reading_orders(manifest: dict[str, dict], condition: str = "shuffled") -> dict[str, list[int]]:
    """Proof id -> true step numbers in the order the judge read them.  Every judge of a proof must have
    been shown the same order (``ValueError`` otherwise)."""
    out: dict[str, list[int]] = {}
    for e in manifest.values():
        if e.get("condition") != condition:
            continue
        order = [int(s) for s in e["shown_order"]]
        if sorted(order) != sorted(int(v) for v in e["back"].values()):
            raise ValueError(f"shown_order and back disagree for {e['proof_id']}")
        old = out.setdefault(e["proof_id"], order)
        if old != order:
            raise ValueError(f"judges of {e['proof_id']} were shown different orders")
    return out


def replay_order(proof_id: str, steps: list[int], seed: int = 0) -> list[int]:
    """The permutation of ``context_control.shuffled_view`` from the proof id, the seed and the shown steps
    alone (true order), so a control whose manifest has no ``shown_order`` can be checked against it."""
    from .context_control import _rng

    steps = sorted(steps)
    n = len(steps)
    rng = _rng(proof_id, seed)
    order = list(range(n))
    if n >= 2:
        while order == list(range(n)):
            rng.shuffle(order)
    return [steps[i] for i in order]


def band(d: np.ndarray) -> np.ndarray:
    return (np.searchsorted(np.asarray(BAND_EDGES), d, side="right") - 1).astype(np.int64)


# --------------------------------------------------------------------------- pairs of shown steps


class ShownPairs:
    """Every pair of shown steps of each proof, with reading distance, proof distance and goal-similarity
    cells.  ``rows`` (a frame in (proof, true step) order) are the shown steps; labels are aligned to them."""

    def __init__(self, steps: pd.DataFrame, orders: dict[str, list[int]], log=print):
        steps = steps.assign(proof_id=steps["proof_id"].astype(str), step=steps["step"].astype(int))
        want = pd.DataFrame([(p, s) for p, o in orders.items() for s in o], columns=["proof_id", "step"])
        rows = want.merge(steps, on=["proof_id", "step"], how="left", validate="one_to_one")
        missing = rows["state_before"].isna().sum()
        if missing:
            raise ValueError(f"{missing} shown steps are not in the step table")
        rows = rows.sort_values(["proof_id", "step"], kind="stable").reset_index(drop=True)
        self.proof_ids = np.array(sorted(orders))
        self.P = len(self.proof_ids)
        pindex = {p: k for k, p in enumerate(self.proof_ids)}
        rows["pidx"] = rows["proof_id"].map(pindex).astype(int)
        rows["pos_proof"] = rows.groupby("proof_id").cumcount()
        read_pos = {(p, s): k for p, o in orders.items() for k, s in enumerate(o)}
        rows["pos_read"] = [read_pos[(p, s)] for p, s in zip(rows["proof_id"], rows["step"])]
        self.rows = rows
        I, J = [], []
        starts = np.flatnonzero(np.r_[True, rows["pidx"].to_numpy()[1:] != rows["pidx"].to_numpy()[:-1]])
        ends = np.r_[starts[1:], len(rows)]
        for a, b in zip(starts, ends):
            i, j = np.triu_indices(b - a, 1)
            I.append(i + a); J.append(j + a)
        self.I, self.J = np.concatenate(I), np.concatenate(J)
        self.proof = rows["pidx"].to_numpy()[self.I]
        self.d_proof = np.abs(rows["pos_proof"].to_numpy()[self.J] - rows["pos_proof"].to_numpy()[self.I])
        self.d_read = np.abs(rows["pos_read"].to_numpy()[self.J] - rows["pos_read"].to_numpy()[self.I])
        log(f"  {self.P} proofs, {len(rows)} shown steps, {len(self.I)} pairs")
        M = build_matrices(rows, log)
        dfull = row_cosine_distance(M["Xf"], self.I, self.J)
        dtarg = row_cosine_distance(M["Xt"], self.I, self.J)
        jac = pair_jaccard(M["B"], self.I, self.J, M["bsize"])
        ident = M["thash"][self.I] == M["thash"][self.J]
        self.cell = (qbin(dfull, 10) * 6 + qbin(dtarg, 5)) * 5 + jaccard_bin(jac, ident)
        self.n_cells = int(self.cell.max()) + 1

    def align(self, labels: pd.DataFrame, judge: str) -> np.ndarray:
        """Areas of one judge aligned to ``rows`` (object array, None where unlabelled)."""
        lab = labels[(labels["judge"] == judge) & (labels["step"] != PROOF_LEVEL_STEP)]
        key = dict(zip(zip(lab["proof_id"].astype(str), lab["step"].astype(int)), lab["msc"].astype(str)))
        return np.array([key.get((p, s)) for p, s in zip(self.rows["proof_id"], self.rows["step"])], dtype=object)


def consensus(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.array([x if (x is not None and x == y) else None for x, y in zip(a, b)], dtype=object)


# --------------------------------------------------------------------------- estimates


def _ratio(pr: ShownPairs, y: np.ndarray, kind: str, W: np.ndarray) -> dict:
    """One matched ratio of labels ``y`` (aligned to ``pr.rows``).  ``kind``: ``read`` (adjacent vs far in
    reading order, proof-distance bands held), ``read_far`` (same, pairs 3+ apart in the proof),
    ``proof`` (adjacent vs far in proof order, reading-distance bands held) or ``proof_plain`` (proof order,
    no reading bands: Equation 3 on these pairs)."""
    ok = np.array([v is not None for v in y])
    use = ok[pr.I] & ok[pr.J]
    sw = np.array([y[i] != y[j] for i, j in zip(pr.I, pr.J)], dtype=np.int8)
    if kind.startswith("read"):
        d, other = pr.d_read, pr.d_proof
    else:
        d, other = pr.d_proof, pr.d_read
    cell = pr.cell if kind == "proof_plain" else band(other) * pr.n_cells + pr.cell
    keep = use & (d <= FAR_MAX)
    if kind == "read_far":
        keep &= pr.d_proof >= FAR_MIN
    r = matched_ratio(sw, d, cell, pr.proof, pr.P, adj=(d == 1), far=(d >= FAR_MIN) & (d <= FAR_MAX), keep=keep, W=W)
    A, N, F, _ = r.pop("_per_proof")
    boot = (W @ A) / np.where(W @ F > 0, W @ F, np.nan)
    return {"ratio": r["ratio_wp"], "ci": r.get("ratio_wp_ci"), "n_adjacent": r["n_adjacent"],
            "n_adjacent_matched": r["n_adjacent_matched"], "coverage": r["coverage"],
            "n_proofs_matched": r["n_proofs_matched"], "adjacent_rate": r["adjacent_rate"],
            "far_rate_matched": r["far_rate_matched"], "_boot": boot}


def raw_by_read_distance(pr: ShownPairs, y: np.ndarray, max_d: int = 10) -> pd.DataFrame:
    """Switch share of pairs 3+ apart in the proof, by reading distance (no matching: a description)."""
    ok = np.array([v is not None for v in y])
    use = ok[pr.I] & ok[pr.J] & (pr.d_proof >= FAR_MIN)
    sw = np.array([y[i] != y[j] for i, j in zip(pr.I, pr.J)], dtype=float)
    d = np.minimum(pr.d_read, max_d)
    rows = []
    for k in range(1, max_d + 1):
        m = use & (d == k)
        rows.append({"d_read": f"{k}+" if k == max_d else str(k), "pairs": int(m.sum()),
                     "switch_share": float(sw[m].mean()) if m.any() else float("nan")})
    return pd.DataFrame(rows)


def carry_over(pr: ShownPairs, orders: dict[str, list[int]], y: np.ndarray, q: float, rng: np.random.Generator) -> np.ndarray:
    """``y`` with each labelled step, with probability ``q``, given the area of the labelled step read just
    before it (after that step's own copy), walking each proof in reading order."""
    y = y.copy()
    idx = {(p, s): k for k, (p, s) in enumerate(zip(pr.rows["proof_id"], pr.rows["step"]))}
    for p, order in orders.items():
        prev = None
        for s in order:
            k = idx[(p, s)]
            if y[k] is None:
                continue
            if prev is not None and rng.random() < q:
                y[k] = y[prev]
            prev = k
    return y


def analyse(pr: ShownPairs, orders: dict[str, list[int]], labellers: dict[str, np.ndarray],
            ordered: dict[str, np.ndarray], *, n_boot: int = 2000, seed: int = 0,
            q_grid=(0.0, 0.02, 0.05, 0.10, 0.20), sim_reps: int = 20, sim_for: tuple[str, ...] = ("consensus", "haiku", "sonnet"),
            log=print) -> dict:
    W = proof_bootstrap(pr.P, n_boot, seed)
    est, raw, carry = [], [], []
    S: dict = {"proofs": pr.P, "shown_steps": int(len(pr.rows)), "pairs": int(len(pr.I)), "n_boot": n_boot,
               "seed": seed, "far": [FAR_MIN, FAR_MAX], "bands": list(BAND_NAMES), "labellers": {}}
    for name, y in labellers.items():
        log(f"  {name}")
        res = {k: _ratio(pr, y, k, W) for k in ("read", "read_far", "proof", "proof_plain")}
        if name in ordered:
            res["ordered_proof"] = _ratio(pr, ordered[name], "proof_plain", W)
        d = {}
        b = {k: v.pop("_boot") for k, v in res.items()}
        d["read_minus_proof"] = {"diff": res["read"]["ratio"] - res["proof"]["ratio"],
                                 "ci": interval(b["read"] - b["proof"])}
        if "ordered_proof" in res:
            d["shuffled_proof_minus_ordered"] = {"diff": res["proof"]["ratio"] - res["ordered_proof"]["ratio"],
                                                 "ci": interval(b["proof"] - b["ordered_proof"])}
        lab = sum(v is not None for v in y)
        npf = int(pd.Series([v is not None for v in y]).groupby(pr.rows["pidx"].to_numpy()).sum().ge(2).sum())
        S["labellers"][name] = {"labelled_steps": int(lab), "proofs_2plus": npf, **res, "paired": d}
        for k, v in res.items():
            est.append({"labeller": name, "estimand": k, "ratio": v["ratio"], "ci_low": (v["ci"] or [np.nan])[0],
                        "ci_high": (v["ci"] or [np.nan, np.nan])[1], "adjacent_pairs": v["n_adjacent"],
                        "adjacent_matched": v["n_adjacent_matched"], "proofs_matched": v["n_proofs_matched"],
                        "adjacent_rate": v["adjacent_rate"], "far_rate_matched": v["far_rate_matched"]})
        t = raw_by_read_distance(pr, y)
        t.insert(0, "labeller", name)
        raw.append(t)
        if name in sim_for:
            rng = np.random.default_rng(seed)
            for q in q_grid:
                reps = [_ratio(pr, carry_over(pr, orders, y, q, rng), "read", W[:0])["ratio"]
                        for _ in range(1 if q == 0 else sim_reps)]
                carry.append({"labeller": name, "q": q, "rho_read_mean": float(np.mean(reps)),
                              "rho_read_sd": float(np.std(reps)), "reps": len(reps)})
    S["carryover"] = carry
    S["carryover_bound"] = carry_bound(S, carry)
    return {"summary": S, "estimates": pd.DataFrame(est), "raw": pd.concat(raw, ignore_index=True),
            "carryover": pd.DataFrame(carry)}


def carry_bound(S: dict, carry: list[dict]) -> dict:
    """Per simulated labeller: the copy share at which ``rho_read`` would fall to the interval's lower end
    and to 0.90, by linear interpolation of the mean simulated ``rho_read`` over the grid (approximate)."""
    out = {}
    for name in {c["labeller"] for c in carry}:
        g = sorted((c["q"], c["rho_read_mean"]) for c in carry if c["labeller"] == name)
        q, r = np.array([a for a, _ in g]), np.array([b for _, b in g])
        lo = S["labellers"][name]["read"]["ci"][0]
        def inv(target):
            if target >= r[0]:
                return 0.0
            if target < r[-1]:
                return float("nan")
            return float(np.interp(target, r[::-1], q[::-1]))
        out[name] = {"q_at_ci_low": inv(lo), "q_at_0.90": inv(0.90 * r[0]),
                     "note": "q at 0.90 is the copy share that lowers the observed rho_read by a factor 0.90"}
    return out


# --------------------------------------------------------------------------- report and figure


def _f(x, d=2):
    return "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _ci(v, d=2):
    return "" if not v else f"[{_f(v[0], d)}, {_f(v[1], d)}]"


NICE = {"consensus": "Consensus (both Claude judges agree)", "haiku": "Claude Haiku 5.5", "sonnet": "Claude Sonnet 5.5",
        "qwen": "Qwen 2.5 7B (local)", "step": "Step 5 preview (NVIDIA-hosted)", "glm": "GLM 5.3 flash (NVIDIA-hosted)"}


def markdown(S: dict) -> str:
    L = ["# Reading-order test on the shuffled relabel", "",
         f"{S['proofs']} proofs, {S['shown_steps']} shown steps, {S['pairs']} pairs of shown steps in the same proof. "
         "Reading distance = positions apart in the order the judge read the steps (random); proof distance = "
         "positions apart in the proof. Ratios use Equation 3 (adjacent = distance 1, far = distance 3 to 10) "
         "within proof x all-three goal-similarity cells, plus bands of the other distance "
         f"({', '.join(S['bands'])}). 95% intervals: bootstrap over proofs ({S['n_boot']} resamples, shared).", "",
         "| labeller | proofs | labelled steps | rho_read [95% CI] | rho_read, 3+ apart in proof | rho_proof at fixed reading distance | "
         "rho_read - rho_proof | in-order labels, rho_proof | shuffled - in-order rho_proof |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, v in S["labellers"].items():
        o = v.get("ordered_proof")
        p = v["paired"]
        s1 = p.get("shuffled_proof_minus_ordered")
        L.append(f"| {NICE.get(name, name)} | {v['proofs_2plus']} | {v['labelled_steps']} | {_f(v['read']['ratio'])} {_ci(v['read']['ci'])} "
                 f"({v['read']['n_adjacent_matched']} pairs) | {_f(v['read_far']['ratio'])} {_ci(v['read_far']['ci'])} | "
                 f"{_f(v['proof']['ratio'])} {_ci(v['proof']['ci'])} | {_f(p['read_minus_proof']['diff'], 3)} "
                 f"{_ci(p['read_minus_proof']['ci'], 3)} | "
                 f"{(_f(o['ratio']) + ' ' + _ci(o['ci'])) if o else '–'} | "
                 f"{(_f(s1['diff'], 3) + ' ' + _ci(s1['ci'], 3)) if s1 else '–'} |")
    L += ["", "Proof order in the shuffled labels without the reading-distance bands (Equation 3 on these pairs):", ""]
    for name, v in S["labellers"].items():
        L.append(f"- {NICE.get(name, name)}: {_f(v['proof_plain']['ratio'])} {_ci(v['proof_plain']['ci'])}")
    L += ["", "Carry-over sensitivity (copy the area of the step read just before onto a share q of steps, along "
          "the reading order, in the observed shuffled labels; mean over replicates):", "",
          "| labeller | q | rho_read | sd |", "|---|---|---|---|"]
    for c in S["carryover"]:
        L.append(f"| {NICE.get(c['labeller'], c['labeller'])} | {c['q']:.2f} | {c['rho_read_mean']:.3f} | {c['rho_read_sd']:.3f} |")
    for name, b in S.get("carryover_bound", {}).items():
        L += ["", f"{NICE.get(name, name)}: the interval's lower end corresponds to copying on about "
              f"{100 * b['q_at_ci_low']:.1f}% of steps; lowering rho_read by a factor of 0.90 would take about "
              f"{100 * b['q_at_0.90']:.1f}% (linear interpolation over the grid)."]
    L += ["", "Reading: rho_read near 1 says the judge does not give steps it read one after the other the same "
          "area more often than equally similar steps it read far apart, at the same distance in the proof. "
          "rho_proof below 1 at fixed reading distance is order in the proofs that the judge's reading order "
          "cannot have made."]
    return "\n".join(L) + "\n"


def draw(S: dict, carry: pd.DataFrame, raw: pd.DataFrame):
    import matplotlib.pyplot as plt

    from . import style

    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.7), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.45, 1]})
        ax = axes[0]
        names = [n for n in ("consensus", "haiku", "sonnet", "qwen") if n in S["labellers"]]
        series = [("read", "Reading order (proof distance fixed)", style.ROLE["result"]),
                  ("proof", "Proof order (reading distance fixed)", style.ROLE["baseline"]),
                  ("ordered_proof", "Proof order, in-order labels", style.ROLE["control"])]
        off = {"read": -0.22, "proof": 0.0, "ordered_proof": 0.22}
        for k, lab, (col, mk) in series:
            ys, xs, lo, hi = [], [], [], []
            for i, n in enumerate(names):
                v = S["labellers"][n].get(k)
                if not v or v["ci"] is None or not np.isfinite(v["ratio"]):
                    continue
                ys.append(i + off[k]); xs.append(v["ratio"]); lo.append(v["ci"][0]); hi.append(v["ci"][1])
            xs, lo, hi = np.array(xs), np.array(lo), np.array(hi)
            ax.errorbar(xs, ys, xerr=[xs - lo, hi - xs], fmt=mk, color=col, ms=4.5, lw=1.1, capsize=0, label=lab)
        ax.axvline(1.0, **style.REFERENCE_LINE)
        ax.set_yticks(range(len(names)))
        short = {"consensus": "Consensus", "haiku": "Haiku", "sonnet": "Sonnet", "qwen": "Qwen 2.5 7B",
                 "step": "StepFun", "glm": "GLM"}  # v26: names as in the text (Qwen 2.5 7B, the StepFun judge)
        ax.set_yticklabels([short[n] for n in names])
        ax.set_ylim(len(names) + 0.9, -0.5)          # room under the last row for the legend
        ax.set_xlabel("Matched ratio (adjacent / far)")
        ax.legend(loc="lower left", frameon=False, fontsize=7.5, ncol=1, borderaxespad=0.1)
        ax = axes[1]
        c = carry[carry["labeller"] == "consensus"] if (carry["labeller"] == "consensus").any() else carry
        col, mk = style.ROLE["secondary"]
        ax.errorbar(100 * c["q"], c["rho_read_mean"], yerr=1.96 * c["rho_read_sd"], fmt=mk + "-", color=col, ms=4.5,
                    lw=1.1, capsize=0, label="Simulated copying")
        v = S["labellers"]["consensus"]["read"] if "consensus" in S["labellers"] else None
        if v:
            ax.axhspan(v["ci"][0], v["ci"][1], color=style.COLORS["red"], alpha=0.15, lw=0)
            ax.axhline(v["ratio"], color=style.COLORS["red"], lw=1.1, label="Observed (95% interval)")
        ax.axhline(1.0, **style.REFERENCE_LINE)
        ax.set_xlabel("Steps given the previously read area (%)")
        ax.set_ylabel(r"$\rho_{\mathrm{read}}$, consensus")
        ax.legend(loc="lower left", frameon=False, fontsize=7.5)
        style.panel_labels(axes, xs=[-0.2, -0.25])
    return fig


def redraw(out: str | Path = DEFAULT_OUT, figures: str | Path | None = DEFAULT_FIGURES) -> list[Path]:
    """Redraw the figure from the saved ``summary.json``, ``carryover.csv`` and ``raw_by_read_distance.csv``
    (no labels or states read)."""
    from . import style
    out = Path(out)
    fig = draw(json.loads((out / "summary.json").read_text()), pd.read_csv(out / "carryover.csv"),
               pd.read_csv(out / "raw_by_read_distance.csv"))
    paths = style.save(fig, out / "reading_order")
    if figures:
        paths += style.save(fig, Path(figures) / "fig_reading_order", png=False)
    style.check(fig, out / "reading_order")
    return paths


# --------------------------------------------------------------------------- run


def load_other(path: Path, prefix: str) -> pd.DataFrame | None:
    if not path.exists():
        return None
    lab = pd.read_parquet(path)
    lab = lab[lab["judge"].astype(str).str.startswith(prefix)]
    return lab


def run(manifest: str | Path, claude_labels: str | Path, steps: str | Path, out: str | Path = DEFAULT_OUT,
        figures: str | Path | None = DEFAULT_FIGURES, others: dict[str, str] | None = None, n_boot: int = 2000,
        seed: int = 0, sim_reps: int = 20, log=print) -> dict:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    man = json.loads(Path(manifest).read_text())
    orders = reading_orders(man)
    replay_ok = sum(replay_order(p, o) == o for p, o in orders.items())
    log(f"{len(orders)} proofs; the shuffled_view permutation replays for {replay_ok}")
    st = pd.read_parquet(steps, columns=["proof_id", "step", "state_before", "tactic", "file_path"])
    st = st[st["proof_id"].astype(str).isin(set(orders))]
    pr = ShownPairs(st, orders, log)
    lab = pd.read_parquet(claude_labels)
    y = {k: pr.align(lab, f"{m}#shuffled") for k, m in CLAUDE.items()}
    yo = {k: pr.align(lab, f"{m}#ordered") for k, m in CLAUDE.items()}
    labellers = {"consensus": consensus(y["haiku"], y["sonnet"]), **y}
    ordered = {"consensus": consensus(yo["haiku"], yo["sonnet"]), **yo}
    extra = {}
    for key, path in (others or {}).items():
        t = pd.read_parquet(path)
        judges = sorted(t["judge"].astype(str).unique())
        sh = [j for j in judges if j.endswith("#shuffled")]
        od = [j for j in judges if j.endswith("#ordered")]
        if not sh:
            continue
        ys = pr.align(t, sh[0])
        stepped = set(zip(t["proof_id"].astype(str), t["step"].astype(int)))
        shown = set(zip(pr.rows["proof_id"], pr.rows["step"]))
        extra[key] = {"proofs": int(t[t["judge"] == sh[0]]["proof_id"].nunique()),
                      "labels_off_shown_steps": int(len({x for x in stepped if x[1] != PROOF_LEVEL_STEP} - shown))}
        labellers[key] = ys
        if od:
            ordered[key] = pr.align(t, od[0])
    res = analyse(pr, orders, labellers, ordered, n_boot=n_boot, seed=seed, sim_reps=sim_reps, log=log)
    S = res["summary"]
    S["replayed_permutations"] = replay_ok
    S["other_judges"] = extra
    S["inputs"] = {"manifest": str(manifest), "claude_labels": str(claude_labels), "steps": str(steps), **(others or {})}
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    res["estimates"].to_csv(out / "estimates.csv", index=False)
    res["raw"].to_csv(out / "raw_by_read_distance.csv", index=False)
    res["carryover"].to_csv(out / "carryover.csv", index=False)
    (out / "REPORT.md").write_text(markdown(S))
    fig = draw(S, res["carryover"], res["raw"])
    from . import style
    paths = style.save(fig, out / "reading_order")
    if figures:
        paths += style.save(fig, Path(figures) / "fig_reading_order", png=False)
    style.check(fig, out / "reading_order")
    log("wrote " + ", ".join(str(p) for p in paths))
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--manifest", default=f"{REPRO}/claude_manifest.json")
    ap.add_argument("--claude-labels", default=f"{REPRO}/claude_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--other", action="append", default=None, metavar="NAME=LABELS",
                    help="another judge's control labels (same permutation), e.g. qwen=results/.../labels.parquet")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--sim-reps", type=int, default=20)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    others = dict(o.split("=", 1) for o in a.other) if a.other is not None else dict(OTHERS)
    run(a.manifest, a.claude_labels, a.steps, a.out, a.figures or None, others, a.n_boot, a.seed, a.sim_reps)
    return 0


if __name__ == "__main__":
    sys.exit(main())
