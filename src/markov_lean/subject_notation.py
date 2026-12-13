"""Subject or notation: what changes in the goal when the judges switch between two analysis areas?

A review asked whether the Mathematics Subject Classification (MSC) codes mix Mathlib's *idiom* with the
*subject*: the same real-analysis fact can be written with limits along filters (``Tendsto f atTop (𝓝 0)``),
with measures and integrals, with norms and distances, or with open sets and continuity, and a judge may
give each way of writing a different MSC code (26 real functions, 28 measure and integration, 46 functional
analysis, 54 general topology...).  This module measures that on the pilot proofs with no new judge calls.

For the goal a step acts on (the first goal of ``state_before``) it reads, with no model:

* **vocabulary families** (the notation axis): four families of Mathlib vocabulary for analysis,
  ``filter`` (``Filter.*``, ``𝓝``, ``∀ᶠ``, ``atTop``, ``Asymptotics.*``), ``measure`` (``MeasureTheory.*``,
  ``∫``, ``∀ᵐ``, ``volume``), ``norm`` (``‖·‖``, ``dist``, ``Metric.*``, normed-space classes) and ``topology``
  (``Continuous``, ``IsOpen``, ``closure``...), found from the Mathlib file (namespace and folder) that
  defines each constant in the goal, as in :mod:`markov_lean.goal_constants`;
* **number systems** (part of the subject axis): which of ℕ, ℤ, ℚ, ℝ, ℝ≥0, ℝ≥0∞, EReal, ℂ the target
  is written over (written in it, or in the declared type of a local it mentions);
* **object area** (the subject axis): the goal-constants area (majority MSC area of the goal's Mathlib
  constants, :mod:`markov_lean.goal_constants`) computed after the four vocabulary families and the
  number-system constants are taken out.  It is what the goal is about once the vocabulary is stripped.

A *move* is a pair of consecutive steps that both carry a consensus label (the two judges agree); an
*analysis move* has both labels in ``ANALYSIS`` (26, 28, 30, 40, 46, 54, 60); an analysis *switch* changes
the label.  Two goals are *about the same objects* when the Jaccard similarity of their identifier sets (local
names and Mathlib constants, analysis vocabulary and number systems left out) is at least ``SAME_OBJECTS``.
Each analysis move gets one class:

* ``subject``: the number systems differ, or both goals have an object area and the two differ;
* ``notation``: not ``subject``; the vocabulary families differ and the goals are about the same objects;
* ``no_change``: not ``subject``; the vocabulary families are the same and the goals are about the same
  objects (``same_text`` marks the moves whose target text did not change at all);
* ``new_goal``: not ``subject``; the goals are about different objects, with no difference in number system
  or object area (often a side goal with no area-bearing constant).

Shares are compared between analysis switches and analysis stays (moves that keep the label), with
intervals from a bootstrap over proofs.  ``carry`` relabels each notation-only switch as a stay (the
second step keeps the first step's area, carried forward while the next moves are also notation-only) and
recomputes the paper's within-proof matched ratio (``goal_constants.Matcher``) on those labels.

    python -m markov_lean.subject_notation --steps data/pilot3/sample_steps.parquet \\
        --labels data/pilot3/judge_labels.parquet --out results/subject-notation

Caveat: the families are read from written constants, so a change of vocabulary is a change of what the goal
*says*; whether a mathematician would call it the same subject is a judgement this cannot make.  The tags are
mechanical and the spot-check sample (``examples.csv``) is there to be read.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
ANALYSIS = ("26", "28", "30", "40", "46", "54", "60")
BROAD = ANALYSIS + ("31", "32", "33", "34", "35", "37", "39", "41", "42", "43", "44", "45", "47", "49")
FAMILIES = ("filter", "measure", "norm", "topology")
CLASSES = ("subject", "notation", "new_goal", "no_change")
SAME_OBJECTS = 0.5     # identifier Jaccard at or above which two goals count as about the same objects

# number systems: printed forms, longest first
CARRIERS = {"ℝ≥0∞": "ENNReal", "ℝ≥0": "NNReal", "EReal": "EReal", "ℝ": "Real", "ℂ": "Complex", "ℚ": "Rat",
            "ℤ": "Int", "ℕ": "Nat"}
_CARRIER_RE = re.compile("|".join(re.escape(k) for k in sorted(CARRIERS, key=len, reverse=True)))
_COARSE = {"NNReal": "Real", "ENNReal": "Real", "EReal": "Real"}
_CARRIER_CONSTS = {"Real", "Complex", "Rat", "Int", "Nat", "NNReal", "ENNReal", "EReal"}

# vocabulary families: by name prefix first, then by the folder of the defining Mathlib file
_NAME_FAMILY = (
    ("Filter.", "filter"), ("Asymptotics.", "filter"), ("nhds", "filter"), ("nhdsWithin", "filter"),
    ("uniformity", "filter"),
    ("MeasureTheory.", "measure"),
    ("Norm.", "norm"), ("NNNorm.", "norm"), ("ENorm.", "norm"), ("Dist.", "norm"), ("EDist.", "norm"),
    ("Metric.", "norm"), ("EMetric.", "norm"),
    ("TopologicalSpace.", "topology"), ("Continuous", "topology"), ("ContinuousOn", "topology"),
    ("ContinuousAt", "topology"), ("ContinuousWithinAt", "topology"), ("IsOpen", "topology"),
    ("IsClosed", "topology"), ("IsCompact", "topology"), ("closure", "topology"), ("interior", "topology"),
    ("frontier", "topology"),
)
_FOLDER_FAMILY = (
    ("Order/Filter/", "filter"), ("Analysis/Asymptotics/", "filter"),
    ("MeasureTheory/", "measure"),
    ("Analysis/Normed/", "norm"), ("Analysis/NormedSpace/", "norm"), ("Topology/MetricSpace/", "norm"),
    ("Topology/EMetricSpace/", "norm"),
    # topological algebra and the instances on ℝ, ℂ... carry objects (groups, linear maps), not idiom
    ("Topology/Algebra/", None), ("Topology/Instances/", None), ("Topology/", "topology"),
)


def name_family(name: str, files: list[str]) -> str | None:
    """Vocabulary family of one Mathlib constant (``None``: not analysis vocabulary)."""
    for pre, fam in _NAME_FAMILY:
        if name == pre.rstrip(".") or (pre.endswith(".") and name.startswith(pre)):
            return fam
    for f in files:
        rel = f.split("Mathlib/", 1)[-1]
        for pre, fam in _FOLDER_FAMILY:
            if rel.startswith(pre):
                return fam
        break
    return None


def main_goal(state: str) -> str:
    """The goal a step acts on: the first goal block of a pretty-printed state (hypotheses and target)."""
    from .goal_focus import goal_blocks

    b = goal_blocks(state)
    return b[0] if b else (state or "")


_DECL_LINE = re.compile(r"^([^\W\d][\w'₀-₉✝]*(?:\s+[^\W\d][\w'₀-₉✝]*)*)\s+:\s(.*)$")


def _decls(goal: str) -> list[tuple[list[str], str]]:
    """``(names, type)`` of the hypothesis lines of one goal block (continuation lines joined)."""
    out: list[tuple[list[str], str]] = []
    for line in goal.split("\n"):
        if line.startswith("⊢"):
            break
        m = _DECL_LINE.match(line)
        if m and not line.startswith(" "):
            out.append((m.group(1).split(), m.group(2)))
        elif out and line.startswith(" "):
            out[-1] = (out[-1][0], out[-1][1] + " " + line.strip())
    return out


_WORD = re.compile(r"[^\W\d][\w'₀-₉✝]*")
_SKIP = frozenset("fun let have show from in if then else match with do by at Type Sort Prop this".split()) | set(CARRIERS.values())


def jaccard(a: str, b: str) -> float:
    x, y = set(str(a or "").split()), set(str(b or "").split())
    return 1.0 if not x and not y else len(x & y) / len(x | y)


def tag_state(state: str, proof_id: str, lab, *, target_only: bool = True, max_chars: int = 20000) -> dict:
    """Vocabulary families, number systems and object area of the main goal of one state."""
    from .goal_constants import constants, split_state, theorem_namespaces
    from .goal_focus import target

    st = (state or "")[:max_chars]
    goal = main_goal(st)
    _, _, local = split_state(st)
    text = target(goal) if target_only else goal
    text = text.lstrip("⊢ ")
    fams: set[str] = set()
    objs: dict[str, str] = {}
    ns = theorem_namespaces(proof_id)
    idents = set()
    for w in set(_WORD.findall(text)) - _SKIP:
        c, _, _ = lab.resolve(w, ns)
        if c and name_family(c, lab.files.get(c, [])):
            continue        # analysis vocabulary is the notation axis, not an object
        idents.add(w)
    for c, _, t in constants(text, local, lab, ns):
        files = lab.files.get(c)
        if not files:
            continue
        fam = name_family(c, files)
        if fam:
            fams.add(fam)
            continue
        if c in _CARRIER_CONSTS:
            continue
        a = lab.name_area(c)
        if a:
            objs.setdefault(c, a)
    found = {CARRIERS[m.group(0)] for m in _CARRIER_RE.finditer(text)}
    if target_only:
        # a target is over the number systems of the locals it mentions (``x : ℝ`` declared above it)
        words = set(re.findall(r"[^\W\d][\w'₀-₉✝]*", text))
        for names, typ in _decls(goal):
            if words & set(names):
                found |= {CARRIERS[m.group(0)] for m in _CARRIER_RE.finditer(typ)}
    carriers = sorted(found)
    return {"families": "|".join(sorted(fams)), "carriers": "|".join(carriers), "objects": objs,
            "idents": " ".join(sorted(idents)), "target": text.strip()}


def object_areas(objs: list[dict]) -> list[str | None]:
    """Majority area of each goal's object constants, ties to the area of the rarest constant (as in
    ``goal_constants.label_steps``)."""
    from .goal_constants import label_steps

    consts = [[(c, a, "") for c, a in o.items()] for o in objs]
    labels, _ = label_steps(consts)
    return labels


def classify(fa: str, fb: str, ca: str, cb: str, oa, ob, same_objects: bool) -> str:
    """Class of one move from the two goals' tags (see the module docstring)."""
    oa = oa if isinstance(oa, str) and oa else None
    ob = ob if isinstance(ob, str) and ob else None
    fa, fb, ca, cb = (str(v) if isinstance(v, str) else "" for v in (fa, fb, ca, cb))
    if ca != cb or (oa is not None and ob is not None and oa != ob):
        return "subject"
    if fa != fb:
        return "notation" if same_objects else "new_goal"
    return "no_change" if same_objects else "new_goal"


