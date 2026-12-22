"""What goes with an area move: tactic families, position, proof length and difficulty, and judge disagreement.

    python -m markov_lean.move_triggers --cases-root data/repro/case_labels/results \\
        --out results/robustness/move_triggers

No API call: every number comes from labels that already exist (the two Claude judges on the Mathlib sample and
on six research projects, and the hosted judges Nemotron, Step and GLM where they labelled the same steps).
About 10 minutes on a 4-core cloud machine.

Terms (each defined again in the report). A *labelled sequence* is a proof's steps that carry an area under one
label source, in step order. Label sources: ``consensus`` (both Claude judges give the same two-digit code of
the Mathematics Subject Classification, MSC 2020; the paper's main source), ``haiku`` and ``sonnet`` (each
Claude judge alone). A *move* is a pair of consecutive labelled steps; it is credited to the tactic at the first
step, because the judges label the goal *before* a tactic. A *switch* is a move whose two areas differ. The
*shuffle expectation* of a move is its proof's switch rate if the proof's own areas were put in random order
(Equation 2 of the paper); summed over a set of moves it is the number of switches that set would show if
areas came in no order, so ``observed / expected`` is the raw coherence ratio of that set (1 = no runs).

Part A (what triggers a move):
  A1. Tactic families: switch rate, shuffle expectation and their ratio per family.
  A2. Lasting moves and detours per family. A switch from A is a *detour* when A comes back later in the proof
      and a *lasting move* when it never does. To keep the end of the proof from making late switches look
      lasting, only switches whose destination has three or more labelled steps after it count (*eligible*).
      The baseline shuffles each proof's areas 20 times with the tactics left in place.
  A3. Cited lemmas (Mathlib only): moves split by where the lemmas the tactic cites live (no citation, names
      that the resolver cannot place, only lemmas of the current area, a lemma of another area), and by
      whether every cited name is library plumbing (``lemma_kinds.PLUMBING``).
  A4. Position: ratio by relative position in the proof (deciles of the move's index over the labelled
      length), lasting share by thirds, and the share of steps in the area of the theorem's statement
      (the judges' whole-proof label) along the proof.
Part B (length and difficulty):
  B1. Ratio by labelled length and position (thirds), every label source.
  B2. Logistic regression of "this move switches" on tactic family, position, log length, the proof's
      shuffle expectation and the statement's size, with odds ratios and proof-bootstrap intervals.
  B3. Difficulty proxies within Mathlib (statement size, hypotheses, citations per step, share of
      ``have`` steps), length-standardised.
  B4. Mathlib against the research projects: how much of the projects' higher switch rate is their tactic
      mix (a Kitagawa-Oaxaca-Blinder split of the gap into mix and within-family rates).
Part C (judge disagreement):
  C1. Disagreement (the two Claude judges give different codes) by context: at a *boundary* (the nearest
      consensus steps before and after carry different areas), in the *interior* of a run (same area), or at
      an *edge* (one side missing). Every corpus.
  C2. Whether a boundary disagreement splits along the boundary (one judge gives the area before, the other
      the area after), against a permutation of the disagreeing pairs.
  C3. Disagreement by the step's citations (plumbing) and by the family of the tactic that produced the goal.
  C4. Area pairs: how the pairs the judges disagree on line up with the pairs proofs switch between
      (shares, enrichment over the areas' frequencies, Spearman correlation).
  C5. Clustering of disagreement along the proof (lag-1 relative risk) and the judges' stated confidence.
  C6. The coherence ratio under different treatments of the disagreeing steps (drop, either judge, a random
      judge, the neighbour's area), to show how far the choice moves the ratio.
  C7. Five judges on the research projects (Claude Haiku and Sonnet, Nemotron, Step, GLM): the number of
      distinct codes per step at boundaries and in run interiors.
  C8. The expert's "unsure" marks on switch and stay pairs (small sample).

Intervals: 95% percentile intervals over 1,000 bootstrap resamples of whole proofs (the same resamples for every
label source of a corpus, so differences between judges are paired). Outputs in ``--out``: ``REPORT.md``,
``summary.json``, one CSV per table, and the figures (``triggers``, ``length``, ``disagreement``) as PDF and PNG
with grayscale and deuteranopia previews.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
SOURCES = ("consensus", "haiku", "sonnet")
SOURCE_NAME = {"consensus": "Consensus", "haiku": "Haiku alone", "sonnet": "Sonnet alone"}
PROJECTS = ("mathlib", "pnt", "carleson", "sphere_packing", "pfr", "navier_stokes", "euler")
PROJECT_NAME = {"mathlib": "Mathlib", "pnt": "PNT+", "carleson": "Carleson", "sphere_packing": "Sphere packing",
                "pfr": "PFR", "navier_stokes": "Navier-Stokes", "euler": "Euler"}
AI_PROJECTS = {"navier_stokes", "euler"}
NIM_JUDGES = {"nemotron": "nvidia_nemotron-3.5-super-vl-120b-a12b", "stepfun": "stepfun-ai_step-5-preview",
              "glm": "z-ai_glm-5.3-flash"}
HORIZON = 3          # labelled steps that must follow a switch's destination for it to count as eligible
N_SHUFFLE = 20

# ----------------------------------------------------------------------------- tactic families

FAMILY_ORDER = ["structural", "claim", "rewrite", "simp", "exact/apply", "arith. automation",
                "domain automation", "other"]
FAMILY_TEXT = {
    "structural": "introduce, split or destructure the goal (intro, rintro, cases, rcases, obtain, induction, "
                  "constructor, by_cases, ext, use, left/right, by_contra, specialize, ...)",
    "claim": "state an intermediate goal (have, show, suffices, calc, change, set, let)",
    "rewrite": "rewrite with equations (rw, rwa, erw, nth_rw, simp_rw, conv, unfold)",
    "simp": "simplifier and cast normalisation (simp, simpa, simp_all, dsimp, field_simp, push_cast, norm_cast, "
            "exact_mod_cast, push_neg)",
    "exact/apply": "close or reduce the goal with a named term or lemma (exact, apply, refine, convert, exacts)",
    "arith. automation": "general decision procedures and solvers (norm_num, linarith, nlinarith, positivity, ring, "
                         "omega, decide, aesop, tauto, abel, linear_combination, rfl, assumption, trivial)",
    "domain automation": "field-specific automation (filter_upwards, measurability, fun_prop, continuity, gcongr, "
                         "bound, mono)",
    "other": "every other tactic",
}
_FAM = {
    "structural": "intro intros rintro rintros cases cases' rcases obtain induction induction' constructor by_cases "
                  "split split_ifs ext ext1 funext by_contra by_contra! by_contra' contrapose contrapose! exfalso "
                  "left right use use! exists existsi refine_lift specialize case next choose lift wlog symm "
                  "trans congr congr! congr_arg interval_cases fin_cases rcases' clear revert generalize "
                  "induction_on subst injection apply_fun",
    "claim": "have haveI have' show suffices calc change set let letI replace",
    "rewrite": "rw rwa erw rewrite nth_rw nth_rewrite simp_rw rw_mod_cast conv conv_lhs conv_rhs unfold unfold_let "
               "delta rw_assoc",
    "simp": "simp simpa simp_all dsimp simp? simpa? simp_arith field_simp push_cast norm_cast exact_mod_cast "
            "apply_mod_cast assumption_mod_cast push_neg simp! simp_all? dsimp? simp_intro norm_cast0 lift_lets",
    "exact/apply": "exact apply refine refine' exacts convert convert_to exact? apply? apply_rules refine?",
    "arith. automation": "norm_num norm_num1 linarith linarith! nlinarith positivity ring ring_nf ring1 omega decide "
                         "aesop aesop? tauto abel abel_nf group noncomm_ring linear_combination polyrith rfl "
                         "assumption trivial contradiction exact_decide infer_instance module field_simp? norm_num! "
                         "aesop_cat simp_arith! cancel_denoms nlinarith! itauto decide! native_decide",
    "domain automation": "filter_upwards measurability fun_prop continuity gcongr bound mono monotonicity "
                         "positivity_ext compute_degree measurability! borelize",
}
FAMILY_OF = {w: fam for fam, ws in _FAM.items() for w in ws.split()}
_LEAD = re.compile(r"^[\s·.(<;>]*")


def first_word(tactic: str) -> str:
    t = _LEAD.sub("", str(tactic or ""))
    m = re.match(r"[A-Za-z_][A-Za-z0-9_'!?]*", t)
    return m.group(0) if m else ""


def tactic_family(tactic: str) -> str:
    w = first_word(tactic)
    if w in FAMILY_OF:
        return FAMILY_OF[w]
    base = w.rstrip("!?'")
    return FAMILY_OF.get(base, "other")


# ----------------------------------------------------------------------------- loading

def _names(v) -> list[str]:
    if v is None or (isinstance(v, float) and v != v):
        return []
    if isinstance(v, (list, tuple, np.ndarray)):
        return [str(x) for x in v if str(x)]
    return [x for x in str(v).split() if x]


def load_corpora(cases_root: str | Path, mathlib_labels: str, mathlib_steps: str, mathlib_premises: str | None,
                 nim_root: str | Path | None, projects=PROJECTS, log=print) -> tuple[dict, pd.DataFrame]:
    """Per corpus the kept tactic steps (nested parents dropped, as in ``projects_compare``) with ``haiku``,
    ``sonnet``, ``consensus`` (``""`` when missing), the hosted judges where present, the Claude confidences,
    the theorem's statement area (consensus of the two judges' whole-proof labels), and, for Mathlib, the cited
    names and their areas. Also the raw Claude label tables (for confidences)."""
    from .projects_compare import load_project, prepare

    mathlib = {"labels": mathlib_labels, "steps": mathlib_steps, "premises": None}
    out = {}
    for name in projects:
        d = load_project(name, Path(cases_root), mathlib)
        if d is None:
            log(f"  {name}: no Claude labels, left out")
            continue
        st = prepare(d["steps"], d["labels"], denest=True)
        raw = pd.read_parquet(mathlib_labels) if name == "mathlib" else None
        if raw is None:
            folder = Path(cases_root) / ("pfr" if name == "pfr" else f"cases/{name}")
            raw = pd.read_parquet(folder / "api" / "labels.parquet")
        raw = raw.assign(proof_id=raw["proof_id"].astype(str), step=pd.to_numeric(raw["step"]).astype("int64"))
        conf = raw[raw["step"] >= 0].pivot_table(index=KEY, columns="judge", values="confidence", aggfunc="first")
        for j, col in ((HAIKU, "conf_haiku"), (SONNET, "conf_sonnet")):
            s = conf[j] if j in conf.columns else pd.Series(dtype=float)
            st[col] = st.set_index(KEY).index.map(s).to_numpy(float)
        stm = raw[raw["step"] < 0].assign(msc=lambda x: x["msc"].astype(str).str.zfill(2))
        stw = stm.pivot_table(index="proof_id", columns="judge", values="msc", aggfunc="first")
        if HAIKU in stw.columns and SONNET in stw.columns:
            agree = stw[HAIKU].where(stw[HAIKU] == stw[SONNET])
            st["statement"] = st["proof_id"].map(agree).fillna("").astype(str)
        else:
            st["statement"] = ""
        st["family"] = st["tactic"].map(tactic_family)
        st["word"] = st["tactic"].map(first_word)
        st["corpus"] = name
        if name == "mathlib" and mathlib_premises and Path(mathlib_premises).exists():
            p = pd.read_parquet(mathlib_premises, columns=["proof_id", "step", "cited", "premise_areas"])
            p = p.assign(proof_id=p["proof_id"].astype(str), step=pd.to_numeric(p["step"]).astype("int64"))
            st = st.merge(p.drop_duplicates(KEY), on=KEY, how="left")
            st["cited"] = st["cited"].fillna("").astype(str)
            st["premise_areas"] = st["premise_areas"].fillna("").astype(str)
        if nim_root and name != "mathlib":
            for short, model in NIM_JUDGES.items():
                frames = [pd.read_parquet(f) for f in sorted(Path(nim_root).glob(f"{model}/*/labels.parquet"))]
                if not frames:
                    continue
                n = pd.concat(frames, ignore_index=True)
                n = n.assign(proof_id=n["proof_id"].astype(str), step=pd.to_numeric(n["step"]).astype("int64"))
                n = n[(n["step"] >= 0) & n["msc"].notna()].drop_duplicates(KEY)
                s = n.set_index(KEY)["msc"].astype(str).str.strip().str.zfill(2)
                st[short] = st.set_index(KEY).index.map(s).to_numpy(object)
                st[short] = st[short].where(pd.notna(st[short]), "").astype(str)
        out[name] = st.sort_values(KEY, kind="stable").reset_index(drop=True)
        log(f"  {name}: {st['proof_id'].nunique():,} proofs, {len(st):,} steps, "
            f"{(st['consensus'] != '').sum():,} consensus steps")
    return out


# ----------------------------------------------------------------------------- bootstrap over proofs

class Boot:
    """Multinomial resampling weights over a corpus's proofs (shared by every label source of the corpus)."""

    def __init__(self, proof_ids, n_boot: int = 1000, seed: int = 0):
        self.ids = sorted(set(map(str, proof_ids)))
        self.index = {p: i for i, p in enumerate(self.ids)}
        P = len(self.ids)
        rng = np.random.default_rng(seed)
        self.W = np.stack([np.bincount(rng.integers(0, P, P), minlength=P) for _ in range(n_boot)]).astype(np.float32)

    def idx(self, pids) -> np.ndarray:
        return np.fromiter((self.index[str(p)] for p in pids), dtype=np.int64, count=len(pids))

    def sums(self, idx: np.ndarray, v: np.ndarray) -> np.ndarray:
        return np.bincount(idx, weights=np.asarray(v, dtype=float), minlength=len(self.ids))

    def ratio(self, idx, num, den) -> dict:
        n, d = self.sums(idx, num), self.sums(idx, den)
        est = n.sum() / d.sum() if d.sum() > 0 else float("nan")
        with np.errstate(invalid="ignore", divide="ignore"):
            b = (self.W @ n) / (self.W @ d)
        return {"est": float(est), "lo": float(np.nanpercentile(b, 2.5)), "hi": float(np.nanpercentile(b, 97.5)),
                "boot": b, "n": float(d.sum())}


