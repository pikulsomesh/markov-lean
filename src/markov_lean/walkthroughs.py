"""Annotated proof walkthroughs for the case studies: the paper's appendix and the website's Case Studies tab.

For every case study (RH, Navier–Stokes, Euler, sphere packing, PNT+, Carleson, PFR) this module picks a few
proofs by a fixed rule, lays each one out step by step with every judge's area label, marks where the area
switches, and writes

* ``<site>/<case>.json`` and ``<site>/index.json`` for the website (schema in docs/walkthroughs.md),
* ``<tex>/appendix_case_studies.tex``, ``<tex>/main_case_studies.tex`` and figure-ready CSV tables for the paper.

Nothing here calls an API: labels are the judges' existing ``labels.parquet`` files.

    python -m markov_lean.walkthroughs export --bundle DIR --site site-data/case-studies --tex paper-cases
    python -m markov_lean.walkthroughs export --premise ...   # cloud preview: premise labels stand in for judges

``--bundle DIR`` is a folder laid out like the Mac's repository (``results/ai_vs_human_nim/<model>/<side>/``,
``results/cases/<case>/api/``, ``results/pfr/api/``, ``data/cases/nim/``); every ``labels.parquet`` under it
is read, and each label row's case is the ``proof_id`` prefix before ``:``. Steps (tactics and goal states) come
from the bundle's steps tables or, for RH, Navier–Stokes and Euler, from ``results/cases/<case>/csv``.

Selection rule (``select``), per case, applied to the primary judge's labels (Step where it labelled the case,
else the Claude Haiku-Sonnet agreement, then the rest of ``PRIMARY_ORDER``). A proof's length is its number of
labelled steps, its switch rate is switches per move between consecutive labelled steps. The pool is the proofs
that every *covering* judge (one that labelled at least half of the primary judge's proofs) labelled, if there are
at least ``min_pool``, else those two judges labelled, else all; within it, proofs of 4 to 60 labelled steps and at
most 100 steps in all. Roles, taken in this order, each proof used once:

1. ``typical``: 6 to 20 labelled steps; switch rate nearest the case's median per-proof switch rate (whole case,
   all lengths), then length nearest the pool's median length. In six of the seven cases the median is 0: most proofs stay in one area.
2. ``typical_switching``: the same among proofs with at least one switch, against the median switch rate of all
   the case's switching proofs.
3. ``long_coherent``: length at least max(12, the pool's 90th percentile); lowest switch rate, then longest.
4. ``frequent_switcher``: 10 to 40 labelled steps; highest switch rate, then most switches.
5. ``back_and_forth``: 8 to 40 labelled steps; most returns (a switch A -> B followed at once by B -> A), then
   highest switch rate. RH's case-level ratio is the highest of the seven; this role shows the pattern behind it.

Every remaining tie goes to the smallest SHA-1 of the ``proof_id``, so no proof is chosen by hand.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from . import msc

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = "case-walkthrough/v1"

CASES: dict[str, dict] = {
    "rh": {"title": "Riemann hypothesis", "long_title": "The Riemann hypothesis and GRH for Dirichlet L-functions",
           "authorship": "mixed", "config": "rh"},
    "navier_stokes": {"title": "Navier–Stokes", "long_title": "Navier–Stokes (OpenAI NavierStokesAndEuler)",
                      "authorship": "ai", "config": "navier_stokes"},
    "euler": {"title": "Euler", "long_title": "Euler equations (OpenAI NavierStokesAndEuler)",
              "authorship": "ai", "config": "euler"},
    "sphere_packing": {"title": "Sphere packing", "long_title": "Sphere packing in dimension 8",
                       "authorship": "human", "config": "sphere_packing"},
    "pnt": {"title": "PNT+", "long_title": "The Prime Number Theorem and more (PNT+)",
            "authorship": "human", "config": "pnt"},
    "carleson": {"title": "Carleson", "long_title": "Carleson's theorem", "authorship": "human",
                 "config": "carleson"},
    "pfr": {"title": "PFR", "long_title": "The polynomial Freiman–Ruzsa conjecture", "authorship": "human",
            "config": "pfr"},
}
AUTHORSHIP_TEXT = {"ai": "AI-written", "human": "human-written", "mixed": "mixed authorship"}

# judge ids -> display names; judges that failed the gold gate (MiniMax) or were not counted (Mistral) are left out
JUDGE_PATTERNS = [("step", "Step"), ("nemotron", "Nemotron"), ("glm", "GLM"), ("claude-haiku", "Claude Haiku"),
                  ("claude-sonnet", "Claude Sonnet"), ("minimax", "MiniMax"), ("mistral", "Mistral"),
                  ("qwen", "Qwen"), ("premise", "Premise")]
DEFAULT_JUDGES = ["Step", "Nemotron", "GLM", "Claude Haiku", "Claude Sonnet"]
CLAUDE = "Claude"   # steps where Claude Haiku and Claude Sonnet agree (`judge.consensus`), as in the Claude case runs
PRIMARY_ORDER = ["Step", CLAUDE, "Nemotron", "GLM", "Claude Sonnet", "Claude Haiku", "Premise"]

ROLES = ["typical", "typical_switching", "long_coherent", "frequent_switcher", "back_and_forth"]
ROLE_LABEL = {
    "typical": "Typical proof (switch rate nearest the case median)",
    "typical_switching": "Typical proof among those that switch",
    "long_coherent": "Long proof that stays in few areas",
    "frequent_switcher": "Proof that switches often",
    "back_and_forth": "Proof that moves back and forth between two areas",
}
ROLE_SHORT = {"typical": "Typical", "typical_switching": "Typical switching", "long_coherent": "Long, coherent", "frequent_switcher": "Frequent switcher",
              "back_and_forth": "Back and forth"}

MIN_STAT_PROOFS = 50
GOAL_CHARS = 800
STATE_CHARS = 4000
TACTIC_CHARS = 2000


@dataclass
class Rule:
    min_len: int = 4
    max_len: int = 60
    max_steps: int = 100   # all steps, labelled or not, so a walkthrough stays readable
    min_pool: int = 30
    typical: tuple[int, int] = (6, 20)
    long_min: int = 12
    long_quantile: float = 0.9
    switcher: tuple[int, int] = (10, 40)
    back_forth: tuple[int, int] = (8, 40)
    roles: list[str] = field(default_factory=lambda: list(ROLES))


# --------------------------------------------------------------------------- labels


def judge_display(raw: str) -> str:
    s = str(raw).lower()
    for pat, name in JUDGE_PATTERNS:
        if pat in s:
            return name
    return str(raw)


def case_of(proof_id: pd.Series) -> pd.Series:
    return proof_id.astype(str).str.split(":", n=1).str[0]


def read_labels(path: str | Path) -> pd.DataFrame:
    """One ``labels.parquet`` (``proof_id, step, judge, msc, confidence``) as step-level rows
    ``case, proof_id, step, judge, area`` (proof-level rows, step -1, and invalid codes dropped)."""
    p = Path(path)
    d = pd.read_parquet(p) if p.suffix == ".parquet" else pd.read_csv(p, dtype=str)
    if d.empty:
        return pd.DataFrame(columns=["case", "proof_id", "step", "judge", "area"])
    d = d[pd.to_numeric(d["step"], errors="coerce").fillna(-1).astype(int) >= 0].copy()
    d["step"] = d["step"].astype(int)
    d["area"] = d["msc"].map(msc.normalize)
    d = d[d["area"].notna()]
    d["judge"] = d["judge"].map(judge_display)
    d["proof_id"] = d["proof_id"].astype(str)
    d["case"] = case_of(d["proof_id"])
    return d.drop_duplicates(["proof_id", "step", "judge"])[["case", "proof_id", "step", "judge", "area"]]


LABEL_DIRS = {"ai", "human", "mixed", "api"}   # raw judge output; work*/ folders hold derived tables


def discover_labels(bundle: str | Path) -> list[Path]:
    b = Path(bundle)
    return sorted(p for p in b.rglob("labels.parquet") if p.parent.name in LABEL_DIRS)


def premise_labels(case: str, root: Path = ROOT) -> pd.DataFrame:
    """Premise-folder labels of an exact CSV export (``free_labels.csv``: ``premise_area``) as a stand-in judge."""
    f = root / "results" / "cases" / case / "csv" / "free_labels.csv"
    if not f.exists():
        return pd.DataFrame(columns=["case", "proof_id", "step", "judge", "area"])
    d = pd.read_csv(f, dtype={"proof_id": str, "premise_area": str}, usecols=["proof_id", "step", "premise_area"],
                    keep_default_na=False)
    d = d[d["premise_area"] != ""]
    d["area"] = d["premise_area"].map(msc.normalize)
    d = d[d["area"].notna()]
    return d.assign(case=case, judge="Premise")[["case", "proof_id", "step", "judge", "area"]]


def all_labels(paths: list[Path], judges: list[str] | None) -> pd.DataFrame:
    frames = [read_labels(p) for p in paths]
    lab = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame(
        columns=["case", "proof_id", "step", "judge", "area"])
    if judges:
        lab = lab[lab["judge"].isin(judges)]
    return lab.drop_duplicates(["proof_id", "step", "judge"]).reset_index(drop=True)


# --------------------------------------------------------------------------- per-proof statistics


def sequences(lab: pd.DataFrame) -> dict[str, list[tuple[int, str]]]:
    """``proof_id -> [(step, area), ...]`` in step order, for one judge."""
    lab = lab.sort_values(["proof_id", "step"], kind="stable")
    out: dict[str, list[tuple[int, str]]] = {}
    for pid, s, a in zip(lab["proof_id"], lab["step"], lab["area"]):
        out.setdefault(pid, []).append((int(s), str(a)))
    return out


def seq_stats(areas: list[str]) -> dict:
    n = len(areas)
    moves = max(n - 1, 0)
    sw = sum(areas[i] != areas[i + 1] for i in range(n - 1))
    ret = sum(areas[i] != areas[i + 1] and areas[i + 2] == areas[i] for i in range(n - 2))
    if n >= 2:
        counts = pd.Series(areas).value_counts().to_numpy(float)
        shuffle = 1.0 - float((counts * (counts - 1)).sum()) / (n * (n - 1))
    else:
        shuffle = float("nan")
    return {"n_labelled": n, "n_moves": moves, "n_switches": int(sw), "n_returns": int(ret),
            "switch_rate": sw / moves if moves else float("nan"), "shuffle_rate": shuffle,
            "n_areas": len(set(areas))}


def proof_table(seqs: dict[str, list[tuple[int, str]]]) -> pd.DataFrame:
    rows = [{"proof_id": pid, **seq_stats([a for _, a in s])} for pid, s in seqs.items()]
    return pd.DataFrame(rows, columns=["proof_id", "n_labelled", "n_moves", "n_switches", "n_returns",
                                       "switch_rate", "shuffle_rate", "n_areas"])


def ratio_ci(a: np.ndarray, b: np.ndarray, n_boot: int = 2000, seed: int = 0) -> list[float]:
    """95% bootstrap interval over proofs of mean switch rate / mean shuffle rate (as `ai_cases.ratio_ci`)."""
    if len(a) < 2:
        return [float("nan"), float("nan")]
    rng = np.random.default_rng(seed)
    r = np.empty(n_boot)
    for k in range(0, n_boot, 200):
        idx = rng.integers(0, len(a), (min(200, n_boot - k), len(a)))
        r[k:k + len(idx)] = a[idx].mean(1) / b[idx].mean(1)
    return [float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))]


def shuffled_return_share(seqs: dict[str, list[tuple[int, str]]], n_perm: int = 50, seed: int = 0) -> float:
    """Returns per switch when each proof's labels are shuffled within the proof (pooled, mean over draws)."""
    rng = np.random.default_rng(seed)
    tot_ret = tot_sw = 0
    lists = [np.array([a for _, a in s]) for s in seqs.values() if len(s) >= 3]
    for _ in range(n_perm):
        for arr in lists:
            p = rng.permutation(arr)
            sw = p[:-1] != p[1:]
            tot_sw += int(sw.sum())
            tot_ret += int((sw[:-1] & (p[2:] == p[:-2])).sum())
    return tot_ret / tot_sw if tot_sw else float("nan")