# --------------------------------------------------------------------------- estimates


def _boot_shares(df: pd.DataFrame, col: str, levels, W: np.ndarray, gid: np.ndarray, P: int) -> dict:
    """Share of each level of ``col`` among the rows of ``df``, with a proof bootstrap (``W``: (B, P))."""
    out = {}
    n = np.bincount(gid, minlength=P).astype(float)
    tot_b = W @ n
    for lv in levels:
        k = np.bincount(gid, weights=(df[col].to_numpy() == lv).astype(float), minlength=P)
        b = (W @ k) / np.where(tot_b > 0, tot_b, np.nan)
        out[lv] = {"n": int(k.sum()), "share": float(k.sum() / max(n.sum(), 1)), "ci": _q(b)}
    return out


def _q(b) -> list[float]:
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))] if len(b) else [float("nan")] * 2


def contrast(mv: pd.DataFrame, flag: np.ndarray, *, n_boot: int, seed: int) -> dict:
    """Share of ``flag`` among switches and among stays of ``mv``, their difference and ratio (lift), and
    the switch rate given ``flag`` against given not ``flag``; proof bootstrap."""
    from .context_free import proof_bootstrap

    ids, gid = np.unique(mv["proof_id"].to_numpy(str), return_inverse=True)
    P = len(ids)
    W = proof_bootstrap(P, n_boot, seed)
    sw = mv["switch"].to_numpy(bool)
    f = np.asarray(flag, bool)

    def agg(mask):
        return np.bincount(gid, weights=mask.astype(float), minlength=P)

    n_sw, n_st = agg(sw), agg(~sw)
    k_sw, k_st = agg(sw & f), agg(~sw & f)
    n_f, n_nf = agg(f), agg(~f)
    with np.errstate(invalid="ignore", divide="ignore"):
        bs = (W @ k_sw) / (W @ n_sw)
        bt = (W @ k_st) / (W @ n_st)
        rf = (W @ k_sw) / (W @ n_f)
        rn = (W @ (n_sw - k_sw)) / (W @ n_nf)
    s_sw, s_st = k_sw.sum() / max(n_sw.sum(), 1), k_st.sum() / max(n_st.sum(), 1)
    r_f, r_n = k_sw.sum() / max(n_f.sum(), 1), (n_sw - k_sw).sum() / max(n_nf.sum(), 1)
    return {"switches": int(n_sw.sum()), "stays": int(n_st.sum()), "proofs": int(P),
            "share_switches": float(s_sw), "share_switches_ci": _q(bs),
            "share_stays": float(s_st), "share_stays_ci": _q(bt),
            "difference": float(s_sw - s_st), "difference_ci": _q(bs - bt),
            "lift": float(s_sw / s_st) if s_st > 0 else float("nan"), "lift_ci": _q(bs / bt),
            "switch_rate_given": float(r_f), "switch_rate_given_ci": _q(rf),
            "switch_rate_given_not": float(r_n), "switch_rate_given_not_ci": _q(rn),
            "rate_ratio": float(r_f / r_n) if r_n > 0 else float("nan"), "rate_ratio_ci": _q(rf / rn)}