def _ci(b: np.ndarray) -> tuple[float, float]:
    return float(np.nanpercentile(b, 2.5)), float(np.nanpercentile(b, 97.5))


def shuffle_expectation(seq) -> float:
    L = len(seq)
    if L < 2:
        return float("nan")
    c = Counter(seq)
    return 1.0 - sum(v * (v - 1) for v in c.values()) / (L * (L - 1))


# ----------------------------------------------------------------------------- moves

def moves(st: pd.DataFrame, col: str, rng: np.random.Generator | None = None, n_shuffle: int = 0) -> pd.DataFrame:
    """One row per move of the labelled sequences under label source ``col``; with ``n_shuffle`` the lasting
    and return flags are also computed on that many shuffles of each proof's areas (tactics left in place)."""
    sub = st[st[col] != ""]
    has_prem = "premise_areas" in st.columns
    rows = []
    for pid, g in sub.groupby("proof_id", sort=True):
        a = g[col].tolist()
        L = len(a)
        if L < 2:
            continue
        e = shuffle_expectation(a)
        fam = g["family"].tolist()
        word = g["word"].tolist()
        steps = g["step"].tolist()
        stmt = g["statement"].iloc[0]
        ntac = int(g["n_tactics"].iloc[0])
        cited = g["cited"].tolist() if has_prem else [""] * L
        parea = g["premise_areas"].tolist() if has_prem else [""] * L
        sh_last = np.zeros((L - 1,)) if n_shuffle else None
        sh_ret = np.zeros((L - 1,)) if n_shuffle else None
        sh_sw = np.zeros((L - 1,)) if n_shuffle else None
        if n_shuffle:
            for _ in range(n_shuffle):
                s = list(rng.permutation(a))
                for i in range(L - 1):
                    if s[i] != s[i + 1]:
                        sh_sw[i] += 1
                        if L - 1 - (i + 1) >= HORIZON:
                            sh_last[i] += s[i] not in s[i + 1:]
                            sh_ret[i] += s[i] in s[i + 2:i + 2 + HORIZON]
        for i in range(L - 1):
            sw = a[i] != a[i + 1]
            elig = sw and (L - 1 - (i + 1) >= HORIZON)
            rows.append((pid, i, L, ntac, steps[i], steps[i + 1], a[i], a[i + 1], int(sw), e, fam[i], word[i],
                         i / (L - 2) if L > 2 else 0.5, stmt,
                         int(sw and a[i] not in a[i + 1:]), int(elig), int(elig and a[i] not in a[i + 1:]),
                         int(elig and a[i] in a[i + 2:i + 2 + HORIZON]),
                         cited[i], parea[i],
                         sh_sw[i] / n_shuffle if n_shuffle else np.nan,
                         sh_last[i] / n_shuffle if n_shuffle else np.nan,
                         sh_ret[i] / n_shuffle if n_shuffle else np.nan))
    cols = ["proof_id", "i", "L", "n_tactics", "step", "step_next", "cur", "nxt", "sw", "e", "family", "word",
            "rel_pos", "statement", "lasting_any", "eligible", "lasting", "return3", "cited", "premise_areas",
            "sh_sw", "sh_lasting", "sh_return3"]
    m = pd.DataFrame(rows, columns=cols)
    m["third"] = pd.cut(m["rel_pos"], [-0.01, 1 / 3, 2 / 3, 1.01], labels=["early", "middle", "late"]).astype(str)
    m["decile"] = np.minimum((m["rel_pos"] * 10).astype(int), 9)
    return m


# ----------------------------------------------------------------------------- part A

def family_table(m: pd.DataFrame, boot: Boot, source: str, corpus: str) -> list[dict]:
    idx = boot.idx(m["proof_id"].to_numpy())
    allr = boot.ratio(idx, m["sw"], np.ones(len(m)))
    shl, shl_all = {}, np.nan
    if m["sh_lasting"].notna().any():
        shl = shuffle_lasting_by(m, "family")
        pos_ok = (m["L"] - 1 - (m["i"] + 1)) >= HORIZON
        shl_all = float(m.loc[pos_ok, "sh_lasting"].sum() / m.loc[pos_ok, "sh_sw"].sum())
    rows = []
    for fam in FAMILY_ORDER + ["all"]:
        mask = np.ones(len(m), bool) if fam == "all" else (m["family"] == fam).to_numpy()
        if mask.sum() == 0:
            continue
        z = np.zeros(len(m))
        rate = boot.ratio(idx, np.where(mask, m["sw"], 0), mask.astype(float))
        exp = boot.ratio(idx, np.where(mask, m["e"], 0), mask.astype(float))
        rat = boot.ratio(idx, np.where(mask, m["sw"], 0), np.where(mask, m["e"], z))
        lift_b = rate["boot"] / allr["boot"]
        el = mask & (m["eligible"] == 1).to_numpy()
        last = boot.ratio(idx, np.where(el, m["lasting"], 0), el.astype(float))
        ret = boot.ratio(idx, np.where(el, m["return3"], 0), el.astype(float))
        sh_last = shl.get(fam, np.nan) if fam != "all" else shl_all
        rows.append({"corpus": corpus, "source": source, "family": fam, "moves": int(mask.sum()),
                     "share_of_moves": float(mask.mean()), "switches": int(m.loc[mask, "sw"].sum()),
                     "switch_rate": rate["est"], "switch_rate_lo": rate["lo"], "switch_rate_hi": rate["hi"],
                     "shuffle_rate": exp["est"],
                     "ratio": rat["est"], "ratio_lo": rat["lo"], "ratio_hi": rat["hi"],
                     "lift": rate["est"] / allr["est"], "lift_lo": _ci(lift_b)[0], "lift_hi": _ci(lift_b)[1],
                     "eligible_switches": int(el.sum()),
                     "lasting_share": last["est"], "lasting_lo": last["lo"], "lasting_hi": last["hi"],
                     "return3_share": ret["est"], "return3_lo": ret["lo"], "return3_hi": ret["hi"],
                     "shuffle_lasting_share": sh_last})
    return rows


