"""Area switches within one goal against switches where the goal in focus changes.

    python -m markov_lean.goal_focus --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --out results/robustness/goal_focus

A *move* is a pair of consecutive consensus-labelled steps of one proof (the two Claude judges give both steps
an area and agree on it), as in the paper's switch statistics; a *switch* is a move whose two areas differ.
Lean proofs work on several goals: ``constructor``, ``refine``, case splits and ``have`` open new goals, and a
goal that is closed hands the focus to the next one (``·`` bullets, the end of a nested ``by`` block).  This
module asks how many switches happen while one goal is being transformed and how many happen when the goal in
focus changes.

**Goals in a state.**  LeanDojo pretty-prints a tactic state as goal blocks separated by blank lines, each with
its hypotheses and one line that starts with the turnstile; ``no goals`` when none is left.  The state before a
tactic is the *focused* view: inside a bullet or a nested ``by`` block only the goals of that block appear, so a
state may show one goal while others wait outside it.

**Transition rule** for consecutive tactic steps ``t`` and ``t + 1`` of one proof, with ``nb`` and ``na`` the
goals shown before and after ``t`` and ``g`` the first goal before ``t + 1``:

* ``close``: ``t`` leaves no goal (``na = 0``) or fewer goals than it found (``na < nb``): the goal in focus was
  closed and ``t + 1`` works on another goal;
* ``split``: ``t`` leaves more goals than it found (``na > nb``: ``constructor``, ``refine`` with several holes,
  ``cases``, ``induction``, ``by_cases``, ``have`` without a proof, a rewrite that adds a side condition) and
  ``t + 1`` works on one of them;
* ``same``: ``na = nb`` and ``g`` is the first goal after ``t`` (same block, or the same target with hypotheses
  that an untraced step changed): ``t + 1`` keeps transforming the goal ``t`` produced;
* ``jump``: ``na = nb`` and ``g`` is not the first goal after ``t``: a nested ``by`` block starts (``have h : P :=
  by ...``), or ``swap``, ``case`` or ``pick_goal`` moves to another goal.

A move between labelled steps ``i < j`` spans the transitions ``i .. j - 1`` (13% of moves skip steps where the
judges disagree).  It is a **same-goal move** when every transition is ``same``, and a **focus change**
otherwise; its focus-change kind is ``close`` if any transition closes a goal, else ``jump`` if any jumps, else
``split``.

**Measures, per kind**: share of moves, switch rate, share of all switches, share of proofs with at least one
switch of that kind, the within-proof matched ratio ``rho_wp`` (``confound.matched_ratio``: adjacent moves of
the kind against far pairs, lag 3-10, of the same proof in the same goal-similarity cell; all three similarity
measures and cosine cells), the same ratio for the goal-only classifier on the same pairs and the ratio of the
two (calibrated ratio), and the detour share (a switch away from area ``a`` is a detour when the proof's later
consensus-labelled steps return to ``a``; ``area_dynamics.detour_counts``).  Intervals: 95% percentile bootstrap
over proofs.  Sensitivity: moves between consecutive tactic steps only.

It also checks the count of open goals in the pretty-printed states (the paper's 0.85% of steps with several
open goals).

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``kinds.csv``, ``tactics.csv``, ``goal_counts.csv``,
``goal_focus.{pdf,png}`` (and ``--figures/fig_goal_focus.pdf``).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import confound as cf
from .bridges import read_table, tactic_name
from .context_free import count_matrix, crossfit, file_folds, full_tokens, interval, proof_bootstrap
from .switches import KEY

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/robustness/goal_focus"
DEFAULT_FIGURES = "paper/figures"
TRANSITIONS = ("same", "split", "close", "jump")
KINDS = ("all", "same", "focus", "split", "close", "jump")
KIND_NAME = {"all": "all moves", "same": "same goal", "focus": "focus change (any)", "split": "focus: split",
             "close": "focus: goal closed", "jump": "focus: other goal"}


# --------------------------------------------------------------------------- goals in a state


def goal_blocks(state) -> list[str]:
    """Goal blocks of a pretty-printed LeanDojo state (blank-line separated, each with a turnstile line)."""
    if not isinstance(state, str):
        return []
    t = state.strip()
    if not t or t == "no goals":
        return []
    return [b for b in t.split("\n\n") if any(line.startswith("⊢") for line in b.split("\n"))]


def target(block: str) -> str:
    lines = block.split("\n")
    k = next((i for i, line in enumerate(lines) if line.startswith("⊢")), 0)
    return "\n".join(lines[k:])


def classify_transition(before: str, after: str, next_before: str) -> str:
    """Kind of the transition from step ``t`` (states ``before``, ``after``) to step ``t + 1`` (``next_before``)."""
    gb, ga, gn = goal_blocks(before), goal_blocks(after), goal_blocks(next_before)
    nb, na = len(gb), len(ga)
    if na == 0 or na < nb:
        return "close"
    if na > nb:
        return "split"
    if gn and (gn[0] == ga[0] or target(gn[0]) == target(ga[0])):
        return "same"
    return "jump"


def transitions(steps: pd.DataFrame) -> np.ndarray:
    """Kind of the transition from each row to the next row of the same proof (``""`` for a proof's last row).
    ``steps`` sorted by (proof, step) with ``state_before`` and ``state_after``."""
    pid = steps.proof_id.to_numpy()
    sb = steps.state_before.to_numpy(object)
    sa = steps.state_after.to_numpy(object)
    out = np.full(len(steps), "", dtype=object)
    for t in np.flatnonzero(pid[:-1] == pid[1:]):
        out[t] = classify_transition(sb[t], sa[t], sb[t + 1])
    return out


def move_kinds(trans: np.ndarray, ri: np.ndarray, rj: np.ndarray) -> np.ndarray:
    """Kind of each move from row ``ri`` to row ``rj > ri`` (rows of one proof, consecutive steps)."""
    cum = {k: np.concatenate([[0], np.cumsum(trans == k)]) for k in TRANSITIONS}
    has = {k: (cum[k][rj] - cum[k][ri]) > 0 for k in TRANSITIONS}
    return np.select([has["close"], has["jump"], has["split"]], ["close", "jump", "split"], "same").astype(object)


# --------------------------------------------------------------------------- open-goal counts


def goal_counts(steps: pd.DataFrame, labelled: np.ndarray) -> dict:
    nt = steps.state_before.map(lambda s: 0 if not isinstance(s, str) else
                                sum(1 for line in s.split("\n") if line.startswith("⊢"))).to_numpy()
    nbk = steps.state_before.map(lambda s: len(goal_blocks(s))).to_numpy()
    na = steps.state_after.map(lambda s: len(goal_blocks(s))).to_numpy()
    pid = steps.proof_id.to_numpy()
    multi_proof = pd.Series(nbk > 1).groupby(pid).any()
    return {
        "n_steps": int(len(steps)),
        "turnstile_and_block_counts_agree": float((nt == nbk).mean()),
        "share_before_several_goals": float((nbk > 1).mean()),
        "share_before_several_goals_labelled": float((nbk[labelled] > 1).mean()),
        "share_proofs_with_a_several_goal_state_before": float(multi_proof.mean()),
        "share_after_several_goals": float((na > 1).mean()),
        "share_after_no_goals": float((na == 0).mean()),
        "share_after_more_goals_than_before": float((na > nbk).mean()),
        "distribution_before": {str(k): int(v) for k, v in pd.Series(np.minimum(nbk, 5)).value_counts().sort_index().items()},
        "distribution_after": {str(k): int(v) for k, v in pd.Series(np.minimum(na, 5)).value_counts().sort_index().items()},
    }


# --------------------------------------------------------------------------- per-kind measures


def detour_flags(y: np.ndarray, pidx: np.ndarray, I: np.ndarray, J: np.ndarray) -> np.ndarray:
    """For each move (I, J) of labelled positions: does the proof return to ``y[I]`` at J or later?  (Only
    meaningful for switches; ``area_dynamics.detour_counts`` on the proof's sequence.)"""
    out = np.zeros(len(I), bool)
    start = np.r_[0, np.flatnonzero(np.diff(pidx)) + 1]
    end = np.r_[start[1:], len(pidx)]
    last = {}
    for s, e in zip(start, end):          # last position of each area in each proof
        for k in range(s, e):
            last[(s, int(y[k]))] = k
    pstart = start[np.searchsorted(start, I, side="right") - 1]
    for m, (i, j, s0) in enumerate(zip(I, J, pstart)):
        out[m] = last.get((s0, int(y[i])), -1) >= j
    return out


def per_kind(pr, kind: np.ndarray, detour: np.ndarray, W: np.ndarray, cells: dict, lab_cls=None) -> list[dict]:
    adj = pr.lag == 1
    P = pr.P
    proof = pr.proof[adj]
    sw = pr.switch[adj].astype(float)
    det = detour[adj].astype(float)
    n_moves_all = np.bincount(proof, minlength=P).astype(float)
    sw_all = np.bincount(proof, weights=sw, minlength=P)
    Wm, Ws = W @ n_moves_all, W @ sw_all
    Wsum = W.sum(1)
    rows = []
    for k in KINDS:
        if k == "all":
            m = np.ones(adj.sum(), bool)
        elif k == "focus":
            m = kind != "same"
        else:
            m = kind == k
        nm = np.bincount(proof[m], minlength=P).astype(float)
        ns = np.bincount(proof[m], weights=sw[m], minlength=P)
        nd = np.bincount(proof[m], weights=(sw * det)[m], minlength=P)
        has = (ns > 0).astype(float)
        r = {"kind": k, "name": KIND_NAME[k], "moves": int(m.sum()), "switches": int(sw[m].sum()),
             "share_of_moves": float(m.mean()), "share_of_moves_ci": interval((W @ nm) / Wm),
             "switch_rate": float(sw[m].mean()) if m.any() else float("nan"),
             "switch_rate_ci": interval((W @ ns) / (W @ nm)),
             "share_of_switches": float(sw[m].sum() / sw.sum()), "share_of_switches_ci": interval((W @ ns) / Ws),
             "proofs_with_a_switch": float(has.mean()), "proofs_with_a_switch_ci": interval((W @ has) / Wsum),
             "proofs_with_a_move": float((nm > 0).mean()),
             "detour_share": float(nd.sum() / ns.sum()) if ns.sum() else float("nan"),
             "detour_share_ci": interval((W @ nd) / (W @ ns))}
        sel = np.zeros(len(pr.lag), bool)
        sel[np.flatnonzero(adj)[m]] = True
        for ck, cell in cells.items():
            res = cf.matched_ratio(pr.switch, pr.lag, cell, pr.proof, P, adj=sel, W=W)
            r[f"rho_wp_{ck}"] = res["ratio_wp"]
            r[f"rho_wp_{ck}_ci"] = res.get("ratio_wp_ci")
            r[f"matched_moves_{ck}"] = res["n_adjacent_matched"]
            r[f"mh_z_{ck}"] = res["mh_z"]
            if lab_cls is not None:
                rc = cf.matched_ratio(lab_cls, pr.lag, cell, pr.proof, P, adj=sel, W=W)
                r[f"classifier_rho_wp_{ck}"] = rc["ratio_wp"]
                r[f"classifier_rho_wp_{ck}_ci"] = rc.get("ratio_wp_ci")
                c = cf.paired_ratio(res, rc, W)
                r[f"calibrated_{ck}"] = c["ratio"]
                r[f"calibrated_{ck}_ci"] = c["ci"]
        rows.append(r)
    return rows


# --------------------------------------------------------------------------- run


def load(labels: str, steps: str) -> pd.DataFrame:
    D = cf.load_pilot(labels, steps, None)
    st = D["steps"]
    raw = read_table(steps)[["proof_id", "step", "state_after"]].copy()
    raw["proof_id"] = raw.proof_id.astype(str)
    raw["step"] = pd.to_numeric(raw.step).astype("int64")
    st = st.merge(raw.drop_duplicates(KEY), on=KEY, how="left").sort_values(KEY).reset_index(drop=True)
    gaps = st.groupby("proof_id").step.diff().dropna()
    assert (gaps == 1).all(), "steps of a proof must be consecutive"
    return st


def classifier_labels(st: pd.DataFrame, seed: int, log=print) -> np.ndarray:
    """The paper's goal-only control: LinearSVC on one goal state, cross-fitted by file (``confound.run``)."""
    texts = st.state_before.fillna("").astype(str).tolist()
    X = count_matrix(texts, full_tokens)
    codes, names = pd.factorize(st.consensus.fillna("").astype(str))
    y = np.where(st.consensus.notna().to_numpy(), codes, -1)
    fold = file_folds(st.file_path.fillna("").astype(str).to_numpy(), 5, seed)
    rows_c = np.flatnonzero(y >= 0)
    pred = crossfit(X[rows_c], y[rows_c], fold[rows_c], seed=seed)
    lab = np.full(len(y), None, dtype=object)
    lab[rows_c] = np.asarray(names, dtype=object)[pred]
    log(f"  classifier accuracy {(pred == y[rows_c]).mean():.3f}")
    return lab


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, figures=DEFAULT_FIGURES, *, n_boot: int = 2000,
        seed: int = 0, classifier: bool = True, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(labels, steps)
    log(f"{len(st)} steps, {st.proof_id.nunique()} proofs")
    trans = transitions(st)
    labelled = st.consensus.notna().to_numpy()
    S: dict = {"seed": seed, "n_boot": n_boot}
    S["goal_counts"] = goal_counts(st, labelled)
    tc = pd.Series(trans[trans != ""]).value_counts()
    S["transitions"] = {k: int(tc.get(k, 0)) for k in TRANSITIONS}
    M = cf.build_matrices(st, log)
    pr = cf.Pairs(st, st.consensus.to_numpy(object), M)
    adj = pr.lag == 1
    ri, rj = pr.rows[pr.I[adj]], pr.rows[pr.J[adj]]
    kind = move_kinds(trans, ri, rj)
    consecutive = (rj - ri) == 1
    detour = detour_flags(pr.y, pr.pidx, pr.I, pr.J)
    W = proof_bootstrap(pr.P, n_boot, seed)
    cells = {"all3": pr.cells("all3"), "headline": pr.cells("headline")}
    lab_cls = None
    if classifier:
        log("cross-fitting the goal-only classifier")
        lc = classifier_labels(st, seed, log)
        pc = cf.Pairs(st, lc, M)
        assert pc.P == pr.P and len(pc.lag) == len(pr.lag)
        lab_cls = pc.switch
    log("per-kind measures")
    S["kinds"] = per_kind(pr, kind, detour, W, cells, lab_cls)
    # sensitivity: moves between consecutive tactic steps only (drop gapped moves from every kind)
    keep_adj = np.ones(len(pr.lag), bool)
    keep_adj[np.flatnonzero(adj)[~consecutive]] = False
    pr_c = _restrict(pr, keep_adj)
    S["consecutive_only"] = per_kind(pr_c, kind[consecutive], detour[keep_adj], W, {
        k: v[keep_adj] for k, v in cells.items()}, None if lab_cls is None else lab_cls[keep_adj])
    S["gapped_share"] = float((~consecutive).mean())
    # tactics at the first step of each kind of move
    tn = st.tactic.map(tactic_name).to_numpy(object)
    tac = pd.DataFrame({"kind": kind, "tactic": tn[ri], "switch": pr.switch[adj]})
    tab = (tac.groupby(["kind", "tactic"]).agg(moves=("switch", "size"), switches=("switch", "sum"))
           .reset_index().sort_values(["kind", "moves"], ascending=[True, False]))
    tab["switch_rate"] = tab.switches / tab.moves
    tab.groupby("kind").head(15).to_csv(out / "tactics.csv", index=False)
    S["top_tactics"] = {k: g.head(8)[["tactic", "moves", "switch_rate"]].to_dict("records")
                        for k, g in tab.groupby("kind")}
    S["n_moves"] = int(adj.sum())
    S["n_proofs"] = int(pr.P)
    S["inputs"] = (f"Inputs: `{labels}`, `{steps}`. {len(st)} tactic steps of {st.proof_id.nunique()} pilot proofs; "
                   f"{int(labelled.sum())} consensus-labelled steps; {S['n_moves']} moves in {pr.P} proofs with two or "
                   f"more labelled steps. {n_boot} bootstrap resamples over proofs, seed {seed}.")
    S["headline"] = headline(S)
    S["seconds"] = time.time() - t0
    _write(S, out, figures, log)
    return S


def _restrict(pr, keep: np.ndarray):
    """A shallow copy of ``Pairs`` with only the pairs in ``keep``."""
    from types import SimpleNamespace

    return SimpleNamespace(lag=pr.lag[keep], proof=pr.proof[keep], switch=pr.switch[keep], P=pr.P)


def _k(S, name, key="kinds"):
    return next(r for r in S[key] if r["kind"] == name)


def headline(S: dict) -> list[str]:
    a, s, f = _k(S, "all"), _k(S, "same"), _k(S, "focus")
    g = S["goal_counts"]
    H = [f"{f['share_of_moves']:.1%} of moves change the goal in focus and {s['share_of_moves']:.1%} transform the "
         f"same goal.",
         f"Focus changes carry {f['share_of_switches']:.1%} {_ci(f['share_of_switches_ci'], pct=True)} of all area "
         f"switches: their switch rate is {f['switch_rate']:.3f} {_ci(f['switch_rate_ci'])} against "
         f"{s['switch_rate']:.3f} {_ci(s['switch_rate_ci'])} for same-goal moves "
         f"({f['switch_rate'] / s['switch_rate']:.2f} times).",
         f"Proofs with at least one switch: {a['proofs_with_a_switch']:.1%} overall; with a same-goal switch "
         f"{s['proofs_with_a_switch']:.1%}, with a focus-change switch {f['proofs_with_a_switch']:.1%}.",
         f"Within-proof matched ratio (all three measures): same goal {s['rho_wp_all3']:.3f} "
         f"{_ci(s['rho_wp_all3_ci'])}, focus change {f['rho_wp_all3']:.3f} {_ci(f['rho_wp_all3_ci'])} "
         f"(all moves {a['rho_wp_all3']:.3f})."]
    if "calibrated_all3" in s:
        H.append(f"Calibrated by the goal-only classifier on the same pairs: same goal {s['calibrated_all3']:.3f} "
                 f"{_ci(s['calibrated_all3_ci'])}, focus change {f['calibrated_all3']:.3f} "
                 f"{_ci(f['calibrated_all3_ci'])}.")
    H.append(f"Detour share: same goal {s['detour_share']:.1%} {_ci(s['detour_share_ci'], pct=True)}, focus change "
             f"{f['detour_share']:.1%} {_ci(f['detour_share_ci'], pct=True)} (all {a['detour_share']:.1%}).")
    H.append(f"Several open goals in the state before a step: {g['share_before_several_goals']:.2%} of steps "
             f"(the paper's 0.85% holds); but that state is the focused view: {g['share_after_no_goals']:.1%} of "
             f"steps close every goal they show and {g['share_after_several_goals']:.1%} leave several goals.")
    return H


def _ci(v, pct=False):
    if not v or not all(np.isfinite(v)):
        return "[n/a]"
    return f"[{v[0]:.1%}, {v[1]:.1%}]" if pct else f"[{v[0]:.3f}, {v[1]:.3f}]"


def markdown(S: dict) -> str:
    L = ["# Area switches within one goal and where the goal in focus changes", "", S["inputs"], "",
         "## Headline", ""] + [f"- {h}" for h in S["headline"]] + [""]
    g = S["goal_counts"]
    L += ["## Open goals in the pretty-printed states", "",
          f"- Steps whose state before lists several goals: {g['share_before_several_goals']:.2%} "
          f"({g['share_before_several_goals_labelled']:.2%} of consensus-labelled steps; turnstile-line and goal-block "
          f"counts agree on {g['turnstile_and_block_counts_agree']:.1%} of states); "
          f"{g['share_proofs_with_a_several_goal_state_before']:.1%} of proofs have such a step.",
          f"- States after a step: no goals {g['share_after_no_goals']:.1%}, several goals "
          f"{g['share_after_several_goals']:.1%}, more goals than before {g['share_after_more_goals_than_before']:.1%}.",
          f"- Distribution of goals before (5 = five or more): {g['distribution_before']}; after: {g['distribution_after']}.",
          "", "The state before a tactic is the focused view (only the goals of the current bullet or nested block), so "
          "the small share of several-goal states does not mean that proofs rarely hold several goals.", "",
          "## Transitions between consecutive tactic steps", "",
          "| transition | steps |", "|---|---|"] + [f"| {k} | {v} |" for k, v in S["transitions"].items()]
    for key, title in (("kinds", "All moves"), ("consecutive_only", "Moves between consecutive tactic steps only")):
        L += ["", f"## {title}", "",
              "| kind | moves | share of moves | switch rate [95% CI] | share of switches [CI] | proofs with such a switch "
              "[CI] | detour share [CI] | rho_wp all three [CI] | rho_wp cosine [CI] | classifier rho_wp all three | "
              "calibrated all three [CI] |", "|---|---|---|---|---|---|---|---|---|---|---|"]
        for r in S[key]:
            L.append(f"| {r['name']} | {r['moves']} | {r['share_of_moves']:.1%} | {r['switch_rate']:.3f} "
                     f"{_ci(r['switch_rate_ci'])} | {r['share_of_switches']:.1%} {_ci(r['share_of_switches_ci'], True)} | "
                     f"{r['proofs_with_a_switch']:.1%} {_ci(r['proofs_with_a_switch_ci'], True)} | "
                     f"{r['detour_share']:.1%} {_ci(r['detour_share_ci'], True)} | {r['rho_wp_all3']:.3f} "
                     f"{_ci(r['rho_wp_all3_ci'])} | {r['rho_wp_headline']:.3f} {_ci(r['rho_wp_headline_ci'])} | "
                     f"{r.get('classifier_rho_wp_all3', float('nan')):.3f} | "
                     f"{r.get('calibrated_all3', float('nan')):.3f} {_ci(r.get('calibrated_all3_ci'))} |")
    L += ["", f"Gapped moves (labelled steps not consecutive in the proof): {S['gapped_share']:.1%} of moves.", "",
          "## Most frequent tactics at the first step of each kind of move", ""]
    for k, rows in S["top_tactics"].items():
        L.append(f"- {k}: " + ", ".join(f"{r['tactic']} ({r['moves']}, switch {r['switch_rate']:.2f})" for r in rows))
    L += ["", "## Rule", "", __doc__.split("**Transition rule**")[1].split("**Measures")[0].strip(), ""]
    return "\n".join(L)


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.ndarray):
        return o.tolist()
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    return o


def _write(S: dict, out: Path, figures, log=print) -> None:
    S = _jsonable(S)
    (out / "summary.json").write_text(json.dumps(S, indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    flat = []
    for key in ("kinds", "consecutive_only"):
        for r in S[key]:
            row = {"set": key}
            for c, v in r.items():
                if isinstance(v, list):
                    row[f"{c}_lo"], row[f"{c}_hi"] = (v + [None, None])[:2]
                else:
                    row[c] = v
            flat.append(row)
    pd.DataFrame(flat).to_csv(out / "kinds.csv", index=False)
    g = S["goal_counts"]
    pd.DataFrame([{"goals": k, "before": g["distribution_before"].get(k, 0), "after": g["distribution_after"].get(k, 0)}
                  for k in sorted(set(g["distribution_before"]) | set(g["distribution_after"]))]).to_csv(
        out / "goal_counts.csv", index=False)
    try:
        draw(S, out, figures)
    except Exception as e:  # pragma: no cover - a figure problem must not lose the numbers
        log(f"figure failed: {e!r}")
    for h in S["headline"]:
        log(h)


def draw(S: dict, out: Path, figures) -> None:
    import matplotlib.pyplot as plt

    from . import style

    order = ["same", "split", "close", "jump"]
    rows = {r["kind"]: r for r in S["kinds"]}
    lab = ["same\ngoal", "split", "goal\nclosed", "other\ngoal"]
    x = np.arange(len(order))
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.05), layout="constrained")
        ax = axes[0]
        sm = [rows[k]["share_of_moves"] for k in order]
        ss = [rows[k]["share_of_switches"] for k in order]
        ax.bar(x - 0.2, sm, 0.4, color=style.COLORS["gray"], label="moves")
        ax.bar(x + 0.2, ss, 0.4, color=style.HERO, label="switches", hatch="///", edgecolor="white", lw=0)
        ax.set_xticks(x, lab)
        ax.set_ylabel("share")
        ax.legend(frameon=False, loc="upper right", handlelength=1.2)
        ax = axes[1]
        for k, kk in enumerate(order):
            r = rows[kk]
            c, mk = style.ROLE["result"] if kk != "same" else style.ROLE["baseline"]
            ax.errorbar(k, r["switch_rate"], yerr=[[r["switch_rate"] - r["switch_rate_ci"][0]],
                                                   [r["switch_rate_ci"][1] - r["switch_rate"]]],
                        fmt=mk, color=c, ms=5, capsize=2)
        ax.axhline(rows["all"]["switch_rate"], **style.REFERENCE_LINE)
        ax.set_xticks(x, lab)
        ax.set_ylabel("switch rate")
        ax.set_xlim(-0.5, len(order) - 0.5)
        ax = axes[2]
        for k, kk in enumerate(order):
            r = rows[kk]
            c, mk = style.ROLE["result"] if kk != "same" else style.ROLE["baseline"]
            v, ci = r["rho_wp_all3"], r["rho_wp_all3_ci"]
            ax.errorbar(k - 0.12, v, yerr=[[v - ci[0]], [ci[1] - v]], fmt=mk, color=c, ms=5, capsize=2)
            if "classifier_rho_wp_all3" in r and r["classifier_rho_wp_all3_ci"]:
                v2, c2 = r["classifier_rho_wp_all3"], r["classifier_rho_wp_all3_ci"]
                cc, mm = style.ROLE["control"]
                ax.errorbar(k + 0.12, v2, yerr=[[v2 - c2[0]], [c2[1] - v2]], fmt=mm, color=cc, ms=4, capsize=2,
                            mfc="white")
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(x, lab)
        ax.set_ylabel(r"$\rho_{\mathrm{wp}}$")
        ax.set_xlim(-0.5, len(order) - 0.5)
        from matplotlib.lines import Line2D
        ax.legend([Line2D([], [], marker="o", color=style.HERO, ls=""),
                   Line2D([], [], marker="D", color=style.COLORS["gray_dark"], mfc="white", ls="")],
                  ["judges", "goal-only"], frameon=False, loc="upper left", handletextpad=0.2, borderaxespad=0.1)
        style.panel_labels(axes, xs=[-0.22, -0.26, -0.24])
    style.save(fig, out / "goal_focus")
    style.check(fig, out / "goal_focus")
    if figures:
        style.save(fig, Path(figures) / "fig_goal_focus", png=False)
    plt.close(fig)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="also write fig_goal_focus.pdf here ('' to skip)")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--skip-classifier", action="store_true")
    ap.add_argument("--redraw", action="store_true", help="only redraw the figure from --out/summary.json")
    a = ap.parse_args(argv)
    if a.redraw:
        draw(json.loads((Path(a.out) / "summary.json").read_text()), Path(a.out), a.figures or None)
        return 0
    run(a.labels, a.steps, a.out, a.figures or None, n_boot=a.n_boot, seed=a.seed, classifier=not a.skip_classifier)
    return 0


if __name__ == "__main__":
    sys.exit(main())