def carry_labels(st: pd.DataFrame, area: str, drop: pd.DataFrame) -> np.ndarray:
    """Labels with each move in ``drop`` (``proof_id``, ``step`` of its first step) turned into a stay: the
    second step takes the (possibly already carried) area of the first."""
    y = st[area].to_numpy(object).copy()
    pos = {k: i for i, k in enumerate(zip(st["proof_id"].to_numpy(str), st["step"].to_numpy()))}
    for pid, s in sorted(zip(drop["proof_id"].astype(str), drop["step"].astype(int)), key=lambda r: (r[0], r[1])):
        i, j = pos.get((pid, s)), pos.get((pid, s + 1))
        if i is not None and j is not None and y[i] is not None:
            y[j] = y[i]
    return y


# --------------------------------------------------------------------------- run


def run(steps: str | Path, labels: str | Path, out: str | Path, *, decls=None, n_boot: int = 2000,
        n_boot_ratio: int = 1000, seed: int = 0, skip_ratio: bool = False, n_random: int = 20,
        log=print) -> dict:
    from .bridges import build_moves, judge_areas, read_table
    from .goal_constants import DEFAULT_DECLS, Labeller, Matcher, _key, load_index
    from .switches import KEY

    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = _key(pd.read_parquet(steps, columns=["proof_id", "step", "file_path", "tactic", "state_before"]))
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    a, used = judge_areas(read_table(labels))
    a = _key(a)
    st = st.merge(a.rename(columns={"area": "consensus"}), on=KEY, how="left")
    st["consensus"] = st["consensus"].where(st["consensus"].notna(), None)
    mv = build_moves(st, a, "consensus")
    S: dict = {"inputs": {"steps": str(steps), "labels": str(labels), "judges": used},
               "analysis_codes": list(ANALYSIS), "families": list(FAMILIES), "n_boot": n_boot,
               "moves": int(len(mv)), "switches": int(mv["switch"].sum())}
    log(f"{len(st)} steps, {len(mv)} moves, {int(mv.switch.sum())} switches")

    # tags for every step in a move (target only, and full main goal)
    lab = Labeller(load_index(decls or DEFAULT_DECLS))
    need = pd.concat([mv[KEY], mv[KEY].assign(step=mv["step"] + 1)]).drop_duplicates()
    need = need.merge(st[KEY + ["state_before"]], on=KEY)
    tags = {}
    for scope, tonly in (("target", True), ("goal", False)):
        rows = [tag_state(s, p, lab, target_only=tonly) for p, s in zip(need["proof_id"], need["state_before"])]
        T = pd.DataFrame(rows)
        T["object_area"] = object_areas(list(T["objects"]))
        T = pd.concat([need[KEY].reset_index(drop=True), T.drop(columns=["objects"])], axis=1)
        tags[scope] = T
        log(f"  tagged {len(T)} goals ({scope}), {time.time() - t0:.0f}s")

    def attach(m: pd.DataFrame, T: pd.DataFrame, thr: float = SAME_OBJECTS, carriers: str = "all") -> pd.DataFrame:
        cols = ["families", "carriers", "object_area", "idents", "target"]
        A_ = T[KEY + cols].rename(columns={c: c + "_a" for c in cols})
        B_ = T[KEY + cols].assign(step=T["step"] - 1).rename(columns={c: c + "_b" for c in cols})
        m = m.merge(A_, on=KEY, how="left").merge(B_, on=KEY, how="left")
        m["objects_jaccard"] = [jaccard(x, y) for x, y in zip(m.idents_a, m.idents_b)]
        if carriers != "all":       # robustness: extended reals count as ℝ, or number systems are ignored
            for side in ("a", "b"):
                m["carriers_" + side] = ["" if carriers == "ignore" else "|".join(sorted(
                    {_COARSE.get(x, x) for x in str(v).split("|") if x})) for v in m["carriers_" + side]]
        m["cls"] = [classify(*r, j >= thr) for r, j in zip(zip(m.families_a, m.families_b, m.carriers_a, m.carriers_b,
                                                              m.object_area_a, m.object_area_b), m.objects_jaccard)]
        m["same_text"] = m["target_a"] == m["target_b"]
        m["family_changed"] = m["families_a"] != m["families_b"]
        m["carrier_changed"] = m["carriers_a"] != m["carriers_b"]
        return m

    res = {}
    variants = [("analysis/target", "target", ANALYSIS, SAME_OBJECTS), ("analysis/goal", "goal", ANALYSIS, SAME_OBJECTS),
                ("broad/target", "target", BROAD, SAME_OBJECTS), ("analysis/target, same objects at 0.3", "target",
                                                                   ANALYSIS, 0.3),
                ("analysis/target, same objects at 0.7", "target", ANALYSIS, 0.7),
                ("analysis/target, extended reals count as ℝ", "target", ANALYSIS, SAME_OBJECTS, "coarse"),
                ("analysis/target, number systems ignored", "target", ANALYSIS, SAME_OBJECTS, "ignore")]
    for key, scope, codes, thr, *car in variants:
        m = attach(mv, tags[scope], thr, *car)
        an = m[m.from_area.isin(codes) & m.to_area.isin(codes)].reset_index(drop=True)
        main = key == "analysis/target"
        r: dict = {"moves": int(len(an)), "switches": int(an.switch.sum()), "proofs": int(an.proof_id.nunique()),
                   "switch_share_of_all_switches": float(an.switch.sum() / max(mv.switch.sum(), 1))}
        for c in CLASSES:
            r[c] = contrast(an, an["cls"].eq(c).to_numpy(), n_boot=n_boot if main else min(n_boot, 500), seed=seed)
        if main:
            oa_ch = [isinstance(x, str) and isinstance(y, str) and x != "" and y != "" and x != y
                     for x, y in zip(an.object_area_a, an.object_area_b)]
            r["subject, object area changed"] = contrast(an, np.asarray(oa_ch, bool) & an.cls.eq("subject").to_numpy(),
                                                         n_boot=n_boot, seed=seed)
            r["subject, number system only"] = contrast(an, ~np.asarray(oa_ch, bool) & an.cls.eq("subject").to_numpy(),
                                                        n_boot=n_boot, seed=seed)
            r["no_change, same text"] = contrast(an, (an["cls"].eq("no_change") & an["same_text"]).to_numpy(),
                                                 n_boot=n_boot, seed=seed)
            for flag in ("same_text", "family_changed", "carrier_changed"):
                r[flag] = contrast(an, an[flag].to_numpy(bool), n_boot=n_boot, seed=seed)
            for fam in FAMILIES:
                ch = (an.families_a.str.split("|").map(lambda s: fam in s)
                      != an.families_b.str.split("|").map(lambda s: fam in s))
                r[f"family_changed:{fam}"] = contrast(an, ch.to_numpy(bool), n_boot=n_boot, seed=seed)
            # by area pair (switches only, unordered pair, 30+ switches)
            from .context_free import proof_bootstrap

            sw = an[an.switch].copy()
            sw["pair"] = [" & ".join(sorted((x, y))) for x, y in zip(sw.from_area, sw.to_area)]
            pairs = {}
            for p, g in sw.groupby("pair"):
                if len(g) >= 30:
                    ids, gid = np.unique(g.proof_id.to_numpy(str), return_inverse=True)
                    W = proof_bootstrap(len(ids), n_boot, seed)
                    pairs[p] = {"switches": int(len(g)), **_boot_shares(g, "cls", CLASSES, W, gid, len(ids))}
            r["pairs"] = dict(sorted(pairs.items(), key=lambda kv: -kv[1]["switches"]))
            # moves whose target text is unchanged: did the hypotheses of the main goal change?
            sb = st.set_index(KEY)["state_before"]
            same = an[an.same_text]
            ga = [main_goal(sb.get((p_, s_), "")) for p_, s_ in zip(same.proof_id, same.step)]
            gb = [main_goal(sb.get((p_, s_ + 1), "")) for p_, s_ in zip(same.proof_id, same.step)]
            hyp = pd.Series([x != y for x, y in zip(ga, gb)], index=same.index)
            r["same_text_hypotheses_changed"] = {
                "switches": float(hyp[same.switch].mean()), "stays": float(hyp[~same.switch].mean()),
                "first_tactic_switches": {k: int(v) for k, v in same[same.switch].tactic.astype(str).str.split().str[0]
                                          .value_counts().head(5).items()}}
            an.drop(columns=["tactic", "premises"], errors="ignore").to_parquet(out / "analysis_moves.parquet", index=False)
            main_moves = an
        res[key] = r
        log(f"  {key}: {r['notation']['share_switches']:.3f} notation-only switches")
    S["results"] = res

    # spot-check sample: 10 switches per class, fixed seed
    ex = pd.concat([g.sample(min(len(g), 10), random_state=seed)
                    for _, g in main_moves[main_moves.switch].groupby("cls")])
    ex[["proof_id", "step", "from_area", "to_area", "cls", "families_a", "families_b", "carriers_a", "carriers_b",
        "object_area_a", "object_area_b", "objects_jaccard", "target_a", "target_b"]].to_csv(out / "examples.csv", index=False)

    # matched ratio with notation-only switches carried as stays
    if not skip_ratio:
        MT = Matcher(st, n_boot=n_boot_ratio, log=log)
        y0 = st["consensus"].to_numpy(object)
        S["matched"] = {"consensus": MT.ratio(y0, name="consensus")}
        sets = {"carry notation-only": main_moves[main_moves.switch & main_moves.cls.eq("notation")],
                "carry notation-only and no visible change": main_moves[main_moves.switch
                                                                        & main_moves.cls.isin(["notation", "no_change"])],
                "carry all but subject changes": main_moves[main_moves.switch & ~main_moves.cls.eq("subject")],
                "carry all analysis switches": main_moves[main_moves.switch]}
        for k, d in sets.items():
            y = carry_labels(st, "consensus", d)
            r = MT.ratio(y, name=k)
            r["calibrated_vs_consensus"] = MT.calibrated(k, "consensus")
            r["moves_carried"] = int(len(d))
            ys = pd.Series(y, dtype=object)
            mm = build_moves(st, pd.DataFrame({"proof_id": st.proof_id, "step": st.step, "area": ys})[ys.notna()],
                             "carried")
            r["switch_rate_per_move"] = float(mm["switch"].mean())
            S["matched"][k] = r
            log(f"  {k}: rho {r.get('ratio_wp')}")
        # control: carrying the same number of analysis switches drawn at random lowers the ratio too, since a
        # carried label removes an adjacent switch; this is the drop to compare the notation-only row with
        rng = np.random.default_rng(seed)
        sw_all = main_moves[main_moves.switch]
        k = int(len(sets["carry notation-only"]))
        draws = []
        for _ in range(n_random):
            d = sw_all.iloc[rng.choice(len(sw_all), k, replace=False)]
            draws.append(MT.ratio(carry_labels(st, "consensus", d), n_boot=0)["ratio_wp"])
        S["matched"]["random control"] = {"moves_carried": k, "draws": n_random, "ratio_wp": float(np.mean(draws)),
                                          "ratio_wp_range": [float(np.min(draws)), float(np.max(draws))],
                                          "over_consensus": float(np.mean(draws) / S["matched"]["consensus"]["ratio_wp"])}
        S["consensus_switch_rate_per_move"] = float(mv["switch"].mean())
    S["seconds"] = round(time.time() - t0)
    (out / "summary.json").write_text(json.dumps(S, indent=1, default=float))
    (out / "REPORT.md").write_text(report(S))
    figure(S, out)
    return S