def shuffle_lasting_by(m: pd.DataFrame, by: str) -> dict:
    """Lasting share among eligible switches of the shuffles, per group: sum of shuffle lasting counts over the
    sum of shuffle eligible-switch counts. Eligible depends only on position, so the shuffle's eligible switches
    are the shuffle switches at eligible positions."""
    pos_ok = (m["L"] - 1 - (m["i"] + 1)) >= HORIZON
    g = m[pos_ok].groupby(by)
    num = g["sh_lasting"].sum()
    den = g["sh_sw"].sum()
    return (num / den).to_dict()


def citation_class(m: pd.DataFrame) -> pd.Series:
    from .lemma_kinds import plumbing_category

    cache: dict = {}

    def plumb_only(cited: str) -> bool:
        ns = cited.split()
        out = True
        for n in ns:
            if n not in cache:
                cache[n] = bool(plumbing_category(n))
            out &= cache[n]
        return out

    cls = []
    for cited, pa, cur in zip(m["cited"], m["premise_areas"], m["cur"]):
        if not cited.strip():
            cls.append("no citation")
            continue
        areas = set(pa.split())
        if not areas:
            cls.append("unplaced names only")
        elif areas <= {cur}:
            cls.append("current-area lemmas only")
        elif plumb_only(cited):
            cls.append("other area, plumbing only")
        else:
            cls.append("other area, non-plumbing")
    return pd.Series(cls, index=m.index)


CITE_ORDER = ["no citation", "unplaced names only", "current-area lemmas only", "other area, plumbing only",
              "other area, non-plumbing"]


def citation_table(m: pd.DataFrame, boot: Boot, source: str) -> list[dict]:
    idx = boot.idx(m["proof_id"].to_numpy())
    rows = []
    for fam in ["all", "exact/apply", "rewrite", "simp", "claim"]:
        fm = np.ones(len(m), bool) if fam == "all" else (m["family"] == fam).to_numpy()
        for c in CITE_ORDER:
            mask = fm & (m["cite"] == c).to_numpy()
            if mask.sum() < 30:
                continue
            rate = boot.ratio(idx, np.where(mask, m["sw"], 0), mask.astype(float))
            rat = boot.ratio(idx, np.where(mask, m["sw"], 0), np.where(mask, m["e"], 0))
            dest = mask & (m["sw"] == 1).to_numpy()
            to_dest = float(np.mean([n in pa.split() for n, pa in zip(m.loc[dest, "nxt"], m.loc[dest, "premise_areas"])])
                            ) if dest.any() else np.nan
            el = mask & (m["eligible"] == 1).to_numpy()
            last = boot.ratio(idx, np.where(el, m["lasting"], 0), el.astype(float)) if el.sum() >= 20 else None
            rows.append({"source": source, "family": fam, "citation": c, "moves": int(mask.sum()),
                         "switch_rate": rate["est"], "switch_rate_lo": rate["lo"], "switch_rate_hi": rate["hi"],
                         "ratio": rat["est"], "ratio_lo": rat["lo"], "ratio_hi": rat["hi"],
                         "switches_citing_destination": to_dest,
                         "eligible_switches": int(el.sum()),
                         "lasting_share": last["est"] if last else np.nan,
                         "lasting_lo": last["lo"] if last else np.nan, "lasting_hi": last["hi"] if last else np.nan})
    return rows


def position_tables(m: pd.DataFrame, boot: Boot, source: str, corpus: str) -> tuple[list[dict], list[dict]]:
    idx = boot.idx(m["proof_id"].to_numpy())
    dec = []
    for d in range(10):
        mask = (m["decile"] == d).to_numpy()
        rat = boot.ratio(idx, np.where(mask, m["sw"], 0), np.where(mask, m["e"], 0))
        rate = boot.ratio(idx, np.where(mask, m["sw"], 0), mask.astype(float))
        dec.append({"corpus": corpus, "source": source, "decile": d, "moves": int(mask.sum()),
                    "switch_rate": rate["est"], "shuffle_rate": float(m.loc[mask, "e"].mean()),
                    "ratio": rat["est"], "ratio_lo": rat["lo"], "ratio_hi": rat["hi"]})
    shl = shuffle_lasting_by(m, "third")
    th = []
    for t in ("early", "middle", "late"):
        mask = (m["third"] == t).to_numpy()
        el = mask & (m["eligible"] == 1).to_numpy()
        rat = boot.ratio(idx, np.where(mask, m["sw"], 0), np.where(mask, m["e"], 0))
        last = boot.ratio(idx, np.where(el, m["lasting"], 0), el.astype(float))
        th.append({"corpus": corpus, "source": source, "third": t, "moves": int(mask.sum()),
                   "switches": int(m.loc[mask, "sw"].sum()), "ratio": rat["est"], "ratio_lo": rat["lo"],
                   "ratio_hi": rat["hi"], "eligible_switches": int(el.sum()), "lasting_share": last["est"],
                   "lasting_lo": last["lo"], "lasting_hi": last["hi"], "shuffle_lasting_share": shl.get(t, np.nan)})
    return dec, th


def statement_drift(st: pd.DataFrame, col: str, boot: Boot, source: str, corpus: str) -> tuple[list[dict], dict]:
    """Share of labelled steps in the statement's area by relative position (deciles), against the proof's own
    mean (what a random order of its areas gives at every position); and, among lasting moves, how often the
    origin or the destination is the statement's area."""
    sub = st[(st[col] != "") & (st["statement"] != "")]
    rows = []
    recs = []
    for pid, g in sub.groupby("proof_id", sort=True):
        a = g[col].tolist()
        L = len(a)
        if L < 2:
            continue
        s = g["statement"].iloc[0]
        hit = np.array([x == s for x in a], float)
        mean = hit.mean()
        for i, h in enumerate(hit):
            recs.append((pid, min(int(i / (L - 1) * 10), 9) if L > 1 else 0, h, mean))
    r = pd.DataFrame(recs, columns=["proof_id", "decile", "hit", "mean"])
    idx = boot.idx(r["proof_id"].to_numpy())
    for d in range(10):
        mask = (r["decile"] == d).to_numpy()
        obs = boot.ratio(idx, np.where(mask, r["hit"], 0), mask.astype(float))
        rows.append({"corpus": corpus, "source": source, "decile": d, "steps": int(mask.sum()),
                     "in_statement_area": obs["est"], "lo": obs["lo"], "hi": obs["hi"],
                     "shuffle": float(r.loc[mask, "mean"].mean())})
    return rows, {}


def lasting_direction(m: pd.DataFrame, boot: Boot) -> dict:
    """Among eligible lasting moves of proofs with a statement area: share whose destination is the statement's
    area, share whose origin is, and the same shares under the shuffle (eligible lasting moves of shuffles are
    not tracked per area, so the comparison is with all eligible switches of the observed data)."""
    sel = m[(m["statement"] != "") & (m["eligible"] == 1)]
    out = {}
    idx = boot.idx(sel["proof_id"].to_numpy())
    for kind, mask in (("lasting", sel["lasting"] == 1), ("detour", sel["lasting"] == 0)):
        mk = mask.to_numpy()
        to = boot.ratio(idx, np.where(mk, (sel["nxt"] == sel["statement"]).astype(float), 0), mk.astype(float))
        fr = boot.ratio(idx, np.where(mk, (sel["cur"] == sel["statement"]).astype(float), 0), mk.astype(float))
        out[kind] = {"n": int(mk.sum()), "into_statement_area": [to["est"], to["lo"], to["hi"]],
                     "out_of_statement_area": [fr["est"], fr["lo"], fr["hi"]]}
    return out


# ----------------------------------------------------------------------------- part B

LEN_BINS = [(2, 7), (8, 9), (10, 12), (13, 17), (18, 29), (30, 48)]


def _len_bin(L: np.ndarray) -> np.ndarray:
    out = np.full(len(L), "", dtype=object)
    for a, b in LEN_BINS:
        out[(L >= a) & (L <= b)] = f"{a}-{b}"
    return out


def length_position(m: pd.DataFrame, boot: Boot, source: str, corpus: str) -> list[dict]:
    idx = boot.idx(m["proof_id"].to_numpy())
    lb = _len_bin(m["L"].to_numpy())
    rows = []
    for a, b in LEN_BINS:
        key = f"{a}-{b}"
        for t in ("all", "early", "middle", "late"):
            mask = (lb == key) & ((m["third"] == t).to_numpy() if t != "all" else True)
            if mask.sum() < 50:
                continue
            rat = boot.ratio(idx, np.where(mask, m["sw"], 0), np.where(mask, m["e"], 0))
            rows.append({"corpus": corpus, "source": source, "labelled_length": key, "third": t,
                         "proofs": int(m.loc[mask, "proof_id"].nunique()), "moves": int(mask.sum()),
                         "switch_rate": float(m.loc[mask, "sw"].mean()), "shuffle_rate": float(m.loc[mask, "e"].mean()),
                         "ratio": rat["est"], "ratio_lo": rat["lo"], "ratio_hi": rat["hi"]})
    return rows


def _hypotheses(goal: str) -> int:
    """Hypothesis lines (``name : type``) before the first target line (``⊢``) of a goal."""
    n = 0
    for ln in goal.split("\n"):
        if ln.lstrip().startswith("⊢"):
            break
        n += " : " in ln
    return n


def statement_features(st: pd.DataFrame) -> pd.DataFrame:
    """Per proof: statement size (characters of the first goal), hypotheses in the first goal, citations per step,
    share of ``have``-type steps, tactic count."""
    first = st.sort_values(KEY).groupby("proof_id").first()
    goal = first["state_before"].fillna("").astype(str)
    hyps = goal.map(_hypotheses)
    f = pd.DataFrame({"statement_chars": goal.str.len(), "hypotheses": hyps})
    f["claim_share"] = st.groupby("proof_id")["family"].apply(lambda x: float((x == "claim").mean()))
    if "cited" in st.columns:
        f["cites_per_step"] = st.groupby("proof_id")["cited"].apply(lambda x: float(np.mean([len(c.split()) for c in x])))
    f["n_tactics"] = st.groupby("proof_id").size()
    return f