def case_stats(seqs: dict[str, list[tuple[int, str]]], n_boot: int = 2000, seed: int = 0) -> dict:
    pt = proof_table(seqs)
    pt = pt[pt["n_labelled"] >= 2]
    if pt.empty:
        return {}
    a, b = pt["switch_rate"].to_numpy(float), pt["shuffle_rate"].to_numpy(float)
    sw, ret = int(pt["n_switches"].sum()), int(pt["n_returns"].sum())
    pairs: dict[tuple[str, str], int] = {}
    for s in seqs.values():
        ar = [x for _, x in s]
        for i in range(len(ar) - 1):
            if ar[i] != ar[i + 1]:
                k = tuple(sorted((ar[i], ar[i + 1])))
                pairs[k] = pairs.get(k, 0) + 1
    top = sorted(pairs.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    return {
        "proofs": int(len(pt)), "labelled_steps": int(pt["n_labelled"].sum()),
        "switch_rate": float(a.mean()), "shuffle": float(b.mean()), "ratio": float(a.mean() / b.mean()) if b.mean() > 0 else float("nan"),
        "ratio_ci": ratio_ci(a, b, n_boot, seed),
        "median_proof_switch_rate": float(np.median(a)), "median_length": float(pt["n_labelled"].median()),
        "share_with_switch": float((pt["n_switches"] > 0).mean()),
        "return_share": ret / sw if sw else float("nan"),
        "return_share_shuffled": shuffled_return_share(seqs, seed=seed),
        "top_pairs": [{"areas": list(k), "count": int(v), "share": v / sw if sw else float("nan")} for k, v in top],
    }


# --------------------------------------------------------------------------- selection


def _h(pid: str) -> str:
    return hashlib.sha1(pid.encode()).hexdigest()


def covering_judges(lab: pd.DataFrame, judges: list[str], primary: str, share: float = 0.5) -> list[str]:
    """Judges that labelled at least ``share`` of the primary judge's proofs (a partial run, such as GLM's
    human side, does not shrink the pool)."""
    prim = set(lab.loc[lab["judge"] == primary, "proof_id"])
    out = []
    for j in judges:
        have = set(lab.loc[lab["judge"] == j, "proof_id"])
        if prim and len(have & prim) >= share * len(prim):
            out.append(j)
    return out


def pool_ids(lab: pd.DataFrame, judges: list[str], min_pool: int) -> tuple[set[str], str]:
    """Proofs every judge in ``judges`` labelled, falling back to two judges, then to all labelled proofs."""
    lab = lab[lab["judge"].isin(judges)]
    by = lab.groupby("proof_id")["judge"].nunique()
    k = len(judges)
    if k >= 2:
        full = set(by[by >= k].index)
        if len(full) >= min_pool:
            return full, f"proofs labelled by all {k} covering judges ({', '.join(judges)})"
        two = set(by[by >= 2].index)
        if len(two) >= min_pool:
            return two, "proofs labelled by at least two judges"
    return set(by.index), "all labelled proofs" + (f" ({judges[0]})" if k == 1 else "")


def select(pt: pd.DataFrame, pool: set[str], rule: Rule, n_steps: dict[str, int] | None = None) -> list[tuple[str, str]]:
    """``[(role, proof_id), ...]`` by the rule in the module docstring. ``pt`` is the primary judge's
    `proof_table` for the whole case (its median switch rate is the case's)."""
    case_median = float(pt.loc[pt["n_labelled"] >= 2, "switch_rate"].median())
    p = pt[pt["proof_id"].isin(pool) & pt["n_labelled"].between(rule.min_len, rule.max_len)].copy()
    if n_steps is not None:
        p = p[p["proof_id"].map(lambda x: n_steps.get(x, 0) <= rule.max_steps)]
    if p.empty:
        return []
    sw_all = pt[(pt["n_labelled"] >= 2) & (pt["n_switches"] > 0)]
    switch_median = float(sw_all["switch_rate"].median()) if len(sw_all) else float("nan")
    p["h"] = p["proof_id"].map(_h)
    med_len = float(p["n_labelled"].median())
    chosen: list[tuple[str, str]] = []
    used: set[str] = set()

    def take(role: str, d: pd.DataFrame, by: list[str], asc: list[bool]) -> None:
        d = d[~d["proof_id"].isin(used)]
        if d.empty:
            return
        pid = d.sort_values(by + ["h"], ascending=asc + [True], kind="stable")["proof_id"].iloc[0]
        chosen.append((role, pid))
        used.add(pid)

    for role in rule.roles:
        if role == "typical":
            d = p[p["n_labelled"].between(*rule.typical)].assign(
                d1=lambda x: (x["switch_rate"] - case_median).abs(), d2=lambda x: (x["n_labelled"] - med_len).abs())
            take(role, d, ["d1", "d2"], [True, True])
        elif role == "typical_switching":
            d = p[p["n_labelled"].between(*rule.typical) & (p["n_switches"] > 0)].assign(
                d1=lambda x: (x["switch_rate"] - switch_median).abs(), d2=lambda x: (x["n_labelled"] - med_len).abs())
            take(role, d, ["d1", "d2"], [True, True])
        elif role == "long_coherent":
            lo = max(rule.long_min, float(p["n_labelled"].quantile(rule.long_quantile)))
            take(role, p[p["n_labelled"] >= lo], ["switch_rate", "n_labelled"], [True, False])
        elif role == "frequent_switcher":
            take(role, p[p["n_labelled"].between(*rule.switcher)], ["switch_rate", "n_switches"], [False, False])
        elif role == "back_and_forth":
            d = p[p["n_labelled"].between(*rule.back_forth) & (p["n_returns"] > 0)]
            take(role, d, ["n_returns", "switch_rate"], [False, False])
    return chosen


# --------------------------------------------------------------------------- steps


def load_case_steps(case: str, proofs: set[str], bundle: Path | None, root: Path = ROOT) -> pd.DataFrame:
    """Steps (``proof_id, step, theorem, file_path, tactic, state_before``) of ``proofs`` in ``case``: the
    bundle's steps tables first, then the repository's CSV export."""
    cols = ["proof_id", "step", "theorem", "file_path", "tactic", "state_before"]
    frames = []
    cands: list[Path] = []
    if bundle is not None:
        b = Path(bundle)
        cands += [b / "results" / "cases" / case / "steps.parquet",
                  b / "results" / "cases" / case / "judge_sample" / "steps.parquet"]
        cands += sorted((b / "data" / "cases" / "nim").glob("*_steps.parquet"))
        if case == "pfr":
            cands += sorted((b / "results" / "pfr").glob("*steps*.parquet"))
    for f in cands:
        if not f.exists():
            continue
        d = pd.read_parquet(f, filters=[("proof_id", "in", sorted(proofs))])
        if len(d):
            frames.append(d[[c for c in cols if c in d.columns]])
    have = set().union(*[set(f["proof_id"]) for f in frames]) if frames else set()
    csv_dir = root / "results" / "cases" / case / "csv"
    if proofs - have and csv_dir.exists():
        need = proofs - have
        for f in sorted(csv_dir.glob("steps_full-*.csv")):
            for ch in pd.read_csv(f, dtype={"proof_id": str, "theorem": str, "file_path": str, "tactic": str,
                                            "state_before": str}, keep_default_na=False, chunksize=20000,
                                  usecols=cols):
                ch = ch[ch["proof_id"].isin(need)]
                if len(ch):
                    frames.append(ch)
    if not frames:
        return pd.DataFrame(columns=cols)
    st = pd.concat(frames, ignore_index=True)
    for c in cols:
        if c not in st.columns:
            st[c] = ""
    st["step"] = st["step"].astype(int)
    for c in ("theorem", "file_path", "tactic", "state_before"):
        st[c] = st[c].fillna("").astype(str)
    st = st.drop_duplicates(["proof_id", "step"]).sort_values(["proof_id", "step"], kind="stable")
    from .case_study import nested_parents

    st = st.reset_index(drop=True)
    st["nested_parent"] = nested_parents(st)
    return st


def step_counts(case: str, bundle: Path | None, root: Path = ROOT) -> dict[str, int]:
    """Number of extracted steps per proof (labelled or not), from the same tables as `load_case_steps`."""
    out: dict[str, int] = {}
    cands: list[Path] = []
    if bundle is not None:
        b = Path(bundle)
        cands += [b / "results" / "cases" / case / "steps.parquet",
                  b / "results" / "cases" / case / "judge_sample" / "steps.parquet"]
        cands += sorted((b / "data" / "cases" / "nim").glob("*_steps.parquet"))
        if case == "pfr":
            cands += sorted((b / "results" / "pfr").glob("*steps*.parquet"))
    for f in cands:
        if f.exists():
            d = pd.read_parquet(f, columns=["proof_id", "step"])
            d = d[d["proof_id"].astype(str).str.startswith(case + ":")]
            for k, v in d.groupby("proof_id")["step"].nunique().items():
                out[str(k)] = max(out.get(str(k), 0), int(v))
    csv = root / "results" / "cases" / case / "csv" / "steps_compact.csv"
    if csv.exists():
        d = pd.read_csv(csv, usecols=["proof_id", "step"], dtype={"proof_id": str})
        for k, v in d.groupby("proof_id")["step"].nunique().items():
            out[str(k)] = max(out.get(str(k), 0), int(v))
    return out


def goal_of(state: str) -> str:
    """The target of the first goal (text after the first ``⊢``), whitespace collapsed."""
    s = str(state or "")
    k = s.find("⊢")
    t = s[k + 1:] if k >= 0 else s
    m = re.search(r"\n\s*\n|\ncase ", t)   # a second goal starts after a blank line or a case tag
    if m:
        t = t[:m.start()]
    return re.sub(r"\s+", " ", t).strip()


def _cut(s: str, n: int) -> tuple[str, bool]:
    s = str(s or "")
    return (s, False) if len(s) <= n else (s[: n - 1] + "…", True)


def repo_info(case: str) -> dict:
    cfg_path = ROOT / "configs" / "cases" / f"{CASES.get(case, {}).get('config', case)}.yaml"
    out = {"repo": None, "rev": None, "src_dir": ""}
    if cfg_path.exists():
        import yaml

        cfg = yaml.safe_load(cfg_path.read_text()) or {}
        out.update(repo=cfg.get("repo"), rev=cfg.get("rev"), src_dir=cfg.get("src_dir", "") or "")
    return out


def file_url(info: dict, file_path: str) -> str | None:
    if not info.get("repo") or not info.get("rev") or not file_path:
        return None
    fp = file_path.lstrip("./")
    return f"{info['repo'].rstrip('/')}/blob/{info['rev']}/{fp}"


def walkthrough(pid: str, role: str, steps: pd.DataFrame, lab: pd.DataFrame, judges: list[str], primary: str,
                case_median: float, info: dict, notes: dict) -> dict:
    st = steps[steps["proof_id"] == pid].sort_values("step")
    L = lab[lab["proof_id"] == pid]
    by_step: dict[int, dict[str, str]] = {}
    for s, j, a in zip(L["step"], L["judge"], L["area"]):
        by_step.setdefault(int(s), {})[j] = a
    prim_seq = [(s, d[primary]) for s, d in sorted(by_step.items()) if primary in d]
    stats = seq_stats([a for _, a in prim_seq])
    prev_primary: str | None = None
    prev_major: str | None = None
    step_notes = {int(k): v for k, v in (notes.get("steps") or {}).items()}
    rows = []
    first = st.iloc[0] if len(st) else None
    all_steps = sorted(set(st["step"].astype(int)) | set(by_step))
    st_idx = {int(r.step): r for r in st.itertuples(index=False)}
    for s in all_steps:
        r = st_idx.get(s)
        labs = {j: by_step.get(s, {}).get(j) for j in judges if by_step.get(s, {}).get(j)}
        vals = list(labs.values())
        if vals:
            cnt = pd.Series(vals).value_counts()
            top = cnt.index[cnt.to_numpy() == cnt.iloc[0]]
            pa = by_step.get(s, {}).get(primary)
            major = pa if pa in set(top) else sorted(top)[0]
            agree = float(cnt.iloc[0] / len(vals))
        else:
            major, agree = None, None
        p_area = by_step.get(s, {}).get(primary)
        sw = bool(p_area and prev_primary and p_area != prev_primary)
        agreed = bool(sw and major and prev_major and major != prev_major
                      and len(vals) >= 2 and agree is not None and agree > 0.5)
        tac, tac_cut = _cut(r.tactic if r is not None else "", TACTIC_CHARS)
        state, st_cut = _cut(r.state_before if r is not None else "", STATE_CHARS)
        goal, _ = _cut(goal_of(r.state_before) if r is not None else "", GOAL_CHARS)
        rows.append({
            "step": int(s), "tactic": tac, "tactic_truncated": tac_cut, "goal": goal, "state": state,
            "state_truncated": st_cut, "nested_parent": bool(getattr(r, "nested_parent", False)) if r is not None else False,
            "labels": labs, "primary_area": p_area, "area": major, "agreement": agree, "n_judges": len(vals),
            "switch": sw, "switch_from": prev_primary if sw else None, "agreed_switch": agreed,
            "note": step_notes.get(int(s)),
        })
        if p_area:
            prev_primary = p_area
        if major:
            prev_major = major
    fp = str(first.file_path) if first is not None else ""
    statement, stmt_cut = _cut(str(first.state_before) if first is not None else "", STATE_CHARS)
    labelled = [x for x in rows if x["labels"]]
    agree_mean = float(np.mean([x["agreement"] for x in labelled if x["n_judges"] >= 2])) if any(
        x["n_judges"] >= 2 for x in labelled) else None
    return {
        "role": role, "role_label": ROLE_LABEL.get(role, role), "proof_id": pid,
        "theorem": str(first.theorem) if first is not None else pid.split(":", 1)[-1],
        "file_path": fp, "url": file_url(info, fp),
        "statement": statement, "statement_truncated": stmt_cut, "goal": goal_of(statement),
        "n_steps": len(rows), "n_labelled": stats["n_labelled"], "n_switches": stats["n_switches"],
        "n_returns": stats["n_returns"], "switch_rate": stats["switch_rate"], "shuffle_rate": stats["shuffle_rate"],
        "areas_visited": sorted({a for _, a in prim_seq}), "case_median_switch_rate": case_median,
        "mean_agreement": agree_mean,
        "summary": notes.get("summary"), "steps": rows,
    }


# --------------------------------------------------------------------------- export


def load_notes(path: str | Path | None) -> dict:
    if not path or not Path(path).exists():
        return {}
    import yaml

    return yaml.safe_load(Path(path).read_text()) or {}


def _clean(o):
    if isinstance(o, float):
        return None if math.isnan(o) else round(o, 4)
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return _clean(float(o))
    if isinstance(o, np.bool_):
        return bool(o)
    return o


def claude_consensus(cl: pd.DataFrame) -> pd.DataFrame:
    h = cl[cl["judge"] == "Claude Haiku"][["proof_id", "step", "area"]]
    s = cl[cl["judge"] == "Claude Sonnet"][["proof_id", "step", "area"]]
    m = h.merge(s, on=["proof_id", "step"], suffixes=("_h", "_s"))
    m = m[m["area_h"] == m["area_s"]]
    return pd.DataFrame({"case": cl["case"].iloc[0] if len(cl) else "", "proof_id": m["proof_id"], "step": m["step"],
                         "judge": CLAUDE, "area": m["area_h"]})


def build_case(case: str, lab: pd.DataFrame, judges: list[str], bundle: Path | None, rule: Rule,
               notes: dict, n_boot: int = 2000) -> dict | None:
    cl = lab[lab["case"] == case]
    present = [j for j in judges if j in set(cl["judge"])]
    if not present:
        return None
    if {"Claude Haiku", "Claude Sonnet"} <= set(present):
        cl = pd.concat([cl, claude_consensus(cl)], ignore_index=True)
    stat_judges = present + ([CLAUDE] if CLAUDE in set(cl["judge"]) else [])
    primary = next((j for j in PRIMARY_ORDER if j in stat_judges), present[0])
    per_judge = {j: sequences(cl[cl["judge"] == j]) for j in stat_judges}
    stats = {j: case_stats(s, n_boot=n_boot) for j, s in per_judge.items()}
    for j in list(stats):   # partial runs (GLM's human side) are too small to describe a case
        if stats[j] and stats[j]["proofs"] < MIN_STAT_PROOFS:
            stats[j] = {"proofs": stats[j]["proofs"], "too_few": True}
    pt = proof_table(per_judge[primary])
    cover = covering_judges(cl, present, primary)
    if primary == CLAUDE:
        cover = [j for j in cover if j != CLAUDE] or ["Claude Haiku", "Claude Sonnet"]
    pool, pool_note = pool_ids(cl, cover, rule.min_pool)
    picks = select(pt, pool, rule, step_counts(case, bundle))
    steps = load_case_steps(case, {p for _, p in picks}, bundle)
    info = repo_info(case)
    case_median = stats[primary].get("median_proof_switch_rate", float("nan"))
    cnotes = (notes or {}).get(case, {}) or {}
    wts = [walkthrough(pid, role, steps, cl, present, primary, case_median, info, cnotes.get(pid, {}) or {})
           for role, pid in picks]
    meta = CASES.get(case, {"title": case, "long_title": case, "authorship": "unknown"})
    codes = sorted({a for w in wts for r in w["steps"] for a in r["labels"].values()}
                   | {a for s in stats.values() for p in s.get("top_pairs", []) for a in p["areas"]})
    return {
        "schema": SCHEMA, "case": case, "title": meta["title"], "long_title": meta["long_title"],
        "authorship": meta["authorship"], "repo": info["repo"], "rev": info["rev"],
        "judges": present, "stat_judges": stat_judges, "primary_judge": primary, "pool": pool_note, "pool_size": len(pool),
        "case_summary": cnotes.get("_case"),
        "selection_rule": selection_text(rule, primary),
        "stats": stats, "areas": {c: msc.short_title(c, with_code=False) for c in codes},
        "area_titles": {c: msc.title(c) for c in codes},
        "walkthroughs": wts,
    }


def selection_text(rule: Rule, primary: str) -> str:
    return (f"Proofs are chosen by a fixed rule on the {primary} judge's labels, never by hand. A proof's length "
            f"is its number of labelled steps and its switch rate is switches per move between consecutive labelled "
            f"steps. The pool is the proofs of {rule.min_len} to {rule.max_len} labelled steps (and at most "
            f"{rule.max_steps} steps in all) that every judge covering the case labelled, falling back to two "
            f"judges, then one, when fewer than {rule.min_pool} qualify. From it we take, in order: the proof of "
            f"{rule.typical[0]} to {rule.typical[1]} labelled steps whose switch rate is nearest the case's median "
            f"(typical); the same among proofs with at least one switch, against the median of switching proofs "
            f"(typical switching); the least-switching, then longest, proof of at least max({rule.long_min}, the "
            f"pool's 90th percentile) labelled steps (long, coherent); the proof of {rule.switcher[0]} to "
            f"{rule.switcher[1]} labelled steps with the highest switch rate (frequent switcher); and the proof of "
            f"{rule.back_forth[0]} to {rule.back_forth[1]} labelled steps with the most immediate returns, a switch "
            f"from area A to B followed at once by B back to A (back and forth). Each proof is used once and "
            f"remaining ties go to the smallest SHA-1 hash of the proof's name.")


def export(lab: pd.DataFrame, cases: list[str], judges: list[str], bundle: Path | None, site: Path,
           tex: Path | None, notes: dict, rule: Rule | None = None, n_boot: int = 2000,
           full_tex: bool = False) -> dict[str, dict]:
    rule = rule or Rule()
    site.mkdir(parents=True, exist_ok=True)
    built: dict[str, dict] = {}
    for c in cases:
        d = build_case(c, lab, judges, bundle, rule, notes, n_boot=n_boot)
        if d is None:
            print(f"{c}: no labels from {', '.join(judges)}; skipped", flush=True)
            continue
        built[c] = _clean(d)
        (site / f"{c}.json").write_text(json.dumps(built[c], ensure_ascii=False, indent=1))
        missing = [w["proof_id"] for w in d["walkthroughs"] if not w["summary"]]
        print(f"{c}: {len(d['walkthroughs'])} walkthroughs ({d['primary_judge']}; {d['pool']}, {d['pool_size']});"
              f" ratio {d['stats'][d['primary_judge']]['ratio']:.3f}"
              + (f"; needs annotation: {', '.join(missing)}" if missing else ""), flush=True)
    index = {"schema": SCHEMA, "cases": [{
        "case": c, "title": d["title"], "long_title": d["long_title"], "authorship": d["authorship"],
        "primary_judge": d["primary_judge"], "judges": d["judges"],
        "ratio": d["stats"][d["primary_judge"]]["ratio"], "ratio_ci": d["stats"][d["primary_judge"]]["ratio_ci"],
        "proofs": d["stats"][d["primary_judge"]]["proofs"], "file": f"{c}.json",
        "walkthroughs": [{"role": w["role"], "proof_id": w["proof_id"], "theorem": w["theorem"]}
                         for w in d["walkthroughs"]]} for c, d in built.items()]}
    (site / "index.json").write_text(json.dumps(_clean(index), ensure_ascii=False, indent=1))
    if tex is not None:
        from .walkthroughs_tex import write_tex

        write_tex(built, tex, full=full_tex)
    return built


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.walkthroughs", description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    e = sub.add_parser("export", help="pick proofs, write site JSON and (with --tex) the paper's LaTeX")
    e.add_argument("--bundle", type=Path, help="folder laid out like the Mac repository (labels.parquet files)")
    e.add_argument("--labels", nargs="*", type=Path, default=[], help="extra labels.parquet files")
    e.add_argument("--premise", action="store_true", help="add premise-folder labels (RH, NS, Euler CSV exports)")
    e.add_argument("--judges", nargs="*", default=None, help=f"judges to use (default {' '.join(DEFAULT_JUDGES)})")
    e.add_argument("--cases", nargs="*", default=list(CASES))
    e.add_argument("--notes", type=Path, default=ROOT / "configs" / "walkthroughs" / "annotations.yaml")
    e.add_argument("--site", type=Path, default=ROOT / "site-data" / "case-studies")
    e.add_argument("--tex", type=Path, default=None)
    e.add_argument("--n-boot", type=int, default=2000)
    e.add_argument("--full-tex", action="store_true",
                   help="walk through all five chosen proofs per case in the LaTeX (default: one, plus a table)")
    a = ap.parse_args(argv)
    paths = (discover_labels(a.bundle) if a.bundle else []) + list(a.labels)
    judges = a.judges or (DEFAULT_JUDGES + (["Premise"] if a.premise else []))
    lab = all_labels(paths, judges)
    if a.premise:
        lab = pd.concat([lab] + [premise_labels(c) for c in a.cases], ignore_index=True)
    print(f"labels: {len(lab):,} step rows from {len(paths)} files; judges "
          f"{', '.join(sorted(set(lab['judge'])))}", flush=True)
    export(lab, a.cases, judges, a.bundle, a.site, a.tex, load_notes(a.notes), n_boot=a.n_boot,
           full_tex=a.full_tex)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