# --------------------------------------------------------------------------- report


def _p(x, d=1) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{100 * x:.{d}f}%"


def _pci(r: dict, k: str, d=1) -> str:
    lo, hi = r[k + "_ci"]
    return f"{_p(r[k], d)} [{_p(lo, d)}, {_p(hi, d)}]"


def _f(x, d=3) -> str:
    return "–" if x is None or not np.isfinite(x) else f"{x:.{d}f}"


def _fci(r: dict, k: str, d=3) -> str:
    lo, hi = r[k + "_ci"]
    return f"{_f(r[k], d)} [{_f(lo, d)}, {_f(hi, d)}]"


def report(S: dict) -> str:
    R = S["results"]
    m = R["analysis/target"]
    L = ["# Subject or notation at switches between analysis areas", "",
         "Made by `python -m markov_lean.subject_notation` from the pilot steps and the two-judge consensus labels; "
         "no language model is called. A *move* is a pair of consecutive consensus-labelled steps; an *analysis move* "
         f"has both labels in MSC {', '.join(S['analysis_codes'])}; a *switch* changes the label. For each goal (the "
         "target of the first goal), the vocabulary families (filter, measure, norm or metric, topology), the number "
         "systems and the object area (the goal-constants area once vocabulary and number-system constants are taken "
         "out) are read from the Mathlib constants it mentions; two goals are about the same objects when their identifier "
         "sets (locals and constants, vocabulary and number systems left out) have Jaccard similarity of at least 0.5. "
         "Classes: *subject* (number systems differ, or both object areas exist and differ), *notation* (otherwise, "
         "vocabulary families differ over the same objects), *no_change* (same vocabulary, same objects), *new_goal* "
         "(different objects with no difference in number system or object area). "
         "Intervals: 95% bootstrap over proofs.", "",
         f"Analysis moves: {m['moves']} ({m['switches']} switches, {m['proofs']} proofs); analysis switches are "
         f"{_p(m['switch_share_of_all_switches'])} of all {S['switches']} consensus switches.", "",
         "## Class shares (target of the main goal)", "",
         "| class | share of analysis switches | share of analysis stays | difference | switch rate given class |",
         "|---|---|---|---|---|"]
    for c in CLASSES:
        r = m[c]
        L.append(f"| {c} | {_pci(r, 'share_switches')} | {_pci(r, 'share_stays')} | {_pci(r, 'difference')} | "
                 f"{_pci(r, 'switch_rate_given')} |")
    L += ["", "Single tags:", "", "| tag | share of switches | share of stays | lift |", "|---|---|---|---|"]
    for t in ["subject, object area changed", "subject, number system only", "no_change, same text", "same_text", "family_changed", "carrier_changed"] + [f"family_changed:{f}" for f in FAMILIES]:
        r = m[t]
        L.append(f"| {t} | {_pci(r, 'share_switches')} | {_pci(r, 'share_stays')} | {_fci(r, 'lift', 2)} |")
    h = m.get("same_text_hypotheses_changed")
    if h:
        L += ["", f"Moves with an unchanged target: the main goal's hypotheses changed in {_p(h['switches'])} of the "
              f"switches and {_p(h['stays'])} of the stays; most common first tactics at such switches: "
              + ", ".join(f"`{k}` {v}" for k, v in h["first_tactic_switches"].items()) + "."]
    L += ["", "## Robustness", "", "| scope | moves | switches | " + " | ".join(CLASSES) + " |",
          "|---|---|---|---|---|---|---|"]
    for k, r in R.items():
        L.append(f"| {k} | {r['moves']} | {r['switches']} | " + " | ".join(_pci(r[c], 'share_switches') for c in CLASSES)
                 + " |")
    L += ["", "`analysis/goal` reads the whole main goal (hypotheses and target); `broad/target` adds MSC 31-49; "
          "the next two rows move the same-objects threshold; the last two treat ℝ≥0, ℝ≥0∞ and EReal as ℝ, or "
          "drop number systems from the subject axis.", "",
          "## By area pair (analysis/target, pairs with 30+ switches)", "",
          "| pair | switches | " + " | ".join(CLASSES) + " |", "|---|---|" + "---|" * len(CLASSES)]
    for p, r in m["pairs"].items():
        L.append(f"| {p} | {r['switches']} | " + " | ".join(
            f"{_p(r[c]['share'], 0)} [{_p(r[c]['ci'][0], 0)}, {_p(r[c]['ci'][1], 0)}]" for c in CLASSES) + " |")
    if "matched" in S:
        L += ["", "## Within-proof matched ratio with switches carried as stays", "",
              f"Consensus switch rate per move: {_p(S['consensus_switch_rate_per_move'], 2)}.", "",
              "| labels | moves carried | switch rate per move | ratio, all three measures [95% CI] | over consensus |",
              "|---|---|---|---|---|"]
        for k, r in S["matched"].items():
            if k == "random control":
                lo, hi = r["ratio_wp_range"]
                L.append(f"| random control: {r['moves_carried']} analysis switches drawn at random, mean of "
                         f"{r['draws']} draws | {r['moves_carried']} | – | {_f(r['ratio_wp'])} (range {_f(lo)} to "
                         f"{_f(hi)}) | {_f(r['over_consensus'])} |")
                continue
            cal = r.get("calibrated_vs_consensus")
            L.append(f"| {k} | {r.get('moves_carried', 0)} | {_p(r.get('switch_rate_per_move', float('nan')), 2)} | "
                     f"{_fci(r, 'ratio_wp')} | " + (f"{_f(cal['ratio'])} [{_f(cal['ratio_ci'][0])}, "
                                                    f"{_f(cal['ratio_ci'][1])}]" if cal else "–") + " |")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- figure