def difficulty_proxies(m: pd.DataFrame, feats: pd.DataFrame, boot: Boot, source: str) -> list[dict]:
    """Ratio by tercile of each proxy, standardised to the corpus's labelled-length mix: within each length bin
    the tercile's switches and shuffle expectations are reweighted so every tercile has the same length mix."""
    idx = boot.idx(m["proof_id"].to_numpy())
    lb = _len_bin(m["L"].to_numpy())
    bins = [f"{a}-{b}" for a, b in LEN_BINS]
    share = {b: float((lb == b).mean()) for b in bins}
    rows = []
    for proxy in [c for c in ("statement_chars", "hypotheses", "cites_per_step", "claim_share") if c in feats]:
        v = m["proof_id"].map(feats[proxy]).to_numpy(float)
        q = np.nanpercentile(feats[proxy].to_numpy(float), [100 / 3, 200 / 3])
        terc = np.where(v <= q[0], 0, np.where(v <= q[1], 1, 2))
        if proxy in ("hypotheses",):
            terc = np.where(v <= 0, 0, np.where(v <= 2, 1, 2))
        for t in range(3):
            num = np.zeros(len(m))
            den = np.zeros(len(m))
            for b in bins:
                cell = (terc == t) & (lb == b)
                if cell.sum() == 0:
                    continue
                w = share[b] / cell.mean()
                num += np.where(cell, m["sw"] * w, 0)
                den += np.where(cell, m["e"] * w, 0)
            rat = boot.ratio(idx, num, den)
            raw = boot.ratio(idx, np.where(terc == t, m["sw"], 0), np.where(terc == t, m["e"], 0))
            label = {"hypotheses": ["0", "1-2", "3+"]}.get(proxy, ["low", "middle", "high"])[t]
            rows.append({"source": source, "proxy": proxy, "tercile": label,
                         "cut_points": [float(x) for x in q] if proxy != "hypotheses" else [0, 2],
                         "proofs": int(m.loc[terc == t, "proof_id"].nunique()),
                         "ratio_raw": raw["est"], "ratio_raw_lo": raw["lo"], "ratio_raw_hi": raw["hi"],
                         "ratio_length_std": rat["est"], "ratio_std_lo": rat["lo"], "ratio_std_hi": rat["hi"],
                         "switch_rate": float(m.loc[terc == t, "sw"].mean())})
    return rows


def logistic(m: pd.DataFrame, feats: pd.DataFrame, n_boot: int = 200, seed: int = 0) -> pd.DataFrame:
    """Logistic regression of the switch indicator; odds ratios with proof-bootstrap intervals."""
    from sklearn.linear_model import LogisticRegression

    X = pd.DataFrame(index=m.index)
    for fam in FAMILY_ORDER:
        if fam != "rewrite":
            X[f"family: {fam}"] = (m["family"] == fam).astype(float)
    X["position: middle third"] = (m["third"] == "middle").astype(float)
    X["position: late third"] = (m["third"] == "late").astype(float)
    X["log2 labelled length"] = np.log2(m["L"].astype(float))
    X["proof's shuffle rate (x10)"] = m["e"].astype(float) * 10
    sc = m["proof_id"].map(feats["statement_chars"]).astype(float).fillna(feats["statement_chars"].median())
    X["log2 statement chars"] = np.log2(sc.clip(lower=1))
    y = m["sw"].to_numpy()
    cols = list(X.columns)
    Xv = X.to_numpy()

    def fit(ix):
        lr = LogisticRegression(C=1e6, max_iter=2000)
        lr.fit(Xv[ix], y[ix])
        return lr.coef_[0]

    est = fit(np.arange(len(m)))
    pids = m["proof_id"].to_numpy()
    uniq, inv = np.unique(pids, return_inverse=True)
    rows_of = defaultdict(list)
    for r, k in enumerate(inv):
        rows_of[k].append(r)
    rows_of = [np.array(rows_of[k]) for k in range(len(uniq))]
    rng = np.random.default_rng(seed)
    bs = []
    for _ in range(n_boot):
        pick = rng.integers(0, len(uniq), len(uniq))
        ix = np.concatenate([rows_of[k] for k in pick])
        bs.append(fit(ix))
    bs = np.array(bs)
    lo, hi = np.percentile(bs, [2.5, 97.5], axis=0)
    return pd.DataFrame({"term": cols, "odds_ratio": np.exp(est), "lo": np.exp(lo), "hi": np.exp(hi)})


def mix_decomposition(fam_rows: pd.DataFrame, boots: dict, moves_by: dict) -> list[dict]:
    """Switch-rate gap of each project from Mathlib split into tactic mix and within-family rates (Kitagawa-
    Oaxaca-Blinder, Mathlib rates as the reference): gap = sum_f (s_p - s_m) r_m + sum_f s_p (r_p - r_m),
    where s is a family's share of moves and r its switch rate. The same on the shuffle-normalised scale
    (ratio per family), which asks whether the projects' runs differ once their family mix is matched."""
    out = []
    mm = moves_by["mathlib"]
    for name, m in moves_by.items():
        if name == "mathlib":
            continue
        rng = np.random.default_rng(7)
        res = []
        pa, pc = mm["proof_id"].unique(), m["proof_id"].unique()
        ga, gc = mm.groupby("proof_id").indices, m.groupby("proof_id").indices
        for b in range(201):
            if b == 0:
                a, c = mm, m
            else:
                a = mm.iloc[np.concatenate([ga[p] for p in rng.choice(pa, len(pa))])]
                c = m.iloc[np.concatenate([gc[p] for p in rng.choice(pc, len(pc))])]
            sa = a["family"].value_counts(normalize=True).reindex(FAMILY_ORDER, fill_value=0)
            sc = c["family"].value_counts(normalize=True).reindex(FAMILY_ORDER, fill_value=0)
            ra = a.groupby("family")["sw"].mean().reindex(FAMILY_ORDER).fillna(a["sw"].mean())
            rc = c.groupby("family")["sw"].mean().reindex(FAMILY_ORDER).fillna(c["sw"].mean())
            qa = (a.groupby("family")["sw"].sum() / a.groupby("family")["e"].sum()).reindex(FAMILY_ORDER).fillna(1)
            gap = c["sw"].mean() - a["sw"].mean()
            mix = float(((sc - sa) * ra).sum())
            within = float((sc * (rc - ra)).sum())
            # ratio scale: the project's ratio against the ratio Mathlib's family ratios predict for its moves
            exp_c = c["e"].groupby(c["family"]).sum().reindex(FAMILY_ORDER, fill_value=0)
            pred = float((exp_c * qa).sum() / exp_c.sum())
            obs = float(c["sw"].sum() / c["e"].sum())
            res.append((gap, mix, within, obs, pred, obs - pred, float(a["sw"].sum() / a["e"].sum())))
        res = np.array(res)
        lo, hi = np.percentile(res[1:], [2.5, 97.5], axis=0)
        names = ["gap", "mix", "within", "ratio", "ratio_mathlib_mix_pred", "ratio_minus_pred", "ratio_mathlib"]
        row = {"project": name}
        for k, n in enumerate(names):
            row[n], row[n + "_lo"], row[n + "_hi"] = float(res[0, k]), float(lo[k]), float(hi[k])
        out.append(row)
    return out


# ----------------------------------------------------------------------------- part C

def disagreement_steps(st: pd.DataFrame) -> pd.DataFrame:
    """Steps labelled by both Claude judges, with disagreement, context from the nearest consensus steps on
    either side (excluding the step itself), the produced-by family, and a lag-1 flag."""
    recs = []
    for pid, g in st.groupby("proof_id", sort=True):
        h, s, c = g["haiku"].tolist(), g["sonnet"].tolist(), g["consensus"].tolist()
        fam = g["family"].tolist()
        n = len(c)
        prev = [""] * n
        nxt = [""] * n
        last = ""
        for i in range(n):
            prev[i] = last
            if c[i]:
                last = c[i]
        last = ""
        for i in range(n - 1, -1, -1):
            nxt[i] = last
            if c[i]:
                last = c[i]
        for i in range(n):
            if not (h[i] and s[i]):
                continue
            if prev[i] and nxt[i]:
                ctx = "boundary" if prev[i] != nxt[i] else "interior"
            else:
                ctx = "edge"
            recs.append((pid, i, h[i], s[i], int(h[i] != s[i]), prev[i], nxt[i], ctx,
                         fam[i - 1] if i > 0 else "start", fam[i], i / max(n - 1, 1)))
    d = pd.DataFrame(recs, columns=["proof_id", "row", "haiku", "sonnet", "dis", "prev", "next", "context",
                                    "produced_by", "family", "rel_pos"])
    return d


def context_table(d: pd.DataFrame, boot: Boot, corpus: str) -> tuple[list[dict], dict]:
    idx = boot.idx(d["proof_id"].to_numpy())
    rows = []
    res = {}
    for ctx in ("interior", "boundary", "edge", "all"):
        mask = np.ones(len(d), bool) if ctx == "all" else (d["context"] == ctx).to_numpy()
        r = boot.ratio(idx, np.where(mask, d["dis"], 0), mask.astype(float))
        res[ctx] = r
        rows.append({"corpus": corpus, "context": ctx, "steps": int(mask.sum()), "disagree": r["est"],
                     "lo": r["lo"], "hi": r["hi"]})
    for dd in range(10):
        mask = (np.minimum((d["rel_pos"] * 10).astype(int), 9) == dd).to_numpy()
        r = boot.ratio(idx, np.where(mask, d["dis"], 0), mask.astype(float))
        rows.append({"corpus": corpus, "context": f"decile {dd}", "steps": int(mask.sum()), "disagree": r["est"],
                     "lo": r["lo"], "hi": r["hi"]})
    rr = res["boundary"]["boot"] / res["interior"]["boot"]
    summ = {"rr_boundary_interior": [res["boundary"]["est"] / res["interior"]["est"], *_ci(rr)]}
    return rows, summ


def boundary_split(d: pd.DataFrame, n_perm: int = 200, seed: int = 0) -> dict:
    """Among disagreements at boundaries: share where the judges' two codes are exactly the areas before and
    after; share where at least one judge gives one of them. Null: the disagreeing pairs permuted across the
    boundary disagreements (keeps which codes the judges confuse, breaks their tie to the step's neighbours)."""
    b = d[(d["context"] == "boundary") & (d["dis"] == 1)]
    if b.empty:
        return {}
    pair = [frozenset((h, s)) for h, s in zip(b["haiku"], b["sonnet"])]
    nb = [frozenset((p, n)) for p, n in zip(b["prev"], b["next"])]
    exact = np.mean([x == y for x, y in zip(pair, nb)])
    one = np.mean([len(x & y) > 0 for x, y in zip(pair, nb)])
    rng = np.random.default_rng(seed)
    pe, po = [], []
    for _ in range(n_perm):
        perm = rng.permutation(len(pair))
        pe.append(np.mean([pair[j] == y for j, y in zip(perm, nb)]))
        po.append(np.mean([len(pair[j] & y) > 0 for j, y in zip(perm, nb)]))
    # interior disagreements: one judge gives the run's area
    it = d[(d["context"] == "interior") & (d["dis"] == 1)]
    run = float(np.mean([(h == p) or (s == p) for h, s, p in zip(it["haiku"], it["sonnet"], it["prev"])])) if len(it) else np.nan
    return {"boundary_disagreements": len(b), "exact_split": float(exact),
            "exact_split_null": float(np.mean(pe)), "exact_split_null_95": [float(x) for x in np.percentile(pe, [2.5, 97.5])],
            "one_judge_neighbour": float(one), "one_judge_neighbour_null": float(np.mean(po)),
            "interior_disagreements": len(it), "interior_one_judge_run_area": run}


def area_pair_alignment(d: pd.DataFrame, m: pd.DataFrame, boot: Boot, min_count: int = 20) -> tuple[pd.DataFrame, dict]:
    """Unordered area pairs among disagreements and among consensus switches: shares, and enrichment (share
    over the product of the areas' frequencies among labelled steps); Spearman correlation of the two shares."""
    from scipy.stats import spearmanr

    dis = d[d["dis"] == 1]
    dp = Counter(tuple(sorted((h, s))) for h, s in zip(dis["haiku"], dis["sonnet"]))
    sw = m[m["sw"] == 1]
    sp = Counter(tuple(sorted((a, b))) for a, b in zip(sw["cur"], sw["nxt"]))
    freq = Counter(list(d["haiku"]) + list(d["sonnet"]))
    tot = sum(freq.values())
    keys = sorted(set(dp) | set(sp))
    nd, ns = sum(dp.values()), sum(sp.values())
    rows = []
    for k in keys:
        pa, pb = freq[k[0]] / tot, freq[k[1]] / tot
        e = 2 * pa * pb
        rows.append({"pair": f"{k[0]}-{k[1]}", "disagreements": dp[k], "switches": sp[k],
                     "share_disagreements": dp[k] / nd, "share_switches": sp[k] / ns,
                     "enrichment_disagreements": (dp[k] / nd) / e if e else np.nan,
                     "enrichment_switches": (sp[k] / ns) / e if e else np.nan})
    t = pd.DataFrame(rows).sort_values("disagreements", ascending=False)
    keep = t[(t["disagreements"] + t["switches"]) >= min_count]
    rho = spearmanr(keep["share_disagreements"], keep["share_switches"]).statistic if len(keep) > 3 else np.nan
    # bootstrap the correlation over proofs
    rng = np.random.default_rng(3)
    pids = np.array(boot.ids)
    gd = dis.groupby("proof_id").indices
    gs = sw.groupby("proof_id").indices
    kk = [tuple(p.split("-")) for p in keep["pair"]]
    dpairs = [tuple(sorted((h, s))) for h, s in zip(dis["haiku"], dis["sonnet"])]
    spairs = [tuple(sorted((a, b))) for a, b in zip(sw["cur"], sw["nxt"])]
    bs = []
    for _ in range(200):
        pick = rng.choice(pids, len(pids))
        cd, cs = Counter(), Counter()
        for p in pick:
            for j in gd.get(p, []):
                cd[dpairs[j]] += 1
            for j in gs.get(p, []):
                cs[spairs[j]] += 1
        a = np.array([cd[k] for k in kk], float)
        b = np.array([cs[k] for k in kk], float)
        if a.sum() and b.sum():
            bs.append(spearmanr(a, b).statistic)
    # share of disagreements on pairs that are also among the top-20 switch pairs
    by_ctx = {}
    for ctx in ("boundary", "interior"):
        dc = dis[dis["context"] == ctx]
        cc = Counter(tuple(sorted((h, s))) for h, s in zip(dc["haiku"], dc["sonnet"]))
        a = np.array([cc[k] for k in kk], float)
        b = np.array([sp[k] for k in kk], float)
        by_ctx[ctx] = {"disagreements": len(dc),
                       "spearman_with_switch_pairs": float(spearmanr(a, b).statistic) if a.sum() else np.nan,
                       "share_involving_03": float(np.mean([("03" in (h, s)) for h, s in zip(dc["haiku"], dc["sonnet"])]))
                       if len(dc) else np.nan,
                       "top_pairs": [f"{x[0]}-{x[1]} ({n})" for x, n in cc.most_common(6)]}
    top = set(t.sort_values("switches", ascending=False)["pair"].head(20))
    share_top = float(t.loc[t["pair"].isin(top), "disagreements"].sum() / max(nd, 1))
    sw_top = float(t.loc[t["pair"].isin(top), "switches"].sum() / max(ns, 1))
    return t, {"pairs_compared": len(keep), "spearman": float(rho), "spearman_ci": list(_ci(np.array(bs))),
               "disagreements_on_top20_switch_pairs": share_top, "switches_on_top20_switch_pairs": sw_top,
               "distinct_disagreement_pairs": len(dp), "distinct_switch_pairs": len(sp),
               "by_context": by_ctx,
               "switch_share_involving_03": float(np.mean([("03" in (a, b)) for a, b in zip(sw["cur"], sw["nxt"])]))}


def clustering(d: pd.DataFrame, boot: Boot) -> dict:
    """Lag-1 relative risk of disagreement: P(disagree at t+1 | disagree at t) over P(disagree at t+1 | agree)."""
    x = d.sort_values(["proof_id", "row"])
    same = (x["proof_id"].to_numpy()[1:] == x["proof_id"].to_numpy()[:-1]) & (np.diff(x["row"].to_numpy()) == 1)
    a = x["dis"].to_numpy()[:-1][same]
    b = x["dis"].to_numpy()[1:][same]
    pid = x["proof_id"].to_numpy()[1:][same]
    idx = boot.idx(pid)
    r1 = boot.ratio(idx, b * a, a.astype(float))
    r0 = boot.ratio(idx, b * (1 - a), (1 - a).astype(float))
    rr = r1["boot"] / r0["boot"]
    return {"p_dis_given_dis": r1["est"], "p_dis_given_agree": r0["est"],
            "relative_risk": [r1["est"] / r0["est"], *_ci(rr)], "pairs": int(same.sum())}


def confidence_table(st: pd.DataFrame, d: pd.DataFrame) -> list[dict]:
    st2 = st.assign(row=st.groupby("proof_id").cumcount())
    j = d.merge(st2[["proof_id", "row", "conf_haiku", "conf_sonnet"]], on=["proof_id", "row"], how="left")
    j["conf_min"] = j[["conf_haiku", "conf_sonnet"]].min(axis=1)
    out = []
    for ctx in ("interior", "boundary", "edge"):
        for dis in (0, 1):
            s = j[(j["context"] == ctx) & (j["dis"] == dis)]
            out.append({"context": ctx, "judges": "disagree" if dis else "agree", "steps": len(s),
                        "mean_min_confidence": float(s["conf_min"].mean()),
                        "share_min_confidence_below_0.7": float((s["conf_min"] < 0.7).mean())})
    return out


def plumbing_disagreement(st: pd.DataFrame, d: pd.DataFrame, boot: Boot) -> list[dict]:
    """Disagreement on a goal by the citations of the tactic that produced it (the previous step's tactic) and by
    that tactic's family."""
    from .lemma_kinds import plumbing_category

    st2 = st.assign(row=st.groupby("proof_id").cumcount())
    cache: dict = {}

    def kind(cited: str, pa: str) -> str:
        ns = cited.split()
        if not ns:
            return "no citation"
        allp = True
        for n in ns:
            if n not in cache:
                cache[n] = bool(plumbing_category(n))
            allp &= cache[n]
        if allp:
            return "plumbing only"
        return "non-plumbing, placed" if pa.split() else "non-plumbing, unplaced"

    st2["cite_kind"] = [kind(c, p) for c, p in zip(st2["cited"], st2["premise_areas"])]
    prev = st2[["proof_id", "row", "cite_kind"]].assign(row=lambda x: x["row"] + 1).rename(
        columns={"cite_kind": "produced_cite"})
    j = d.merge(prev, on=["proof_id", "row"], how="left")
    j["produced_cite"] = j["produced_cite"].fillna("start")
    j = j.merge(st2[["proof_id", "row", "cite_kind"]], on=["proof_id", "row"], how="left")
    idx = boot.idx(j["proof_id"].to_numpy())
    rows = []
    for col, label in (("produced_cite", "citations of the producing tactic"),
                       ("cite_kind", "citations of the step's own tactic"),
                       ("produced_by", "family of the producing tactic")):
        for v in sorted(j[col].dropna().unique()):
            mask = (j[col] == v).to_numpy()
            if mask.sum() < 200:
                continue
            r = boot.ratio(idx, np.where(mask, j["dis"], 0), mask.astype(float))
            rb = (j.loc[mask, "context"] == "boundary").mean()
            rows.append({"grouping": label, "value": v, "steps": int(mask.sum()), "disagree": r["est"],
                         "lo": r["lo"], "hi": r["hi"], "share_at_boundary": float(rb)})
    return rows