LABELS = {"subject": "subject changed", "notation": "notation only", "new_goal": "new goal, same tags",
          "no_change": "no visible change"}


def figure(S: dict, out: str | Path, figures: str | Path | None = None, n_pairs: int = 8) -> list[Path]:
    """A: share of each class among analysis switches and stays; B: subject and notation-only shares by area
    pair (the ``n_pairs`` pairs with most switches).  Drawn with :mod:`markov_lean.style`."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import style

    m = S["results"]["analysis/target"]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.5), layout="constrained",
                                 gridspec_kw={"width_ratios": [1, 1.15]})
        ax = axes[0]
        y = np.arange(len(CLASSES))[::-1]
        for k, (key, role, lab) in enumerate((("share_switches", "result", "switches"),
                                              ("share_stays", "baseline", "stays"))):
            c, mk = style.ROLE[role]
            v = np.array([m[c_][key] for c_ in CLASSES]) * 100
            ci = np.array([m[c_][key + "_ci"] for c_ in CLASSES]) * 100
            yy = y + (0.15 if k == 0 else -0.15)
            ax.errorbar(v, yy, xerr=[v - ci[:, 0], ci[:, 1] - v], fmt=mk, color=c, ms=4.5, capsize=2, lw=1,
                        label=f"analysis {lab}")
        ax.set_yticks(y, [LABELS[c_] for c_ in CLASSES])
        ax.set_xlabel("share of moves (%)")
        ax.set_xlim(0, 85)
        ax.legend(frameon=False, loc="upper right", handletextpad=0.3, borderaxespad=0.1)
        ax = axes[1]
        pairs = list(m["pairs"].items())[:n_pairs]
        y = np.arange(len(pairs))[::-1]
        for k, (cls, role) in enumerate((("subject", "result"), ("notation", "baseline"))):
            c, mk = style.ROLE[role]
            v = np.array([r[cls]["share"] for _, r in pairs]) * 100
            ci = np.array([r[cls]["ci"] for _, r in pairs]) * 100
            yy = y + (0.15 if k == 0 else -0.15)
            ax.errorbar(v, yy, xerr=[v - ci[:, 0], ci[:, 1] - v], fmt=mk, color=c, ms=4.5, capsize=2, lw=1,
                        label=LABELS[cls])
        ax.set_yticks(y, [f"{p.replace(' & ', ' and ')} ({r['switches']})" for p, r in pairs])
        ax.set_xlabel("share of the pair's switches (%)")
        ax.set_xlim(0, 75)
        ax.legend(frameon=False, loc="upper right", handletextpad=0.3, borderaxespad=0.1)
        style.panel_labels(axes, xs=[-0.42, -0.36])
    paths = style.save(fig, Path(out) / "subject_notation")
    paths += style.check(fig, Path(out) / "preview" / "subject_notation")
    if figures:
        paths += style.save(fig, Path(figures) / "subject_notation", png=False)
    plt.close(fig)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--steps", default=str(ROOT / "data" / "pilot3" / "sample_steps.parquet"))
    ap.add_argument("--labels", default=str(ROOT / "data" / "pilot3" / "judge_labels.parquet"))
    ap.add_argument("--decls", default=None)
    ap.add_argument("--out", default=str(ROOT / "results" / "subject-notation"))
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--n-boot-ratio", type=int, default=1000)
    ap.add_argument("--skip-ratio", action="store_true")
    ap.add_argument("--figure-only", action="store_true", help="redraw the figure from OUT/summary.json")
    ap.add_argument("--figures", default=None, help="also write the PDF here (e.g. paper/figures)")
    a = ap.parse_args(argv)
    if a.figure_only:
        figure(json.loads((Path(a.out) / "summary.json").read_text()), a.out, a.figures)
        return 0
    run(a.steps, a.labels, a.out, decls=a.decls, n_boot=a.n_boot, n_boot_ratio=a.n_boot_ratio, skip_ratio=a.skip_ratio)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