def fill_variants(st: pd.DataFrame, boot: Boot, seed: int = 0) -> list[dict]:
    """Raw coherence ratio rho = mean switch rate / mean shuffle rate over proofs, under ways of treating steps
    where the two judges disagree."""
    rng = np.random.default_rng(seed)
    st = st.copy()
    both = (st["haiku"] != "") & (st["sonnet"] != "")
    dis = both & (st["haiku"] != st["sonnet"])
    st["random"] = np.where(dis, np.where(rng.random(len(st)) < 0.5, st["haiku"], st["sonnet"]),
                            np.where(both, st["haiku"], ""))
    # neighbour fill: a disagreeing step takes the area of the nearest consensus step before it (else after)
    g = st.groupby("proof_id")["consensus"]
    before = g.transform(lambda s: s.replace("", np.nan).ffill().shift(1)).fillna("")
    after = g.transform(lambda s: s.replace("", np.nan).bfill().shift(-1)).fillna("")
    nb = np.where(before != "", before, after)
    st["neighbour"] = np.where(dis, nb, np.where(both, st["haiku"], ""))
    # one judge's code when it differs from both neighbours, else the other judge's (the switch-making fill)
    pick = np.where((st["haiku"] != before) & (st["haiku"] != after), st["haiku"], st["sonnet"])
    st["away"] = np.where(dis, pick, np.where(both, st["haiku"], ""))
    rows = []
    for col, label in (("consensus", "drop disagreeing steps (paper)"), ("haiku", "Haiku's code"),
                       ("sonnet", "Sonnet's code"), ("random", "a random judge's code"),
                       ("neighbour", "the neighbouring consensus area"),
                       ("away", "the code that differs from the neighbours")):
        s_p, e_p, pids = [], [], []
        for pid, a in st[st[col] != ""].groupby("proof_id", sort=True)[col]:
            a = a.tolist()
            if len(a) < 2:
                continue
            s_p.append(np.mean([x != y for x, y in zip(a[:-1], a[1:])]))
            e_p.append(shuffle_expectation(a))
            pids.append(pid)
        idx = boot.idx(np.array(pids))
        r = boot.ratio(idx, np.array(s_p), np.array(e_p))
        rows.append({"treatment": label, "source": col, "proofs": len(pids), "switch_rate": float(np.mean(s_p)),
                     "shuffle_rate": float(np.mean(e_p)), "rho": r["est"], "lo": r["lo"], "hi": r["hi"]})
    return rows


def judge_panel(st: pd.DataFrame, corpus: str, boot: Boot, judges: list[str] | None = None, min_judges: int = 4,
                label: str = "five judges") -> list[dict]:
    """Distinct codes among the judges that labelled a step, at Claude-consensus boundaries and run interiors
    (context from the Claude consensus neighbours, as in C1), on steps that at least ``min_judges`` judges labelled.
    ``other_judges_disagree`` asks the same of the judges other than the two Claude judges."""
    judges = judges or [c for c in ("haiku", "sonnet", "nemotron", "stepfun", "glm") if c in st.columns]
    if len(judges) < 3:
        return []
    d = disagreement_steps(st)
    st2 = st.assign(row=st.groupby("proof_id").cumcount())
    extra = [c for c in judges if c not in ("haiku", "sonnet")]
    j = d.merge(st2[["proof_id", "row"] + extra], on=["proof_id", "row"], how="left")
    lab = j[judges].fillna("").to_numpy(object)
    oth = j[extra].fillna("").to_numpy(object)
    nj = (lab != "").sum(1)
    distinct = np.array([len({x for x in r if x}) for r in lab])
    agree_all = (distinct == 1).astype(float)
    oth_dis = np.array([len({x for x in r if x}) > 1 for r in oth], float)
    oth_n = (oth != "").sum(1)
    idx = boot.idx(j["proof_id"].to_numpy())
    res, out = {}, []
    for ctx in ("interior", "boundary"):
        mask = (j["context"] == ctx).to_numpy() & (nj >= min_judges)
        if mask.sum() < 30:
            return out
        a = boot.ratio(idx, np.where(mask, agree_all, 0), mask.astype(float))
        m2 = mask & (oth_n >= 2)
        o = boot.ratio(idx, np.where(m2, oth_dis, 0), m2.astype(float))
        res[ctx] = (a, o)
        out.append({"corpus": corpus, "panel": label, "judges": "+".join(judges), "context": ctx,
                    "steps": int(mask.sum()), "judges_per_step": float(nj[mask].mean()),
                    "mean_distinct_codes": float(distinct[mask].mean()),
                    "all_judges_agree": a["est"], "all_agree_lo": a["lo"], "all_agree_hi": a["hi"],
                    "claude_pair_disagrees": float(j.loc[mask, "dis"].mean()),
                    "other_judges_disagree": o["est"], "other_lo": o["lo"], "other_hi": o["hi"]})
    if len(res) == 2:
        rr = res["boundary"][1]["boot"] / res["interior"][1]["boot"]
        for r in out:
            r["other_rr_boundary_interior"] = res["boundary"][1]["est"] / res["interior"][1]["est"]
            r["other_rr_lo"], r["other_rr_hi"] = _ci(rr)
    return out


def add_extra_judges(st: pd.DataFrame, path: str | Path) -> list[str]:
    """Add one column per judge of an extra label table (``proof_id, step, judge, msc``; for example tomorrow's
    one-goal labels, judges ``nim/<model>#batched`` and ``#one_goal``) to a corpus table, in place; returns the
    new column names."""
    lab = pd.read_parquet(path)
    lab = lab.assign(proof_id=lab["proof_id"].astype(str), step=pd.to_numeric(lab["step"]).astype("int64"))
    lab = lab[(lab["step"] >= 0) & lab["msc"].notna()]
    cols = []
    for j, g in lab.groupby("judge"):
        col = "x:" + str(j).split("/")[-1]
        s = g.drop_duplicates(KEY).set_index(KEY)["msc"].astype(str).str.strip().str.zfill(2)
        st[col] = st.set_index(KEY).index.map(s).to_numpy(object)
        st[col] = st[col].where(pd.notna(st[col]), "").astype(str)
        cols.append(col)
    return cols


def expert_unsure(path: Path) -> list[dict]:
    if not path.exists():
        return []
    it = pd.read_csv(path, dtype=str)
    it["unsure"] = it["unsure"].astype(float)
    out = []
    from .projects_compare import wilson

    for name, strata in (("switch pairs (A1, F1)", ("A1", "F1")), ("stay pairs (A0, F0)", ("A0", "F0"))):
        s = it[it["stratum"].isin(strata)]
        k, n = float(s["unsure"].sum()), float(len(s))
        out.append({"items": name, "n": int(n), "unsure": int(k), "share": k / n if n else np.nan,
                    "ci": wilson(k, n)})
    return out


# ----------------------------------------------------------------------------- figures

def draw(T: dict, out: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from . import style

    paths = []
    col = {"consensus": style.ROLE["result"], "haiku": style.ROLE["baseline"], "sonnet": style.ROLE["control"]}
    off = {"consensus": 0.0, "haiku": -0.22, "sonnet": 0.22}

    # --- figure 1: triggers
    fam = T["families"]
    fam = fam[(fam["corpus"] == "mathlib") & (fam["family"] != "all")]
    order = [f for f in FAMILY_ORDER if f in set(fam["family"])]
    with style.context():
        fig, axes = plt.subplots(2, 2, figsize=(style.TEXT_WIDTH, 4.9), layout="constrained")
        ax = axes[0, 0]
        y = np.arange(len(order))
        for s in SOURCES:
            f = fam[fam["source"] == s].set_index("family").reindex(order)
            c, mk = col[s]
            ax.errorbar(f["ratio"], y + off[s], xerr=[f["ratio"] - f["ratio_lo"], f["ratio_hi"] - f["ratio"]],
                        fmt=mk, color=c, ms=4, lw=1, capsize=0, label=SOURCE_NAME[s])
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_yticks(y, order)
        ax.invert_yaxis()
        ax.set_xlabel("switches / shuffle expectation")
        ax = axes[0, 1]
        for s in SOURCES:
            f = fam[fam["source"] == s].set_index("family").reindex(order)
            c, mk = col[s]
            ax.errorbar(f["lasting_share"] * 100, y + off[s],
                        xerr=[(f["lasting_share"] - f["lasting_lo"]) * 100, (f["lasting_hi"] - f["lasting_share"]) * 100],
                        fmt=mk, color=c, ms=4, lw=1, capsize=0)
        f = fam[fam["source"] == "consensus"].set_index("family").reindex(order)
        ax.plot(f["shuffle_lasting_share"] * 100, y, "|", color=style.COLORS["gray"], ms=9, mew=1.5,
                label="shuffle (consensus)")
        ax.set_yticks(y, [""] * len(order))
        ax.invert_yaxis()
        ax.set_xlabel("lasting moves, % of eligible switches")
        h, l = axes[0, 0].get_legend_handles_labels()
        h2, l2 = ax.get_legend_handles_labels()
        fig.legend(h + h2, l + ["same labels shuffled (consensus)"], frameon=False, fontsize=7, ncol=4,
                   loc="outside upper center")
        ax = axes[1, 0]
        dec = T["deciles"]
        dec = dec[dec["corpus"] == "mathlib"]
        for s in SOURCES:
            f = dec[dec["source"] == s].sort_values("decile")
            c, mk = col[s]
            x = (f["decile"] + 0.5) / 10
            ax.plot(x, f["ratio"], marker=mk, color=c, ms=3.5, lw=1.2)
            ax.fill_between(x, f["ratio_lo"], f["ratio_hi"], color=c, alpha=0.15, lw=0)
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xlabel("relative position of the move")
        ax.set_ylabel("switches / shuffle")
        ax = axes[1, 1]
        sd = T["statement"]
        sd = sd[sd["source"] == "consensus"]
        for corp, (c, mk) in (("mathlib", style.ROLE["result"]), ("pnt", style.ROLE["baseline"])):
            f = sd[sd["corpus"] == corp].sort_values("decile")
            if f.empty:
                continue
            x = (f["decile"] + 0.5) / 10
            name = "Mathlib" if corp == "mathlib" else PROJECT_NAME.get(corp, corp)
            ax.plot(x, f["in_statement_area"] * 100, marker=mk, color=c, ms=3.5, lw=1.2, label=name)
            ax.fill_between(x, f["lo"] * 100, f["hi"] * 100, color=c, alpha=0.15, lw=0)
            ax.plot(x, f["shuffle"] * 100, ls="--", color=c, lw=0.9, alpha=0.8, label=f"{name}, steps shuffled")
        ax.set_xlabel("relative position of the step")
        ax.set_ylabel("% steps in statement's area")
        ax.set_ylim(40, 95)
        ax.legend(frameon=False, fontsize=6.5, ncol=2, loc="center", bbox_to_anchor=(0.55, 0.64))
        style.panel_labels(axes.ravel())
        paths += style.save(fig, out / "triggers")
        paths += style.check(fig, out / "triggers")
        plt.close(fig)

    # --- figure 2: length and difficulty
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.5), layout="constrained")
        ax = axes[0]
        lp = T["length_position"]
        lp = lp[(lp["corpus"] == "mathlib") & (lp["source"] == "consensus")]
        bins = [f"{a}-{b}" for a, b in LEN_BINS if f"{a}-{b}" in set(lp["labelled_length"])]
        xs = np.arange(len(bins))
        for t, (c, mk), o in (("early", style.ROLE["result"], -0.2), ("middle", style.ROLE["baseline"], 0),
                              ("late", style.ROLE["control"], 0.2)):
            f = lp[lp["third"] == t].set_index("labelled_length").reindex(bins)
            ax.errorbar(xs + o, f["ratio"], yerr=[f["ratio"] - f["ratio_lo"], f["ratio_hi"] - f["ratio"]], fmt=mk,
                        color=c, ms=3.5, lw=1, capsize=0, label=f"{t} third")
        ax.axhline(1, **style.REFERENCE_LINE)
        ax.set_xticks(xs, bins, rotation=30)
        ax.set_xlabel("labelled steps")
        ax.set_ylabel("switches / shuffle")
        ax.legend(frameon=False, fontsize=7)
        ax = axes[1]
        lg = T["logistic"]
        lg = lg.iloc[::-1]
        yy = np.arange(len(lg))
        c, mk = style.ROLE["result"]
        ax.errorbar(lg["odds_ratio"], yy, xerr=[lg["odds_ratio"] - lg["lo"], lg["hi"] - lg["odds_ratio"]], fmt=mk,
                    color=c, ms=3.5, lw=1, capsize=0)
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_xscale("log")
        from matplotlib.ticker import FixedLocator, NullLocator, ScalarFormatter
        ax.xaxis.set_major_locator(FixedLocator([0.5, 1, 2]))
        ax.xaxis.set_minor_locator(NullLocator())
        ax.xaxis.set_major_formatter(ScalarFormatter())
        ax.set_yticks(yy, [t.replace("family: ", "") for t in lg["term"]], fontsize=7)
        ax.set_xlabel("odds ratio of a switch")
        ax = axes[2]
        mx = T["mix"]
        if not mx.empty:
            names = [PROJECT_NAME[p] for p in mx["project"]]
            yy = np.arange(len(mx))
            ax.barh(yy - 0.18, mx["gap"] * 100, 0.34, color=style.COLORS["gray_light"], label="gap from Mathlib")
            ax.barh(yy + 0.18, mx["mix"] * 100, 0.34, color=style.HERO, label="explained by tactic mix",
                    hatch="///", edgecolor="white", lw=0)
            ax.set_yticks(yy, names, fontsize=7)
            ax.invert_yaxis()
            ax.axvline(0, color="black", lw=0.6)
            ax.set_xlabel("switch rate, points")
            ax.legend(frameon=False, fontsize=7, loc="upper center", bbox_to_anchor=(0.45, -0.28), ncol=1)
        style.panel_labels(axes, x=-0.2)
        paths += style.save(fig, out / "length")
        paths += style.check(fig, out / "length")
        plt.close(fig)

    # --- figure 3: disagreement
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.6), layout="constrained")
        ax = axes[0]
        ct = T["context"]
        corp = [p for p in PROJECTS if p in set(ct["corpus"])]
        yy = np.arange(len(corp))
        for ctx, (c, mk), o in (("interior", style.ROLE["baseline"], -0.15), ("boundary", style.ROLE["result"], 0.15)):
            f = ct[ct["context"] == ctx].set_index("corpus").reindex(corp)
            ax.errorbar(f["disagree"] * 100, yy + o, xerr=[(f["disagree"] - f["lo"]) * 100, (f["hi"] - f["disagree"]) * 100],
                        fmt=mk, color=c, ms=3.5, lw=1, capsize=0, label=ctx)
        ax.set_yticks(yy, [PROJECT_NAME[p] for p in corp], fontsize=7)
        ax.invert_yaxis()
        ax.set_xlabel("% of steps in dispute")
        ax.legend(frameon=False, fontsize=7, ncol=2, loc="lower left", bbox_to_anchor=(0.05, 1.0))
        ax = axes[1]
        ap = T["pairs"]
        ap = ap[(ap["disagreements"] > 0) & (ap["switches"] > 0)]
        c, mk = style.ROLE["result"]
        ax.scatter(ap["share_switches"] * 100, ap["share_disagreements"] * 100, s=6, color=c, alpha=0.6, lw=0)
        ax.set_xscale("log")
        ax.set_yscale("log")
        lim = [min(ap["share_switches"].min(), ap["share_disagreements"].min()) * 100,
               max(ap["share_switches"].max(), ap["share_disagreements"].max()) * 100]
        ax.plot(lim, lim, **style.REFERENCE_LINE)
        ax.set_xlabel("% of switches")
        ax.set_ylabel("% of disagreements")
        for k, (_, r) in enumerate(ap.sort_values("disagreements", ascending=False).head(3).iterrows()):
            ax.annotate(r["pair"], (r["share_switches"] * 100, r["share_disagreements"] * 100), fontsize=6,
                        xytext=((-22, 6), (4, -9), (4, 3))[k], textcoords="offset points")
        ax = axes[2]
        fv = T["fill"]
        yy = np.arange(len(fv))
        c, mk = style.ROLE["result"]
        ax.errorbar(fv["rho"], yy, xerr=[fv["rho"] - fv["lo"], fv["hi"] - fv["rho"]], fmt=mk, color=c, ms=3.5, lw=1,
                    capsize=0)
        ax.axvline(1, **style.REFERENCE_LINE)
        ax.set_yticks(yy, [t.replace("the code that differs from the neighbours", "code unlike neighbours")
                           .replace("the neighbouring consensus area", "neighbour's area")
                           .replace("drop disagreeing steps (paper)", "drop (paper)") for t in fv["treatment"]],
                      fontsize=7)
        ax.invert_yaxis()
        ax.set_xlabel("coherence ratio")
        style.panel_labels(axes, x=-0.25)
        paths += style.save(fig, out / "disagreement")
        paths += style.check(fig, out / "disagreement")
        plt.close(fig)
    return paths


# ----------------------------------------------------------------------------- run

def run(args) -> dict:
    t0 = time.time()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    print("loading")
    C = load_corpora(args.cases_root, args.mathlib_labels, args.mathlib_steps, args.mathlib_premises,
                     args.nim_root, projects=args.projects)
    extra_cols = {}
    for spec in args.extra_judges or []:
        name, path = spec.split("=", 1)
        if name in C:
            extra_cols.setdefault(name, []).extend(add_extra_judges(C[name], path))
            print(f"  extra judges on {name}: {extra_cols[name]}")
    rng = np.random.default_rng(args.seed)
    fam_rows, cite_rows, dec_rows, third_rows, stmt_rows, lp_rows, diff_rows = [], [], [], [], [], [], []
    ctx_rows, five_rows = [], []
    S: dict = {"inputs": {k: str(v) for k, v in vars(args).items()}, "corpora": {}}
    moves_cons = {}
    boots = {}
    for name, st in C.items():
        print(f"{name}: moves")
        boot = Boot(st["proof_id"].unique(), n_boot=args.n_boot, seed=args.seed)
        boots[name] = boot
        S["corpora"][name] = {"proofs": int(st["proof_id"].nunique()), "steps": len(st)}
        feats = statement_features(st)
        for src in SOURCES:
            m = moves(st, src, rng=rng, n_shuffle=N_SHUFFLE if (name == "mathlib" or src == "consensus") else 0)
            if src == "consensus":
                moves_cons[name] = m
            fam_rows += family_table(m, boot, src, name)
            dr, tr = position_tables(m, boot, src, name)
            dec_rows += dr
            third_rows += tr
            sr, _ = statement_drift(st, src, boot, src, name)
            stmt_rows += sr
            lp_rows += length_position(m, boot, src, name)
            if name == "mathlib":
                if "cited" in m.columns and (m["cited"] != "").any():
                    m["cite"] = citation_class(m)
                    cite_rows += citation_table(m, boot, src)
                if src == "consensus":
                    S["lasting_direction"] = lasting_direction(m, boot)
                    print("  logistic")
                    lg = logistic(m, feats, n_boot=args.n_boot_logit, seed=args.seed)
                diff_rows += difficulty_proxies(m, feats, boot, src)
        print(f"{name}: disagreement")
        d = disagreement_steps(st)
        cr, cs = context_table(d, boot, name)
        ctx_rows += cr
        S["corpora"][name]["disagreement"] = {"rr_boundary_interior": cs["rr_boundary_interior"],
                                              "split": boundary_split(d), "clustering": clustering(d, boot)}
        five_rows += judge_panel(st, name, boot)
        for xcol in extra_cols.get(name, []):
            five_rows += judge_panel(st, name, boot, judges=["haiku", "sonnet", xcol], min_judges=3,
                                     label=f"Claude pair + {xcol[2:]}")
        if len(extra_cols.get(name, [])) >= 2:
            five_rows += judge_panel(st, name, boot, judges=["haiku", "sonnet"] + extra_cols[name], min_judges=4,
                                     label="Claude pair + all extra judges")
        if name == "mathlib":
            pairs, ps = area_pair_alignment(d, moves_cons["mathlib"], boot)
            S["pairs"] = ps
            S["confidence"] = confidence_table(st, d)
            plumb = plumbing_disagreement(st, d, boot)
            fill = fill_variants(st, boot, seed=args.seed)
        else:
            _, ps = area_pair_alignment(d, moves_cons[name], boot)
            S["corpora"][name]["pairs"] = ps
    print("mix decomposition")
    mix = mix_decomposition(pd.DataFrame(fam_rows), boots, moves_cons)
    S["expert_unsure"] = expert_unsure(Path(args.expert_items))
    T = {"families": pd.DataFrame(fam_rows), "citations": pd.DataFrame(cite_rows), "deciles": pd.DataFrame(dec_rows),
         "thirds": pd.DataFrame(third_rows), "statement": pd.DataFrame(stmt_rows),
         "length_position": pd.DataFrame(lp_rows), "difficulty": pd.DataFrame(diff_rows), "logistic": lg,
         "mix": pd.DataFrame(mix), "context": pd.DataFrame(ctx_rows), "pairs": pairs,
         "plumbing": pd.DataFrame(plumb), "fill": pd.DataFrame(fill), "five_judges": pd.DataFrame(five_rows)}
    for k, v in T.items():
        v.to_csv(out / f"{k}.csv", index=False)
    S["families_covered"] = {f: FAMILY_TEXT[f] for f in FAMILY_ORDER}
    mm = moves_cons["mathlib"]
    S["top_words_in_other"] = mm.loc[mm["family"] == "other", "word"].value_counts().head(15).to_dict()
    S["seconds"] = round(time.time() - t0, 1)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    if not args.no_figures:
        draw(T, out)
    (out / "REPORT.md").write_text(report(T, S, args))
    print(f"done in {time.time() - t0:.0f} s")
    return S


def _md(df: pd.DataFrame, cols: list[str], fmt: int = 3) -> str:
    df = df[[c for c in cols if c in df.columns]]
    def cell(v):
        if isinstance(v, (float, np.floating)):
            return "" if v != v else f"{v:.{fmt}f}"
        return str(v)
    lines = ["| " + " | ".join(df.columns) + " |", "|" + "---|" * len(df.columns)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(lines)


def _fmt_ci(row, est, lo, hi, fmt=".2f") -> str:
    return f"{row[est]:{fmt}} [{row[lo]:{fmt}}, {row[hi]:{fmt}}]"


def report(T: dict, S: dict, args) -> str:
    """Plain-language REPORT.md built from the tables in T and the summary S."""
    f = T["families"]
    fm = f[(f.corpus == "mathlib")]
    cmd = ("PYTHONPATH=src python -m markov_lean.move_triggers --cases-root <case_labels>/results "
           f"--n-boot {args.n_boot} --n-boot-logit {args.n_boot_logit} --seed {args.seed}")
    out = [
        "# What triggers moves between areas, and where the judges disagree",
        "",
        "Analysis of existing labels only (no new model calls). Draft numbers for the appendix; every interval is a "
        f"95% bootstrap interval over proofs ({args.n_boot} resamples; the same resamples are used for every label "
        "source, so comparisons between judges are paired).",
        "",
        "## Terms",
        "",
        "- **Consensus label**: the two-digit Mathematics Subject Classification (MSC 2020) code on which both "
        "Claude judges (Haiku 5.5 and Sonnet 5.5) agree for a proof step's goal. Steps where they disagree are dropped.",
        "- **Move**: a pair of consecutive labelled steps in one proof, credited to the tactic that produced the first. "
        "A **switch** is a move whose two areas differ.",
        "- **Ratio**: observed switch rate divided by the rate expected if the same labels were shuffled within each "
        "proof (the paper's raw coherence ratio). Below 1 means the proof stays in an area longer than chance.",
        "- **Lasting move**: a switch after which the proof never returns to the area it left; a **detour** returns. "
        f"Only switches with at least {HORIZON} labelled steps after them count (eligible switches).",
        "- **Tactic family**: " + "; ".join(f"{k}: {v}" for k, v in S["families_covered"].items()) + ".",
        "- **Boundary step**: a step whose nearest consensus neighbours before and after carry different areas; "
        "an **interior step** has the same area on both sides.",
        "",
        "## A. Which tactics trigger moves",
        "",
        _md(fm[fm.source == "consensus"], ["family", "moves", "share_of_moves", "switch_rate", "ratio", "ratio_lo",
                                          "ratio_hi", "eligible_switches", "lasting_share", "lasting_lo",
                                          "lasting_hi", "shuffle_lasting_share"]),
        "",
        "Same table with each Claude judge alone:",
        "",
        _md(fm[fm.source != "consensus"], ["source", "family", "ratio", "ratio_lo", "ratio_hi", "lasting_share"]),
        "",
    ]
    if len(T["citations"]):
        c = T["citations"]
        out += ["### Cross-area lemma citations (Mathlib)", "",
                _md(c[(c.source == "consensus")], ["family", "citation", "moves", "switch_rate", "ratio", "ratio_lo",
                                                  "ratio_hi", "switches_citing_destination", "lasting_share"]), ""]
    d = T["deciles"]
    out += ["### Position in the proof", "",
            _md(d[d.source == "consensus"], ["corpus", "decile", "moves", "ratio", "ratio_lo", "ratio_hi"]), "",
            _md(T["thirds"][T["thirds"].source == "consensus"], ["corpus", "third", "ratio", "ratio_lo", "ratio_hi",
                                                                 "lasting_share", "shuffle_lasting_share"]), "",
            "Share of steps in the statement's own area, by decile (shuffle is the same labels shuffled):", "",
            _md(T["statement"][(T["statement"].source == "consensus")], ["corpus", "decile", "in_statement_area",
                                                                          "lo", "hi", "shuffle"]), ""]
    if "lasting_direction" in S:
        out += ["Direction of lasting moves and detours relative to the statement's area (Mathlib): `"
                + json.dumps(_jsonable(S["lasting_direction"])) + "`", ""]
    lp = T["length_position"]
    out += ["## B. Length and difficulty", "",
            _md(lp[(lp.source == "consensus")], ["corpus", "labelled_length", "third", "proofs", "ratio", "ratio_lo",
                                                 "ratio_hi"]), "",
            "Difficulty proxies, ratio within terciles after standardising for labelled length (Mathlib):", "",
            _md(T["difficulty"][T["difficulty"].source == "consensus"], ["proxy", "tercile", "proofs", "ratio_raw",
                                                                         "ratio_length_std", "ratio_std_lo",
                                                                         "ratio_std_hi"]), "",
            "Logistic model of a switch at each move (odds ratios; reference family rewrite, reference third early; "
            f"proof-cluster bootstrap, {args.n_boot_logit} resamples):", "",
            _md(T["logistic"], ["term", "odds_ratio", "lo", "hi"]), "",
            "Switch-rate gap between each research project and Mathlib, split into tactic mix and within-family rates "
            "(Kitagawa-Oaxaca-Blinder):", "",
            _md(T["mix"], ["project", "gap", "mix", "mix_lo", "mix_hi", "within", "within_lo", "within_hi", "ratio",
                           "ratio_mathlib_mix_pred", "ratio_minus_pred", "ratio_minus_pred_lo",
                           "ratio_minus_pred_hi"]), "",
            "## C. Where the judges disagree", "",
            _md(T["context"], ["corpus", "context", "steps", "disagree", "lo", "hi"]), ""]
    for name, cs in S["corpora"].items():
        dd = cs.get("disagreement", {})
        if dd:
            out.append(f"- **{name}**: boundary/interior relative risk `{json.dumps(_jsonable(dd['rr_boundary_interior']))}`; "
                       f"split `{json.dumps(_jsonable(dd['split']))}`; clustering `{json.dumps(_jsonable(dd['clustering']))}`")
    out += ["", "Area pairs (Mathlib): `" + json.dumps(_jsonable(S.get("pairs", {}))) + "`", "",
            _md(T["pairs"].head(15), ["pair", "disagreements", "switches", "share_disagreements", "share_switches"]),
            "", "Plumbing lemmas and disagreement (Mathlib):", "",
            _md(T["plumbing"], ["grouping", "value", "steps", "disagree", "lo", "hi", "share_at_boundary"]), "",
            "What the coherence ratio becomes when disagreeing steps are kept and filled in different ways (Mathlib):", "",
            _md(T["fill"], ["treatment", "proofs", "switch_rate", "shuffle_rate", "rho", "lo", "hi"]), "",
            "Panels with the hosted judges (research projects):", "",
            _md(T["five_judges"], ["corpus", "panel", "context", "steps", "judges_per_step", "all_judges_agree",
                                   "all_agree_lo", "all_agree_hi", "other_judges_disagree", "other_lo", "other_hi",
                                   "other_rr_boundary_interior", "other_rr_lo", "other_rr_hi"]), "",
            "Expert 'unsure' answers by item type (speculative, small samples): `"
            + json.dumps(_jsonable(S.get("expert_unsure", []))) + "`", "",
            "## Reproduce", "", "```", cmd, "```", "",
            "Tomorrow's one-goal labels plug in with "
            "`--extra-judges mathlib=results/one_goal/<model>/labels.parquet`, which adds a panel of the Claude pair "
            "plus that judge at boundaries and in run interiors.", ""]
    return "\n".join(out)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    if isinstance(o, np.ndarray):
        return [_jsonable(v) for v in o.tolist()]
    if isinstance(o, float) and o != o:
        return None
    return o


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--cases-root", default="data/repro/case_labels/results", help="folder holding cases/<name>/api and pfr/api")
    ap.add_argument("--nim-root", default=None, help="folder holding <model>/{ai,human,mixed}/labels.parquet "
                                                     "(default: <cases-root>/ai_vs_human_nim)")
    ap.add_argument("--mathlib-labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--mathlib-steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--mathlib-premises", default="data/repro/premise_labels.parquet")
    ap.add_argument("--expert-items", default="results/calibration/expert/items.csv")
    ap.add_argument("--projects", nargs="*", default=list(PROJECTS))
    ap.add_argument("--extra-judges", nargs="*", default=None, metavar="CORPUS=LABELS.parquet",
                    help="extra label tables to compare with the Claude pair at boundaries and in run interiors, "
                         "e.g. mathlib=results/one_goal/<model>/labels.parquet")
    ap.add_argument("--out", default="results/robustness/move_triggers")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--n-boot-logit", type=int, default=200)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-figures", action="store_true")
    a = ap.parse_args(argv)
    if a.nim_root is None:
        a.nim_root = str(Path(a.cases_root) / "ai_vs_human_nim")
    run(a)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
