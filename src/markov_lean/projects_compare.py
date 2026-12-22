"""Mathlib and the research projects compared under one set of rules, and the known bridges of each project.

    python -m markov_lean.projects_compare --cases-root /tmp/macres/results \\
        --mathlib-labels data/pilot3/judge_labels.parquet --mathlib-steps data/pilot3/sample_steps.parquet \\
        --mathlib-premises results/premise-switches/all_proofs/labels.parquet \\
        --out results/robustness/projects_compare

No API call. About 20 to 40 minutes on one core (the within-proof matched ratio builds goal-text matrices
for each project).

The paper's case-study numbers and its Mathlib numbers were computed under different rules: different
judges (the case-study paragraph quotes the Step judge), different length filters (the Mathlib sample has
8 or more tactics per proof by construction, the projects do not), and a different treatment of the exact
extractor's nested blocks (the judges skipped nested parents in the AI-written projects only). Here every
project, Mathlib included, goes through the same rules:

* **Areas**: the consensus of the two Claude judges (Haiku 5.5 and Sonnet 5.5): a step keeps an area only
  where both judges give the same two-digit code of the Mathematics Subject Classification (MSC 2020).
* **Steps**: tactic steps only (step >= 0; step -1, the theorem statement, is left out), and without the
  *nested parents* of `case_study.nested_parents` (a step whose tactic text contains the next step's tactic
  inside a block it opens; the exact extractor records such a block twice). The rule is applied to every
  project, Mathlib included (1.7% of its steps), so the AI-written projects, whose judges skipped these
  steps, and the human-written ones, whose judges labelled them, are now treated alike.
* **Length**: a proof's tactic count is its number of steps after that rule; the main comparison keeps
  proofs with 8 or more tactics, the Mathlib sample's own threshold.

Per project, with 95% intervals that resample proofs (1,000 resamples; Wilson intervals for shares of
proofs):

1. proofs and steps, and the share of steps labelled by both judges on which they agree;
2. the switch rate per move (mean over proofs of the share of consecutive labelled steps that change area),
   the same under a shuffle of each proof's own areas, and their ratio (the raw ratio rho);
3. the within-proof matched switch ratio rho_wp (`ai_cases.rho_wp`, which calls `confound.matched_ratio`):
   adjacent labelled steps against far labelled steps (3 to 10 labelled positions apart) of the same proof
   at matched goal similarity; reported for the paper's two cell definitions (cosine cells, and all three
   similarity measures);
4. prevalence: the share of proofs with two or more labelled steps that switch area at least once;
5. detours and lasting moves (`area_dynamics.detours`): a switch from area A is a detour when the proof
   later comes back to A and a lasting move when it never does, next to the same shares when each proof's
   areas are shuffled;
6. length: the same statistics without the length filter, within tactic-count bins, and standardised to
   Mathlib's mix of tactic-count bins; also each judge alone and the view that keeps nested parents.

Then, for construct validity, the area pairs of each project's lasting moves and detours, where the pairs
that mathematicians expect each project to cross rank, their share relative to Mathlib, and one worked
example (theorem, file, tactic at the switch, cited lemma) for each of the top three lasting-move pairs.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``projects.csv``, ``length_bins.csv``,
``variants.csv``, ``bridges.csv``, ``bridge_examples.csv``, ``projects.{pdf,png}``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
PROJECTS = ["mathlib", "pnt", "carleson", "sphere_packing", "pfr", "navier_stokes", "euler", "rh"]
NAMES = {"mathlib": "Mathlib", "pnt": "PNT+", "carleson": "Carleson", "sphere_packing": "Sphere packing",
         "pfr": "PFR", "navier_stokes": "Navier-Stokes", "euler": "Euler", "rh": "Riemann hypothesis"}
AUTHORSHIP = {"mathlib": "human (library)", "pnt": "human", "carleson": "human", "sphere_packing": "human",
              "pfr": "human", "navier_stokes": "AI", "euler": "AI", "rh": "mixed"}
MIN_TACTICS = 8
TACTIC_BINS = [(1, 7), (8, 11), (12, 15), (16, 31), (32, 10 ** 6)]
BIN_NAMES = ["1-7", "8-11", "12-15", "16-31", "32+"]
# area pairs (unordered) that each project is known to have to cross, with the reason in words
EXPECTED = {
    "pnt": [("11", "30", "number theory and complex analysis (the analytic route to the prime number theorem)")],
    "sphere_packing": [("42", "52", "harmonic analysis and convex and discrete geometry (Fourier side of the "
                                    "linear programming bound)"),
                       ("33", "52", "special functions and convex and discrete geometry"),
                       ("11", "52", "number theory (modular forms) and convex and discrete geometry")],
    "carleson": [("28", "42", "measure and integration and harmonic analysis"),
                 ("26", "42", "real functions and harmonic analysis")],
    "pfr": [("05", "60", "combinatorics and probability (entropy of random variables)"),
            ("05", "94", "combinatorics and information theory (entropy)")],
    "navier_stokes": [("35", "46", "partial differential equations and functional analysis")],
    "euler": [("35", "46", "partial differential equations and functional analysis")],
}


# ----------------------------------------------------------------------------- loading

def _clean_steps(d: pd.DataFrame) -> pd.DataFrame:
    cols = ["proof_id", "step", "theorem", "file_path", "tactic", "state_before"]
    d = d[[c for c in cols if c in d.columns]].copy()
    for c in cols:
        if c not in d.columns:
            d[c] = ""
    d["proof_id"] = d["proof_id"].astype(str)
    d["step"] = pd.to_numeric(d["step"]).astype("int64")
    for c in ("theorem", "file_path", "tactic", "state_before"):
        d[c] = d[c].fillna("").astype(str)
    d = d[d["step"] >= 0].drop_duplicates(KEY).sort_values(KEY, kind="stable").reset_index(drop=True)
    return d[cols]


def _clean_labels(d: pd.DataFrame) -> pd.DataFrame:
    d = d[["proof_id", "step", "judge", "msc"]].copy()
    d["proof_id"] = d["proof_id"].astype(str)
    d["step"] = pd.to_numeric(d["step"]).astype("int64")
    d = d[(d["step"] >= 0) & d["msc"].notna()]
    d["msc"] = d["msc"].astype(str).str.strip().str.zfill(2)
    return d.drop_duplicates(["proof_id", "step", "judge"]).reset_index(drop=True)


def _premise_names(v) -> list[str]:
    if v is None or (isinstance(v, float) and v != v):
        return []
    if isinstance(v, (list, tuple, np.ndarray)):
        return [str(x) for x in v if str(x)]
    s = str(v)
    sep = ";" if ";" in s else " "
    return [x for x in s.split(sep) if x]


def load_project(name: str, cases_root: Path, mathlib: dict) -> dict | None:
    """Steps (tactic steps, all of them, with goal states), the two Claude judges' labels and the cited lemma
    names of one project; ``None`` when the project has no Claude labels."""
    cases_root = Path(cases_root)
    if name == "mathlib":
        steps = pd.read_parquet(mathlib["steps"], columns=["proof_id", "step", "theorem", "file_path", "tactic",
                                                            "state_before"])
        labels = pd.read_parquet(mathlib["labels"])
        prem = None
        if mathlib.get("premises") and Path(mathlib["premises"]).exists():
            p = pd.read_parquet(mathlib["premises"], columns=["proof_id", "step", "cited"])
            prem = p.assign(premises=p["cited"].map(_premise_names))[["proof_id", "step", "premises"]]
    else:
        folder = cases_root / "pfr" if name == "pfr" else cases_root / "cases" / name
        lab_path = folder / "api" / "labels.parquet"
        if not lab_path.exists():
            return None
        labels = pd.read_parquet(lab_path)
        cands = [folder / "pfr_steps.parquet", folder / "steps.parquet", folder / "judge_sample" / "steps.parquet"]
        sp = next((f for f in cands if f.exists()), None)
        if sp is None:
            return None
        steps = pd.read_parquet(sp)
        prem = None
        # the committed case extraction (results/cases/<name>/csv on main) holds the premise table when the
        # label folder (e.g. data/repro/case_labels) does not
        csv_prem = next((f for f in (folder / "csv" / "premises.csv",
                                     Path("results") / folder.relative_to(cases_root) / "csv" / "premises.csv")
                         if f.exists()), None)
        if (folder / "premises.parquet").exists():
            prem = pd.read_parquet(folder / "premises.parquet", columns=["proof_id", "step", "premises"])
        elif csv_prem is not None:
            ids = set(labels["proof_id"].astype(str))
            parts = [ch[ch["proof_id"].isin(ids)] for ch in pd.read_csv(
                csv_prem, usecols=["proof_id", "step", "premises"], dtype=str,
                keep_default_na=False, chunksize=100000)]
            prem = pd.concat(parts, ignore_index=True)
        if prem is not None:
            prem = prem.assign(premises=prem["premises"].map(_premise_names))
    steps = _clean_steps(steps)
    labels = _clean_labels(labels)
    labels = labels[labels["proof_id"].isin(set(steps["proof_id"]))]
    steps = steps[steps["proof_id"].isin(set(labels["proof_id"]))].reset_index(drop=True)
    if prem is not None:
        prem = prem.assign(proof_id=prem["proof_id"].astype(str), step=pd.to_numeric(prem["step"]).astype("int64"))
        prem = prem.drop_duplicates(KEY)
    return {"steps": steps, "labels": labels, "premises": prem}


# ----------------------------------------------------------------------------- one rule for every project

def prepare(steps: pd.DataFrame, labels: pd.DataFrame, *, denest: bool = True) -> pd.DataFrame:
    """The kept tactic steps in (proof, step) order with ``haiku``, ``sonnet`` and ``consensus`` areas (``""``
    when missing), ``nested`` (the step is a nested parent), and ``n_tactics`` (kept steps of the proof)."""
    from .case_study import nested_parents

    st = steps.sort_values(KEY, kind="stable").reset_index(drop=True)
    st = st.assign(nested=nested_parents(st))
    if denest:
        st = st[~st["nested"]].reset_index(drop=True)
    w = _clean_labels(labels).pivot_table(index=KEY, columns="judge", values="msc", aggfunc="first")
    for j, col in ((HAIKU, "haiku"), (SONNET, "sonnet")):
        s = w[j] if j in w.columns else pd.Series(dtype=object)
        st[col] = st.set_index(KEY).index.map(s).to_numpy(object)
        st[col] = st[col].where(pd.notna(st[col]), "").astype(str)
    st["consensus"] = np.where((st["haiku"] == st["sonnet"]) & (st["haiku"] != ""), st["haiku"], "")
    st["n_tactics"] = st.groupby("proof_id")["step"].transform("size").astype(int)
    return st


def label_stats(st: pd.DataFrame) -> dict:
    both = (st["haiku"] != "") & (st["sonnet"] != "")
    return {"steps": int(len(st)), "steps_labelled_by_both": int(both.sum()),
            "consensus_steps": int((st["consensus"] != "").sum()),
            "consensus_share_of_both": float((st["consensus"] != "").sum() / max(both.sum(), 1))}


class ProofStats:
    """Per proof with two or more labelled steps: labelled length ``L``, switch share ``r``, shuffle
    expectation ``e`` (the switch share expected if the proof's own areas were put in random order), whether
    it switches, its tactic count and its area sequence."""

    def __init__(self, st: pd.DataFrame, col: str):
        g = st[st[col] != ""]
        seqs = g.groupby("proof_id", sort=True)[col].apply(list)
        ntac = g.groupby("proof_id", sort=True)["n_tactics"].first()
        keep = seqs.map(len) >= 2
        self.ids = seqs.index[keep].to_numpy()
        self.seqs = [list(s) for s in seqs[keep]]
        self.n_tactics = ntac[keep].to_numpy()
        self.L = np.array([len(s) for s in self.seqs], float)
        self.r = np.array([np.mean([a != b for a, b in zip(s, s[1:])]) for s in self.seqs])
        self.e = np.array([shuffle_expectation(s) for s in self.seqs])
        self.switches = np.array([sum(a != b for a, b in zip(s, s[1:])) for s in self.seqs])
        self.has = (self.switches > 0).astype(float)
        self.P = len(self.seqs)

    def subset(self, mask: np.ndarray) -> "ProofStats":
        new = object.__new__(ProofStats)
        for k in ("ids", "n_tactics", "L", "r", "e", "switches", "has"):
            setattr(new, k, getattr(self, k)[mask])
        new.seqs = [s for s, m in zip(self.seqs, mask) if m]
        new.P = int(mask.sum())
        return new


def shuffle_expectation(seq: list) -> float:
    """Expected share of consecutive pairs that differ when ``seq`` is put in a uniformly random order:
    1 - sum_a c_a (c_a - 1) / (L (L - 1))."""
    L = len(seq)
    if L < 2:
        return float("nan")
    c = np.array(list(Counter(seq).values()), float)
    return float(1 - (c * (c - 1)).sum() / (L * (L - 1)))


def boot_weights(P: int, n_boot: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.multinomial(P, np.full(P, 1 / P), size=n_boot).astype(np.float32) if P else np.zeros((0, 0))


def _q(b) -> list[float]:
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))] if len(b) else [float("nan")] * 2


def wilson(k: float, n: float, z: float = 1.959964) -> list[float]:
    if n <= 0:
        return [float("nan"), float("nan")]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [float(c - h), float(c + h)]


def switch_stats(ps: ProofStats, n_boot: int, seed: int) -> dict:
    """Switch rate, shuffle switch rate, raw ratio and prevalence, with intervals over proofs."""
    if ps.P < 2:
        return {"proofs": ps.P}
    W = boot_weights(ps.P, n_boot, seed)
    n = W.sum(1)
    rate, shuf = W @ ps.r / n, W @ ps.e / n
    k = ps.has.sum()
    return {"proofs": int(ps.P), "labelled_steps": int(ps.L.sum()), "moves": int((ps.L - 1).sum()),
            "switches": int(ps.switches.sum()), "median_labelled_length": float(np.median(ps.L)),
            "median_tactics": float(np.median(ps.n_tactics)),
            "switch_rate": float(ps.r.mean()), "switch_rate_ci": _q(rate),
            "shuffle_rate": float(ps.e.mean()), "shuffle_rate_ci": _q(shuf),
            "ratio": float(ps.r.mean() / ps.e.mean()), "ratio_ci": _q(rate / shuf),
            "prevalence": float(k / ps.P), "prevalence_ci": wilson(k, ps.P),
            "_boot": {"ratio": rate / shuf, "prevalence": (W @ ps.has) / n}}


def tactic_bin(n: np.ndarray) -> np.ndarray:
    out = np.full(len(n), -1)
    for b, (lo, hi) in enumerate(TACTIC_BINS):
        out[(n >= lo) & (n <= hi)] = b
    return out


def standardised(ps: ProofStats, mix: np.ndarray, n_boot: int, seed: int) -> dict:
    """Raw ratio and prevalence with each tactic-count bin weighted by ``mix`` (Mathlib's share of proofs per
    bin) instead of the project's own mix: direct standardisation. Bins the project lacks are dropped and
    the weights renormalised."""
    b = tactic_bin(ps.n_tactics)
    W = boot_weights(ps.P, n_boot, seed)

    def stat(w):
        num = den = prev = tot = 0.0
        for k, wk in enumerate(mix):
            m = b == k
            if wk == 0 or not m.any():
                continue
            n = w[:, m].sum(1) if w.ndim == 2 else m.sum()
            n = np.maximum(n, 1e-9)
            rr = (w[:, m] @ ps.r[m]) / n if w.ndim == 2 else ps.r[m].mean()
            ee = (w[:, m] @ ps.e[m]) / n if w.ndim == 2 else ps.e[m].mean()
            hh = (w[:, m] @ ps.has[m]) / n if w.ndim == 2 else ps.has[m].mean()
            num, den, prev, tot = num + wk * rr, den + wk * ee, prev + wk * hh, tot + wk
        return num / den, prev / tot

    r0, p0 = stat(np.ones(1))
    rb, pb = stat(W)
    return {"ratio": float(r0), "ratio_ci": _q(rb), "prevalence": float(p0), "prevalence_ci": _q(pb)}


# ----------------------------------------------------------------------------- within-proof matched ratio

def rho_wp(st: pd.DataFrame, col: str, proofs: set, n_boot: int, seed: int, log=print) -> dict | None:
    """`ai_cases.rho_wp` on the kept steps of ``proofs`` (unlabelled steps stay in the table as ``""``)."""
    from .ai_cases import rho_wp as _rho

    sub = st[st["proof_id"].isin(proofs)].reset_index(drop=True)
    if sub.empty:
        return None
    return _rho(sub, sub[col], n_boot=n_boot, seed=seed, cells=("headline", "all3"), log=log)


def rho_wp_by_bin(st: pd.DataFrame, col: str, proofs: set, n_boot: int, seed: int, log=print) -> dict:
    """rho_wp (all three similarity measures) within each tactic-count bin: the same pairs, cells and
    `confound.matched_ratio` as `rho_wp`, restricted to the proofs of one bin (``keep``)."""
    from .confound import Pairs, build_matrices, matched_ratio
    from .context_free import proof_bootstrap

    sub = st[st["proof_id"].isin(proofs)].reset_index(drop=True)
    lab = sub[col].replace("", None)
    nlab = lab.notna().groupby(sub["proof_id"]).sum()
    sub = sub[sub["proof_id"].isin(set(nlab.index[nlab >= 2]))].reset_index(drop=True)
    if sub.empty:
        return {}
    M = build_matrices(sub, log)
    pr = Pairs(sub, sub[col].replace("", None).to_numpy(object), M)
    ntac = sub.groupby("proof_id")["n_tactics"].first().reindex(pr.proof_ids).to_numpy()
    pbin = tactic_bin(ntac)
    W = proof_bootstrap(pr.P, n_boot, seed)
    out = {}
    cells = pr.cells("all3")
    for b, nm in enumerate(BIN_NAMES):
        keep = pbin[pr.proof] == b
        if (pbin == b).sum() < 20:
            continue
        r = matched_ratio(pr.switch, pr.lag, cells, pr.proof, pr.P, keep=keep, W=W)
        out[nm] = {"proofs": int((pbin == b).sum()), "ratio_wp": r["ratio_wp"], "ratio_wp_ci": r.get("ratio_wp_ci"),
                   "n_adjacent_matched": r["n_adjacent_matched"]}
    return out


# ----------------------------------------------------------------------------- moves and bridges

def moves_table(st: pd.DataFrame, col: str, proofs: set | None = None) -> pd.DataFrame:
    """One row per switch between consecutive labelled steps: source and destination step and area, whether
    the proof ever comes back to the source area (detour) or not (lasting move), and the tactic at the source
    step (the step whose tactic leads to the next labelled goal)."""
    g = st[st[col] != ""]
    if proofs is not None:
        g = g[g["proof_id"].isin(proofs)]
    rows = []
    for pid, d in g.groupby("proof_id", sort=True):
        a = d[col].tolist()
        s = d["step"].tolist()
        tac = d["tactic"].tolist()
        for i in range(len(a) - 1):
            if a[i] == a[i + 1]:
                continue
            rest = a[i + 1:]
            rows.append({"proof_id": pid, "src_step": int(s[i]), "dst_step": int(s[i + 1]), "src": a[i],
                         "dst": a[i + 1], "kind": "detour" if a[i] in rest else "lasting",
                         "tactic": tac[i], "theorem": d["theorem"].iloc[0], "file_path": d["file_path"].iloc[0],
                         "n_tactics": int(d["n_tactics"].iloc[0])})
    cols = ["proof_id", "src_step", "dst_step", "src", "dst", "kind", "tactic", "theorem", "file_path", "n_tactics"]
    t = pd.DataFrame(rows, columns=cols)
    t["pair"] = [f"{min(a, b)}-{max(a, b)}" for a, b in zip(t["src"], t["dst"])]
    return t


def pair_counts(mv: pd.DataFrame) -> pd.DataFrame:
    """Unordered area pairs with their lasting-move and detour counts, shares and ranks."""
    if mv.empty:
        return pd.DataFrame(columns=["pair", "lasting", "detour", "lasting_share", "detour_share", "lasting_rank",
                                     "detour_rank"])
    t = mv.pivot_table(index="pair", columns="kind", values="src_step", aggfunc="size", fill_value=0)
    for k in ("lasting", "detour"):
        if k not in t.columns:
            t[k] = 0
    t = t[["lasting", "detour"]].reset_index()
    for k in ("lasting", "detour"):
        t[f"{k}_share"] = t[k] / max(t[k].sum(), 1)
        t[f"{k}_rank"] = t[k].rank(ascending=False, method="min").astype(int)
        t.loc[t[k] == 0, f"{k}_rank"] = 0
    t["moves"] = t["lasting"] + t["detour"]
    return t.sort_values(["lasting", "detour"], ascending=False).reset_index(drop=True)


def lemma_like(name: str) -> bool:
    """A cited constant that reads as a lemma (last name component in snake case, such as
    ``Nat.floor_div_eq_div``) rather than a type or definition (``Real``, ``Inv.inv``)."""
    last = str(name).split(".")[-1]
    return bool(last) and last[0].islower() and "_" in last


def pick_example(mv: pd.DataFrame, prem: pd.DataFrame | None) -> dict:
    """One lasting move of a pair, chosen by a fixed rule: prefer a move whose source step cites a lemma (see
    `lemma_like`), then a proof of 8 or more tactics, then the shortest such proof, then the first proof and
    step by name. Lemma-like names are listed first among the cited constants."""
    m = mv.copy()
    if prem is not None and len(m):
        p = prem.set_index(KEY)["premises"]
        m["premises"] = [list(p.get((a, b), [])) for a, b in zip(m["proof_id"], m["src_step"])]
    else:
        m["premises"] = [[] for _ in range(len(m))]
    m["premises"] = [sorted(dict.fromkeys(ps), key=lambda x: not lemma_like(x)) for ps in m["premises"]]
    m["has_lemma"] = m["premises"].map(lambda ps: any(lemma_like(x) for x in ps))
    m["long"] = m["n_tactics"] >= MIN_TACTICS
    m = m.sort_values(["has_lemma", "long", "n_tactics", "proof_id", "src_step"],
                      ascending=[False, False, True, True, True])
    r = m.iloc[0]
    tac = " ".join(str(r["tactic"]).split())
    return {"theorem": r["theorem"], "file": r["file_path"], "step": int(r["src_step"]),
            "move": f"{r['src']} -> {r['dst']}", "tactic": tac[:160] + ("..." if len(tac) > 160 else ""),
            "cited": list(r["premises"])[:4], "proof_tactics": int(r["n_tactics"])}


def bridges(name: str, st: pd.DataFrame, prem, mathlib_pairs: pd.DataFrame | None, top: int = 8) -> dict:
    mv = moves_table(st, "consensus")
    pc = pair_counts(mv)
    if mathlib_pairs is not None and len(pc):
        ml = mathlib_pairs.set_index("pair")
        for k in ("lasting", "detour"):
            base = ml[f"{k}_share"].reindex(pc["pair"]).to_numpy()
            pc[f"{k}_lift_vs_mathlib"] = np.where(base > 0, pc[f"{k}_share"] / np.where(base > 0, base, 1), np.nan)
    expected = []
    for a, b, why in EXPECTED.get(name, []):
        key = f"{min(a, b)}-{max(a, b)}"
        row = pc[pc["pair"] == key]
        r = row.iloc[0].to_dict() if len(row) else {"lasting": 0, "detour": 0, "lasting_share": 0.0,
                                                     "detour_share": 0.0, "lasting_rank": 0, "detour_rank": 0}
        expected.append({"pair": key, "why": why, "lasting": int(r["lasting"]), "detour": int(r["detour"]),
                         "lasting_share": float(r["lasting_share"]), "detour_share": float(r["detour_share"]),
                         "lasting_rank": int(r["lasting_rank"]), "detour_rank": int(r["detour_rank"]),
                         "lasting_lift_vs_mathlib": float(r.get("lasting_lift_vs_mathlib", np.nan)),
                         "pairs_with_lasting": int((pc["lasting"] > 0).sum()),
                         "pairs_with_detour": int((pc["detour"] > 0).sum())})
    lab = st.loc[st["consensus"] != "", "consensus"]
    mix = (lab.value_counts() / max(len(lab), 1))
    area_mix = {a: float(v) for a, v in mix.head(8).items()}
    for a, b, _ in EXPECTED.get(name, []):
        for c in (a, b):
            area_mix.setdefault(c, float(mix.get(c, 0.0)))
    examples = []
    lasting = mv[mv["kind"] == "lasting"]
    for key in pc.sort_values("lasting", ascending=False)["pair"].head(3):
        sel = lasting[lasting["pair"] == key]
        if len(sel):
            examples.append({"pair": key, **pick_example(sel, prem)})
    return {"moves": int(len(mv)), "lasting": int((mv["kind"] == "lasting").sum()),
            "detour": int((mv["kind"] == "detour").sum()), "pairs": pc, "expected": expected,
            "examples": examples, "top": top, "area_mix": area_mix, "consensus_steps": int(len(lab))}


# ----------------------------------------------------------------------------- one project

def analyse(name: str, data: dict, *, n_boot: int, seed: int, rho: bool = True, bins_rho: bool = True,
            log=print) -> dict:
    from .area_dynamics import detours

    out: dict = {"project": name, "name": NAMES[name], "authorship": AUTHORSHIP[name]}
    t0 = time.time()
    st = prepare(data["steps"], data["labels"], denest=True)
    st_nested = prepare(data["steps"], data["labels"], denest=False)
    out["nested_share_of_steps"] = float(st_nested["nested"].mean())
    out["labels"] = label_stats(st)
    out["labels_all_lengths"] = out["labels"]
    long_ids = set(st.loc[st["n_tactics"] >= MIN_TACTICS, "proof_id"])
    out["labels"] = label_stats(st[st["proof_id"].isin(long_ids)])
    ps_all = ProofStats(st, "consensus")
    ps = ps_all.subset(ps_all.n_tactics >= MIN_TACTICS)
    out["main"] = switch_stats(ps, n_boot, seed)
    out["main"]["tactic_proofs"] = int(len(long_ids))
    out["all_lengths"] = switch_stats(ps_all, n_boot, seed)
    out["main"]["detours"] = detours(ps.seqs, n_shuffle=20, n_boot=n_boot, seed=seed) if ps.P else {}
    out["all_lengths"]["detours"] = detours(ps_all.seqs, n_shuffle=20, n_boot=n_boot, seed=seed) if ps_all.P else {}
    # variants: each judge alone; nested parents kept (tactic count and sequences)
    out["variants"] = {}
    for col in ("haiku", "sonnet"):
        p = ProofStats(st, col)
        out["variants"][col] = switch_stats(p.subset(p.n_tactics >= MIN_TACTICS), n_boot, seed)
    pn = ProofStats(st_nested, "consensus")
    out["variants"]["nested_kept"] = switch_stats(pn.subset(pn.n_tactics >= MIN_TACTICS), n_boot, seed)
    # tactic-count bins
    b = tactic_bin(ps_all.n_tactics)
    out["bins"] = {}
    for k, nm in enumerate(BIN_NAMES):
        sub = ps_all.subset(b == k)
        if sub.P >= 10:
            out["bins"][nm] = switch_stats(sub, n_boot, seed)
    out["_ps"] = ps
    log(f"  {name}: switch statistics ({time.time() - t0:.0f}s)")
    if rho:
        r = rho_wp(st, "consensus", set(ps.ids), n_boot, seed, log=log)
        out["rho_wp"] = r
        r_all = rho_wp(st, "consensus", set(ps_all.ids), n_boot, seed, log=log)
        out["rho_wp_all_lengths"] = r_all
        log(f"  {name}: rho_wp ({time.time() - t0:.0f}s)")
        if bins_rho:
            out["rho_wp_bins"] = rho_wp_by_bin(st, "consensus", set(ps_all.ids), n_boot, seed, log=log)
            log(f"  {name}: rho_wp by length ({time.time() - t0:.0f}s)")
    out["_st"] = st
    return out


# ----------------------------------------------------------------------------- tables, report, figure

def _f(x, d=3):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.{d}f}"


def _ci(c, d=3):
    return "" if not c or any(v is None or not np.isfinite(v) for v in c) else f"[{c[0]:.{d}f}, {c[1]:.{d}f}]"


def _pct(x, d=1):
    return "n/a" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{100 * x:.{d}f}%"


def _pci(c, d=1):
    return "" if not c or any(v is None or not np.isfinite(v) for v in c) else \
        f"[{100 * c[0]:.{d}f}, {100 * c[1]:.{d}f}]"


def _rho(r: dict | None, cell: str) -> tuple[float, list]:
    if not r or cell not in r:
        return float("nan"), [float("nan"), float("nan")]
    return r[cell].get("ratio_wp", float("nan")), r[cell].get("ratio_wp_ci") or [float("nan")] * 2


def project_rows(res: dict) -> pd.DataFrame:
    rows = []
    for name, r in res.items():
        if r is None:
            continue
        for view in ("main", "all_lengths"):
            m = r[view]
            d = m.get("detours") or {}
            rho = r.get("rho_wp" if view == "main" else "rho_wp_all_lengths")
            rc, rcc = _rho(rho, "headline")
            ra, rac = _rho(rho, "all3")
            rows.append({
                "project": name, "name": NAMES[name], "authorship": AUTHORSHIP[name],
                "view": "8+ tactics" if view == "main" else "all lengths", "proofs": m.get("proofs"),
                "labelled_steps": m.get("labelled_steps"), "moves": m.get("moves"), "switches": m.get("switches"),
                "median_tactics": m.get("median_tactics"), "median_labelled_length": m.get("median_labelled_length"),
                "consensus_share": (r["labels"] if view == "main" else r["labels_all_lengths"])["consensus_share_of_both"],
                "switch_rate": m.get("switch_rate"), "switch_rate_lo": (m.get("switch_rate_ci") or [None])[0],
                "switch_rate_hi": (m.get("switch_rate_ci") or [None, None])[1],
                "shuffle_rate": m.get("shuffle_rate"), "ratio": m.get("ratio"),
                "ratio_lo": (m.get("ratio_ci") or [None])[0], "ratio_hi": (m.get("ratio_ci") or [None, None])[1],
                "rho_wp_cos": rc, "rho_wp_cos_lo": rcc[0], "rho_wp_cos_hi": rcc[1],
                "rho_wp_all3": ra, "rho_wp_all3_lo": rac[0], "rho_wp_all3_hi": rac[1],
                "rho_wp_coverage": (rho or {}).get("all3", {}).get("coverage"),
                "prevalence": m.get("prevalence"), "prevalence_lo": (m.get("prevalence_ci") or [None])[0],
                "prevalence_hi": (m.get("prevalence_ci") or [None, None])[1],
                "detour_share": (d.get("observed") or {}).get("detour"),
                "detour_lo": (d.get("ci95") or {}).get("detour", [None])[0],
                "detour_hi": (d.get("ci95") or {}).get("detour", [None, None])[1],
                "detour_shuffle": (d.get("shuffle") or {}).get("detour"),
                "immediate_return": (d.get("observed") or {}).get("immediate_return"),
                "immediate_return_shuffle": (d.get("shuffle") or {}).get("immediate_return"),
                "lasting_share": (d.get("observed") or {}).get("lasting_move"),
                "lasting_shuffle": (d.get("shuffle") or {}).get("lasting_move"),
            })
    return pd.DataFrame(rows)


def bin_rows(res: dict) -> pd.DataFrame:
    rows = []
    for name, r in res.items():
        if r is None:
            continue
        for nm, m in r["bins"].items():
            rb = (r.get("rho_wp_bins") or {}).get(nm, {})
            rows.append({"project": name, "name": NAMES[name], "tactics": nm, "proofs": m["proofs"],
                         "ratio": m["ratio"], "ratio_lo": m["ratio_ci"][0], "ratio_hi": m["ratio_ci"][1],
                         "prevalence": m["prevalence"], "prevalence_lo": m["prevalence_ci"][0],
                         "prevalence_hi": m["prevalence_ci"][1], "rho_wp_all3": rb.get("ratio_wp"),
                         "rho_wp_all3_lo": (rb.get("ratio_wp_ci") or [None])[0],
                         "rho_wp_all3_hi": (rb.get("ratio_wp_ci") or [None, None])[1]})
    return pd.DataFrame(rows)


def variant_rows(res: dict) -> pd.DataFrame:
    rows = []
    for name, r in res.items():
        if r is None:
            continue
        views = {"consensus (main)": r["main"], **{k: v for k, v in r["variants"].items()}}
        if r.get("standardised"):
            views["consensus, standardised to Mathlib's length mix"] = r["standardised"]
        for k, m in views.items():
            rows.append({"project": name, "name": NAMES[name], "variant": k, "proofs": m.get("proofs"),
                         "ratio": m.get("ratio"), "ratio_lo": (m.get("ratio_ci") or [None])[0],
                         "ratio_hi": (m.get("ratio_ci") or [None, None])[1], "prevalence": m.get("prevalence"),
                         "prevalence_lo": (m.get("prevalence_ci") or [None])[0],
                         "prevalence_hi": (m.get("prevalence_ci") or [None, None])[1]})
    return pd.DataFrame(rows)


def gap_rows(res: dict) -> pd.DataFrame:
    """Each project minus Mathlib, and the AI-written projects' mean minus the human-written projects' mean
    (projects weighted equally), for the raw ratio and the share of switching proofs; intervals from the
    projects' independent proof bootstraps."""
    rows = []
    for view in ("main", "all_lengths"):
        for stat in ("ratio", "prevalence"):
            b = {n: r[view]["_boot"][stat] for n, r in res.items() if r and "_boot" in r[view]}
            v = {n: r[view][stat] for n, r in res.items() if r and stat in r[view]}
            if "mathlib" in b:
                for n in b:
                    if n == "mathlib":
                        continue
                    rows.append({"view": "8+ tactics" if view == "main" else "all lengths", "statistic": stat,
                                 "comparison": f"{NAMES[n]} - Mathlib", "difference": v[n] - v["mathlib"],
                                 "ci": _q(b[n] - b["mathlib"])})
            ai = [n for n in b if AUTHORSHIP[n] == "AI"]
            hu = [n for n in b if AUTHORSHIP[n] == "human"]
            if ai and hu:
                d = np.mean([v[n] for n in ai]) - np.mean([v[n] for n in hu])
                db = np.mean([b[n] for n in ai], 0) - np.mean([b[n] for n in hu], 0)
                rows.append({"view": "8+ tactics" if view == "main" else "all lengths", "statistic": stat,
                             "comparison": "AI-written mean - human-written mean (projects)", "difference": float(d),
                             "ci": _q(db)})
    t = pd.DataFrame(rows)
    if len(t):
        t["lo"] = [c[0] for c in t["ci"]]
        t["hi"] = [c[1] for c in t["ci"]]
        t = t.drop(columns="ci")
    return t


NO_ORDER_NULL = Path("results/error_persistence/no_order_null.csv")
NO_ORDER_SETTINGS = ("central", "drawn", "strongest", "weakest")


def no_order_band(path: Path = NO_ORDER_NULL) -> tuple[float, float] | None:
    """Mathlib's no-order range for rho_wp (Table 1 of the paper): the lowest 2.5% and highest 97.5% quantile of
    the Claude-consensus null over the three goal-only labellers and the four error settings
    (``markov_lean.no_order_null``).  None when the file is missing."""
    if not Path(path).exists():
        return None
    n = pd.read_csv(path)
    n = n[(n["group"] == "claude") & n["setting"].isin(NO_ORDER_SETTINGS)]
    if not len(n):
        return None
    return float(n["rho_all_q025"].min()), float(n["rho_all_q975"].max())


def draw(tab: pd.DataFrame, out: Path, name: str = "projects", band: tuple[float, float] | None = None) -> list[Path]:
    """Figure: (A) rho_wp and (B) the share of proofs that switch, one row per project.  Rows are grouped by
    who wrote them (Mathlib, human projects, AI projects) with a gap between groups; a legend above the panels names
    the groups, and B's axis fits its data.  ``band`` (default:
    :func:`no_order_band`) is shaded in A as the range rho_wp takes with no order and Mathlib's label errors."""
    if band is None:
        band = no_order_band()
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.ticker

    from . import style

    t = tab[tab["view"] == "8+ tactics"].reset_index(drop=True)
    # v26: row labels use the en dash of the paper's text (Navier–Stokes); the CSV keeps its ASCII name
    t = t.assign(name=t["name"].str.replace("Navier-Stokes", "Navier–Stokes", regex=False))
    colour = {"human (library)": style.ROLE["control"], "human": style.ROLE["baseline"],
              "AI": style.ROLE["result"], "mixed": style.ROLE["context"]}
    key = {"human (library)": "Library", "human": "Human-written",
           "AI": "AI-written", "mixed": "Mixed authorship"}
    order = [k for k in ("human (library)", "human", "mixed", "AI") if k in set(t["authorship"])]
    t = t.assign(_g=t["authorship"].map({k: i for i, k in enumerate(order)})).sort_values("_g", kind="stable")
    # y positions top to bottom, with a half-row gap between authorship groups
    ys, y, prev = [], 0.0, None
    for g in t["_g"]:
        if prev is not None and g != prev:
            y -= 0.5
        ys.append(y)
        y -= 1.0
        prev = g
    ys = np.array(ys)
    gaps = [(ys[i - 1] + ys[i]) / 2 for i in range(1, len(ys)) if t["_g"].iloc[i] != t["_g"].iloc[i - 1]]
    with style.context():
        # not sharey: panel B gets its own row labels (names only; panel A's also give the proof counts)
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.1), layout="constrained",
                                 width_ratios=[1.25, 0.75])
        for ax, (col, lo, hi, scale) in zip(axes, [("rho_wp_all3", "rho_wp_all3_lo", "rho_wp_all3_hi", 1.0),
                                                   ("prevalence", "prevalence_lo", "prevalence_hi", 100.0)]):
            for yi, r in zip(ys, t.itertuples()):
                c, mk = colour[r.authorship]
                v, a, b = getattr(r, col), getattr(r, lo), getattr(r, hi)
                if v is None or not np.isfinite(v):
                    continue
                v, a, b = v * scale, a * scale, b * scale
                ax.errorbar(v, yi, xerr=[[v - a], [b - v]], fmt=mk, color=c, ms=5, capsize=2, lw=1.2)
            for g in gaps:
                ax.axhline(g, color=style.COLORS["gray_light"], lw=0.6)
            ax.tick_params(axis="y", length=0)
        axA, axB = axes
        if band is not None:
            axA.axvspan(band[0], band[1], color=style.COLORS["gray_bg"], lw=0, zorder=0)
        axA.axvline(1.0, **style.REFERENCE_LINE)
        # v21: what the band and the dashed line are is said in the LaTeX caption, not on the panel
        axA.set_xlabel(r"Within-proof matched ratio $\rho_{\mathrm{wp}}$")
        # v21: B's axis fits its data (in steps of 10%) instead of running over the whole 0-100% range
        lo_b = np.nanmin(t["prevalence_lo"].to_numpy(float)) * 100
        hi_b = np.nanmax(t["prevalence_hi"].to_numpy(float)) * 100
        axB.set_xlim(10 * np.floor(lo_b / 10 - 0.2), 10 * np.ceil(hi_b / 10 + 0.2))
        axB.xaxis.set_major_locator(matplotlib.ticker.MultipleLocator(10 if hi_b - lo_b < 45 else 20))
        axB.set_xlabel("Proofs that switch area (%)")
        axA.set_ylim(ys[-1] - 0.6, ys[0] + 0.6)
        axA.set_yticks(ys, [f"{n} ({p:,})" for n, p in zip(t["name"], t["proofs"])])
        axB.set_ylim(axA.get_ylim())
        axB.set_yticks(ys, list(t["name"]))
        # who wrote each group of rows: one legend above the panels instead of text inside B
        from matplotlib.lines import Line2D
        fig.legend([Line2D([], [], marker=colour[k][1], color=colour[k][0], ls="", ms=5) for k in order],
                   [key[k] for k in order], loc="outside upper center", ncol=len(order), frameon=False,
                   handletextpad=0.2, columnspacing=1.2)
        style.panel_labels(axes, xs=[-0.36, -0.06])
        paths = style.save(fig, out / name)
        plt.close(fig)
    return paths


def _tab_main(tab: pd.DataFrame, view: str) -> list[str]:
    L = ["| project | authorship | proofs | median tactics | consensus share | switch rate [95% CI] | shuffle rate | "
         "raw ratio [95% CI] | rho_wp, all three [95% CI] | rho_wp, cosine [95% CI] | switching proofs [95% CI] |",
         "|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in tab[tab["view"] == view].itertuples():
        L.append(f"| {r.name} | {r.authorship} | {r.proofs:,} | {r.median_tactics:.0f} | {_pct(r.consensus_share)} | "
                 f"{_f(r.switch_rate)} {_ci([r.switch_rate_lo, r.switch_rate_hi])} | {_f(r.shuffle_rate)} | "
                 f"{_f(r.ratio, 2)} {_ci([r.ratio_lo, r.ratio_hi], 2)} | {_f(r.rho_wp_all3, 2)} "
                 f"{_ci([r.rho_wp_all3_lo, r.rho_wp_all3_hi], 2)} | {_f(r.rho_wp_cos, 2)} "
                 f"{_ci([r.rho_wp_cos_lo, r.rho_wp_cos_hi], 2)} | {_pct(r.prevalence)} "
                 f"{_pci([r.prevalence_lo, r.prevalence_hi])} |")
    return L


def markdown(S: dict, tab: pd.DataFrame, bins: pd.DataFrame, var: pd.DataFrame, br: dict) -> str:
    L = ["# Mathlib and the research projects under one set of rules", "",
         "Every number below uses the same rules for every project. Areas are the consensus of the two Claude "
         "judges (Haiku 5.5 and Sonnet 5.5): a step keeps a two-digit code of the Mathematics Subject "
         "Classification (MSC 2020) only where both judges give the same code. Only tactic steps count (step -1, "
         "the theorem statement, is left out). The exact extractor used for the research projects records a "
         "nested tactic block twice, once as the parent step and once as each child; these *nested parents* "
         "(`case_study.nested_parents`) are dropped from every project, Mathlib included. A proof's tactic "
         "count is its number of remaining steps, and the main comparison keeps proofs with 8 or more tactics, "
         "the threshold the Mathlib sample was drawn with. Intervals are 95% intervals from 1,000 bootstrap "
         "resamples of proofs (Wilson intervals for shares of proofs). No API call.", "",
         f"Command: `{S['command']}`", "",
         "Terms. A *switch* is a pair of consecutive labelled steps of a proof with different areas. The "
         "*switch rate* is the share of such pairs that switch, averaged over proofs; the *shuffle rate* is the "
         "same share expected if each proof's own areas were put in random order; their quotient is the raw "
         "ratio rho (below 1 when a proof stays in an area longer than its own mix of areas implies). The "
         "*within-proof matched ratio* rho_wp compares adjacent labelled steps with far labelled steps (3 to 10 "
         "labelled positions apart) of the same proof whose goals are equally similar, so it discounts the "
         "plain fact that consecutive goals share most of their text (Equation 2 of the paper; "
         "`ai_cases.rho_wp`, which calls `confound.matched_ratio`). It is reported with cells on all three "
         "similarity measures (the paper's headline) and with cosine cells only. *Switching proofs* is the "
         "share of proofs with two or more labelled steps that switch at least once. A switch from area A is a "
         "*detour* when the proof later comes back to A, and a *lasting move* when it never does.", ""]
    if S.get("missing"):
        L += ["Projects without Claude labels (left out): " + ", ".join(NAMES[m] for m in S["missing"]) +
              ". The Riemann hypothesis project was labelled only by the Step judge, on a sample, so it cannot "
              "enter a comparison that uses the Claude consensus.", ""]
    L += ["## Main findings", ""] + S["text"].get("summary", []) + S["text"].get("bridge_summary", []) + [""]
    L += ["## 1. Like-for-like comparison (8 or more tactics)", ""] + _tab_main(tab, "8+ tactics") + [""]
    L += S["text"]["main"] + [""]
    L += ["## 2. The same without the length filter", "",
          "All proofs with two or more consensus-labelled steps. The Mathlib sample has 8 or more tactics per "
          "proof by construction (before nested parents are dropped), so its row changes little; the projects' "
          "rows change because their many short proofs come back in.", ""] + _tab_main(tab, "all lengths") + [""]
    L += S["text"]["filter"] + [""]
    gp = S["_gaps"]
    if len(gp):
        L += ["Differences with 95% intervals (independent proof bootstraps per project). For the raw ratio a "
              "negative difference means a project keeps its area more than Mathlib (relative to its own mix of "
              "areas); for switching proofs a positive difference means more of its proofs switch at all.", "",
              "| comparison | statistic | 8+ tactics [95% CI] | all lengths [95% CI] |", "|---|---|---|---|"]
        for (comp, stat), g in gp.groupby(["comparison", "statistic"], sort=False):
            cell = {}
            for r in g.itertuples():
                cell[r.view] = (f"{100 * r.difference:+.1f} pts [{100 * r.lo:+.1f}, {100 * r.hi:+.1f}]"
                                if stat == "prevalence" else f"{r.difference:+.3f} [{r.lo:+.3f}, {r.hi:+.3f}]")
            L.append(f"| {comp} | {'switching proofs' if stat == 'prevalence' else 'raw ratio'} | "
                     f"{cell.get('8+ tactics', '')} | {cell.get('all lengths', '')} |")
        L += [""]
    L += ["## 3. The '67-73% vs 38%' sentence", ""] + S["text"]["sentence"] + [""]
    L += ["## 4. Detours and lasting moves (8 or more tactics)", "",
          "| project | switches | detours [95% CI] | detours, shuffle | immediate returns | immediate, shuffle | "
          "lasting moves | lasting, shuffle |", "|---|---|---|---|---|---|---|---|"]
    for r in tab[tab["view"] == "8+ tactics"].itertuples():
        L.append(f"| {r.name} | {r.switches:,} | {_pct(r.detour_share)} {_pci([r.detour_lo, r.detour_hi])} | "
                 f"{_pct(r.detour_shuffle)} | {_pct(r.immediate_return)} | {_pct(r.immediate_return_shuffle)} | "
                 f"{_pct(r.lasting_share)} | {_pct(r.lasting_shuffle)} |")
    L += [""] + S["text"]["detours"] + [""]
    L += ["## 5. Is any gap a matter of proof length?", "",
          "Raw ratio, switching proofs and rho_wp (all three measures) within bins of the tactic count, all "
          "proofs. Bins with fewer than 10 proofs (20 for rho_wp) are left out.", "",
          "| project | tactics | proofs | raw ratio [95% CI] | switching proofs [95% CI] | rho_wp [95% CI] |",
          "|---|---|---|---|---|---|"]
    for r in bins.itertuples():
        L.append(f"| {r.name} | {r.tactics} | {r.proofs:,} | {_f(r.ratio, 2)} {_ci([r.ratio_lo, r.ratio_hi], 2)} | "
                 f"{_pct(r.prevalence)} {_pci([r.prevalence_lo, r.prevalence_hi])} | {_f(r.rho_wp_all3, 2)} "
                 f"{_ci([r.rho_wp_all3_lo, r.rho_wp_all3_hi], 2)} |")
    L += ["", "Each judge alone, the view that keeps nested parents, and each project standardised to Mathlib's "
          "mix of tactic-count bins (8-11, 12-15, 16-31, 32+), all with 8 or more tactics:", "",
          "| project | variant | proofs | raw ratio [95% CI] | switching proofs [95% CI] |", "|---|---|---|---|---|"]
    for r in var.itertuples():
        L.append(f"| {r.name} | {r.variant} | {'' if r.proofs is None or r.proofs != r.proofs else f'{int(r.proofs):,}'} | "
                 f"{_f(r.ratio, 2)} {_ci([r.ratio_lo, r.ratio_hi], 2)} | {_pct(r.prevalence)} "
                 f"{_pci([r.prevalence_lo, r.prevalence_hi])} |")
    L += [""] + S["text"]["length"] + [""]
    L += ["## 6. Known bridges in the case studies", "",
          "Each project has field moves that mathematicians know it must make. For each project, the area pairs "
          "(unordered, so 11-30 counts moves from 11 to 30 and from 30 to 11) of its lasting moves and of its "
          "detours, all proofs with two or more consensus-labelled steps; the share is of that project's "
          "lasting moves (or detours); *lift* is that share over the same pair's share of Mathlib's lasting "
          "moves (above 1: the project crosses this pair more often than Mathlib does). Rank 0 means the pair "
          "never occurs.", ""]
    for name, b in br.items():
        L += [f"### {NAMES[name]} ({b['moves']:,} switches: {b['lasting']:,} lasting moves, {b['detour']:,} detours)", "",
              f"Area mix of its {b['consensus_steps']:,} consensus-labelled steps: "
              + "; ".join(f"{a} {_short(a)} {_pct(v)}" for a, v in b["area_mix"].items()) + ".", ""]
        pc = b["pairs"]
        L += ["| pair | lasting moves | share | lift vs Mathlib | detours | share |", "|---|---|---|---|---|---|"]
        for r in pc.head(b["top"]).itertuples():
            lift = getattr(r, "lasting_lift_vs_mathlib", float("nan"))
            lift_s = _f(lift, 1) if np.isfinite(lift) else "not in Mathlib's lasting moves"
            L.append(f"| {_pair_name(r.pair)} | {r.lasting} | {_pct(r.lasting_share)} | {lift_s} | {r.detour} | "
                     f"{_pct(r.detour_share)} |")
        dt = pc.sort_values("detour", ascending=False).head(5)
        L += ["", "Top detour pairs: " + "; ".join(f"{_pair_name(r.pair)} {r.detour} ({_pct(r.detour_share)})"
                                                  for r in dt.itertuples()) + ".", ""]
        if b["expected"]:
            L += ["Expected bridges:", ""]
            for e in b["expected"]:
                L.append(f"* {_pair_name(e['pair'])} ({e['why']}): {e['lasting']} lasting moves "
                         f"({_pct(e['lasting_share'])}, rank {e['lasting_rank'] or 'none'} of "
                         f"{e['pairs_with_lasting']} pairs, lift "
                         f"{_f(e['lasting_lift_vs_mathlib'], 1) if np.isfinite(e['lasting_lift_vs_mathlib']) else 'n/a (not in Mathlib)'}), "
                         f"{e['detour']} detours ({_pct(e['detour_share'])}, rank {e['detour_rank'] or 'none'} of "
                         f"{e['pairs_with_detour']}).")
            L.append("")
        if b["examples"]:
            L += ["Examples of the top three lasting-move pairs (one each, by a fixed rule: a move whose step cites "
                  "a lemma, in a proof of 8 or more tactics if there is one, the shortest such proof). The tactic "
                  "is the one applied at the last step in the old area; the next labelled goal is in the new area:", ""]
            for e in b["examples"]:
                cited = ", ".join(f"`{c}`" for c in e["cited"]) or "none recorded"
                L.append(f"* {_pair_name(e['pair'])}: `{e['theorem']}` ({e['file']}, {e['proof_tactics']} tactics), "
                         f"step {e['step']}, {e['move']}: tactic `{e['tactic']}`; cited: {cited}.")
            L.append("")
        if S["text"]["bridges"].get(name):
            L += S["text"]["bridges"][name] + [""]
        if name in BRIDGE_NOTES:
            L += [BRIDGE_NOTES[name], ""]
    L += ["## What this does not show", ""] + S["text"]["limits"] + [""]
    return "\n".join(L)


def _short(code: str) -> str:
    from .msc import short_title

    return short_title(code, False)


def _pair_name(key: str) -> str:
    from .msc import short_title

    a, b = key.split("-")
    return f"{a} {short_title(a, False)} / {b} {short_title(b, False)}"


# ----------------------------------------------------------------------------- written conclusions

def conclusions(res: dict, tab: pd.DataFrame, br: dict, gaps: pd.DataFrame | None = None) -> dict:
    """Plain-language sentences from the numbers (kept here so the report always matches the tables)."""
    t8 = tab[tab["view"] == "8+ tactics"].set_index("project")
    ta = tab[tab["view"] == "all lengths"].set_index("project")
    proj = [p for p in t8.index if p != "mathlib"]
    human = [p for p in proj if AUTHORSHIP[p] == "human"]
    ai = [p for p in proj if AUTHORSHIP[p] == "AI"]
    ml = t8.loc["mathlib"] if "mathlib" in t8.index else None

    def rng(ps, col, pct=False, d=2):
        v = [t8.loc[p, col] for p in ps if np.isfinite(t8.loc[p, col])]
        if not v:
            return "n/a"
        f = (lambda x: f"{100 * x:.0f}%") if pct else (lambda x: f"{x:.{d}f}")
        return f(min(v)) if f(min(v)) == f(max(v)) else f"{f(min(v))} to {f(max(v))}"

    main = []
    if ml is not None:
        main.append(
            f"With the same judge, the same steps and the same length filter, Mathlib's raw ratio is "
            f"{_f(ml.ratio, 2)} {_ci([ml.ratio_lo, ml.ratio_hi], 2)} and its rho_wp (all three measures) "
            f"{_f(ml.rho_wp_all3, 2)} {_ci([ml.rho_wp_all3_lo, ml.rho_wp_all3_hi], 2)}. The human-written "
            f"projects give raw ratios of {rng(human, 'ratio')} and rho_wp of {rng(human, 'rho_wp_all3')}; the "
            f"AI-written projects (denested, as every project now is) give raw ratios of {rng(ai, 'ratio')} and "
            f"rho_wp of {rng(ai, 'rho_wp_all3')}. "
            f"Switching proofs: Mathlib {_pct(ml.prevalence)} {_pci([ml.prevalence_lo, ml.prevalence_hi])}, "
            f"human-written projects {rng(human, 'prevalence', True)}, AI-written {rng(ai, 'prevalence', True)}.")
        above = [p for p in proj if np.isfinite(t8.loc[p, "rho_wp_all3_lo"]) and t8.loc[p, "rho_wp_all3_lo"] > 1]
        below = [p for p in proj if np.isfinite(t8.loc[p, "rho_wp_all3_hi"]) and t8.loc[p, "rho_wp_all3_hi"] < 1]
        span = [p for p in proj if p not in above and p not in below and np.isfinite(t8.loc[p, "rho_wp_all3"])]
        main.append(
            "Read for a mathematician: rho_wp below 1 means that, among pairs of goals in one proof that look "
            "equally alike, the two that sit next to each other are less likely to be put in different areas "
            "than two that sit far apart; the proof keeps its area beyond what goal similarity explains. "
            f"rho_wp is below 1 with its whole interval in {', '.join(NAMES[p] for p in below) or 'no project'}; "
            f"its interval includes 1 in {', '.join(NAMES[p] for p in span) or 'no project'}"
            + (f"; it is above 1 in {', '.join(NAMES[p] for p in above)}" if above else "") + ".")
    filt = []
    if ml is not None:
        rows = []
        for p in proj:
            if p in ta.index:
                rows.append(f"{NAMES[p]} {_pct(ta.loc[p, 'prevalence'])} to {_pct(t8.loc[p, 'prevalence'])}")
        filt.append("The length filter matters most for prevalence, because a short proof has few chances to "
                    "switch. Switching proofs, all lengths to 8 or more tactics: " + "; ".join(rows) + ". "
                    f"Mathlib: {_pct(ta.loc['mathlib', 'prevalence'])} to {_pct(ml.prevalence)}.")
    sentence = []
    if ml is not None:
        never = {p: 1 - t8.loc[p, "prevalence"] for p in proj}
        never_all = {p: 1 - ta.loc[p, "prevalence"] for p in proj if p in ta.index}
        sentence.append(
            "The case-study paragraph says that in six of the seven projects 67-73% of proofs never switch "
            "(PFR: 38%). Those figures use the Step judge and every proof length, while Mathlib's 36% (Claude "
            "consensus) comes from a sample of proofs of 8 or more tactics, so the two are not comparable. Under one rule "
            "(Claude consensus, nested parents dropped everywhere):")
        sentence.append("")
        sentence.append("| project | never switch, all lengths | never switch, 8+ tactics |")
        sentence.append("|---|---|---|")
        for p in ["mathlib"] + proj:
            if p in ta.index and p in t8.index:
                sentence.append(f"| {NAMES[p]} | {_pct(1 - ta.loc[p, 'prevalence'])} "
                                f"{_pci([1 - ta.loc[p, 'prevalence_hi'], 1 - ta.loc[p, 'prevalence_lo']])} | "
                                f"{_pct(1 - t8.loc[p, 'prevalence'])} "
                                f"{_pci([1 - t8.loc[p, 'prevalence_hi'], 1 - t8.loc[p, 'prevalence_lo']])} |")
        sentence.append("")
        others = [p for p in proj if p != "pfr"]
        lo = min(never[p] for p in others) if others else float("nan")
        hi = max(never[p] for p in others) if others else float("nan")
        lo_a = min(never_all[p] for p in others if p in never_all) if others else float("nan")
        hi_a = max(never_all[p] for p in others if p in never_all) if others else float("nan")
        sentence.append(
            "Suggested replacement, with the Claude consensus and proofs of 8 or more tactics as for Mathlib: "
            f"\"Among proofs of 8 or more tactics, {_pct(lo, 0)} to {_pct(hi, 0)} of proofs never switch area in "
            f"{', '.join(NAMES[p] for p in others)}, against {_pct(1 - ml.prevalence, 0)} in Mathlib and "
            f"{_pct(never.get('pfr', float('nan')), 0)} in PFR.\" With every proof length, the projects' share is "
            f"{_pct(lo_a, 0)} to {_pct(hi_a, 0)} (PFR {_pct(never_all.get('pfr', float('nan')), 0)}). The Riemann "
            "hypothesis project has no Claude labels, so it leaves the sentence or keeps its Step-judge figure "
            "with that caveat.")
    det = []
    if ml is not None:
        fewer = [p for p in ["mathlib"] + proj if np.isfinite(t8.loc[p, "detour_hi"])
                 and t8.loc[p, "detour_hi"] < t8.loc[p, "detour_shuffle"]]
        det.append(
            f"Detours are rarer than under a shuffle of each proof's own areas, with the whole interval below the "
            f"shuffle value, in {len(fewer)} of {len(proj) + 1} corpora ({', '.join(NAMES[p] for p in fewer)}). "
            f"Mathlib: {_pct(ml.detour_share)} detours against {_pct(ml.detour_shuffle)} under the shuffle; the "
            f"projects: {rng(proj, 'detour_share', True)}. For a mathematician: when a proof leaves an area it "
            f"stays away more often than random order would give, so a switch is more often a change of subject "
            f"than a side trip; still, more than half of all switches come back.")
    length = []
    if ml is not None and "standardised" in (res.get("pnt") or {}):
        parts = []
        for p in proj:
            s = res[p].get("standardised") or {}
            parts.append(f"{NAMES[p]} {_f(s.get('ratio'), 2)} {_ci(s.get('ratio_ci'), 2)}")
        length.append("Raw ratio after standardising each project to Mathlib's mix of tactic-count bins: "
                      + "; ".join(parts) + f" (Mathlib {_f(ml.ratio, 2)}). Where this moves a project little, its "
                      "gap to Mathlib is not a matter of proof length.")
    lim = ["The comparison has one judge pair, the Claude consensus. Consensus keeps only steps where the two "
           "judges agree, and that share differs between projects (table 1), so projects whose goals are harder "
           "to place keep fewer, easier steps.",
           "Two AI-written projects come from one repository and one generation process; they are not a sample of "
           "AI-written mathematics.",
           "Nested parents are found by a text heuristic on the tactic. The projects were extracted exactly (every "
           "elaborated tactic), Mathlib by LeanDojo, so even after the same rule the step granularity can differ.",
           "Expected bridges are coarse: an MSC code at two digits cannot tell, for instance, the modular forms of "
           "sphere packing (11F) from other number theory, so a missing bridge can be a labelling limit rather "
           "than a missing move."]
    summ = []
    if ml is not None:
        g = gaps.set_index(["view", "statistic", "comparison"]) if len(gaps) else None
        ah = "AI-written mean - human-written mean (projects)"

        def gap(view, stat):
            if g is None or (view, stat, ah) not in g.index:
                return "n/a"
            r = g.loc[(view, stat, ah)]
            if stat == "prevalence":
                return f"{100 * r['difference']:+.1f} points [{100 * r['lo']:+.1f}, {100 * r['hi']:+.1f}]"
            return f"{r['difference']:+.3f} [{r['lo']:+.3f}, {r['hi']:+.3f}]"

        # in how many (project, bin) cells of 8+ tactics does the project switch in more proofs than Mathlib?
        cells = above = 0
        below_cells = []
        for p in proj:
            for nm in BIN_NAMES[1:]:
                a, m_ = res[p]["bins"].get(nm), res["mathlib"]["bins"].get(nm)
                if a and m_:
                    cells += 1
                    if a["prevalence"] > m_["prevalence"]:
                        above += 1
                    else:
                        below_cells.append(f"{NAMES[p]} {nm} tactics, {a['proofs']} proofs")
        short = [res[p]["bins"]["1-7"]["ratio"] for p in proj if "1-7" in res[p]["bins"]]

        lower = [p for p in proj if g is not None and ("8+ tactics", "ratio", f"{NAMES[p]} - Mathlib") in g.index
                 and g.loc[("8+ tactics", "ratio", f"{NAMES[p]} - Mathlib"), "hi"] < 0]
        apart = [p for p in proj if np.isfinite(t8.loc[p, "rho_wp_all3_hi"])
                 and (t8.loc[p, "rho_wp_all3_hi"] < ml.rho_wp_all3_lo or t8.loc[p, "rho_wp_all3_lo"] > ml.rho_wp_all3_hi)]
        summ.append(
            f"1. Under one rule, Mathlib and the six labelled projects keep their area to a similar degree. Raw "
            f"ratio: Mathlib {_f(ml.ratio, 2)}, projects {rng(proj, 'ratio')}"
            + (f"; {', '.join(NAMES[p] for p in lower)} are below Mathlib with the whole interval of the "
               f"difference below 0 (more coherent relative to their own mix of areas)" if lower else "")
            + f". Within-proof matched ratio rho_wp (all three measures): Mathlib {_f(ml.rho_wp_all3, 2)} "
            f"{_ci([ml.rho_wp_all3_lo, ml.rho_wp_all3_hi], 2)}, projects {rng(proj, 'rho_wp_all3')}; "
            + (f"the intervals of {', '.join(NAMES[p] for p in apart)} do not overlap Mathlib's, the others do."
               if apart else "every project's interval overlaps Mathlib's."))
        summ.append(
            f"2. What differs is how many areas a proof touches. At 8 or more tactics, "
            f"{_pct(ml.prevalence, 0)} of Mathlib proofs switch at least once against {rng(proj, 'prevalence', True)} "
            f"in the projects; the shuffle rate (how mixed a proof's own areas are) is {_f(ml.shuffle_rate)} in "
            f"Mathlib and {rng(proj, 'shuffle_rate', d=3)} in the projects. Research proofs mix more areas, and keep "
            f"each one for about as long relative to that mix. Within tactic-count bins of 8 or more, a project "
            f"switches in more proofs than Mathlib in {above} of {cells} bins"
            + (f" (the exception: {'; '.join(below_cells)})" if below_cells else "")
            + ", so the gap is not a length effect.")
        summ.append(
            f"3. The AI-written projects' higher raw ratio in the paper is mostly proof length. AI-written minus "
            f"human-written raw ratio (projects weighted equally): {gap('all lengths', 'ratio')} over all lengths, "
            f"{gap('8+ tactics', 'ratio')} at 8 or more tactics. The AI-written projects have many more short "
            f"proofs (median {ta.loc[ai, 'median_tactics'].median():.0f} tactics against "
            f"{ta.loc[human, 'median_tactics'].median():.0f}, medians of the projects' medians), and proofs of 1 to 7 "
            f"tactics have raw ratios of {min(short):.2f} to {max(short):.2f} in the research projects. rho_wp does not separate the two groups (AI {rng(ai, 'rho_wp_all3')}, human "
            f"{rng(human, 'rho_wp_all3')}). The AI-written projects still switch in fewer proofs "
            f"({gap('8+ tactics', 'prevalence')} at 8 or more tactics).")
        summ.append(
            "4. The '67-73% of proofs never switch (PFR: 38%)' sentence compares a different judge and every proof "
            "length with Mathlib's 8-or-more-tactic sample. Like for like, the projects' proofs switch more often "
            "than Mathlib's, not less (section 3 gives a replacement sentence).")
    return {"main": main, "filter": filt, "sentence": sentence, "detours": det, "length": length,
            "bridges": {}, "limits": lim, "summary": summ}


BRIDGE_NOTES = {
    "pnt": "Reading: the analytic number theory of PNT+ shows up mostly through real and complex analysis. The top "
           "pairs are real functions with complex functions (contour integrals and bounds on the zeta function), "
           "number theory with real functions (prime-counting estimates written as real inequalities) and real "
           "functions with measure and integration. The textbook bridge, number theory with complex analysis, is "
           "present and crossed many times more often than in Mathlib, but it is not the most frequent pair, "
           "because the judges put many analytic estimates in real functions (26) rather than complex functions (30).",
    "carleson": "Reading: Carleson's theorem behaves as expected. Harmonic analysis paired with measure and "
                "integration and with real functions are two of the top three lasting-move pairs, crossed tens of "
                "times more often than in Mathlib, where harmonic analysis is nearly absent.",
    "sphere_packing": "Reading: the expected Fourier-to-geometry bridges are absent at the two-digit level, because "
                      "harmonic analysis (42) and special functions (33) are almost never the consensus area of a "
                      "step. The Fourier and modular-form work is labelled complex functions (30), number theory "
                      "(11, which holds modular forms as 11F) and real functions (26), and the top pairs 26-30 and "
                      "11-30 are that work. Convex and discrete geometry (52) is a real share of the steps, and its "
                      "most frequent partner is measure and integration (28), which fits the lattice-sum and volume "
                      "side of the linear programming bound rather than its Fourier side. This is an honest miss: a "
                      "mathematician would name 42-52 first, and the labels do not show it.",
    "pfr": "Reading: PFR's entropy method is visible, but through probability, measure and information theory rather "
           "than combinatorics. The top three pairs are 28-60, 28-94 and 60-94 (the entropy of random variables "
           "and its measure-theoretic plumbing). Combinatorics (05) is about one step in twenty, and part of the "
           "additive-combinatorics content is labelled group theory (20). The expected 05-60 and 05-94 bridges are "
           "crossed far more often than in Mathlib but rank around twelfth among lasting moves.",
    "navier_stokes": "Reading: the AI-written Navier-Stokes project moves mostly between real functions (26) and "
                     "partial differential equations (35): its proofs are dominated by real-variable estimates on "
                     "explicit fields. Functional analysis (46) is under one step in fifty, so the expected 35-46 "
                     "bridge is rare; the project argues with explicit functions more than with function spaces.",
    "euler": "Reading: the AI-written Euler project does use function spaces (functional analysis is about a sixth of "
             "its steps), and 35-46 ranks sixth among lasting moves. Its top pairs are real functions with PDEs and "
             "measure and integration with functional analysis (Lp spaces).",
}


def bridge_summary(br: dict) -> list[str]:
    top3, present, rare = [], [], []
    for name, b in br.items():
        for e in b["expected"]:
            tag = f"{NAMES[name]} {e['pair']}"
            if e["lasting_rank"] and e["lasting_rank"] <= 3:
                top3.append(f"{tag} (rank {e['lasting_rank']})")
            elif e["lasting"] + e["detour"] >= 10:
                present.append(f"{tag} (rank {e['lasting_rank']})")
            else:
                rare.append(f"{tag} ({e['lasting']} lasting, {e['detour']} detours)")
    return [f"5. Known bridges (section 6). Among the top three lasting-move pairs: {', '.join(top3) or 'none'}. "
            f"Present but lower: {', '.join(present) or 'none'}. Rare or absent: {', '.join(rare) or 'none'}. "
            "Where an expected pair is rare, section 6 shows which two-digit codes carry that mathematics instead "
            "(for sphere packing, complex functions and number theory carry the modular forms and the Fourier "
            "work; for Navier-Stokes, real functions carry the estimates)."]


def bridge_sentences(br: dict) -> dict:
    out = {}
    for name, b in br.items():
        s = []
        for e in b["expected"]:
            rank = e["lasting_rank"]
            if e["lasting"] == 0 and e["detour"] == 0:
                s.append(f"The expected {e['pair']} bridge does not occur at all among consensus-labelled switches.")
            elif rank and rank <= 3:
                s.append(f"The expected {e['pair']} bridge is among the top three lasting-move pairs (rank {rank}).")
            elif e["lasting"] + e["detour"] < 10:
                s.append(f"The expected {e['pair']} bridge is rare: {e['lasting']} lasting moves and {e['detour']} "
                         f"detours.")
            else:
                s.append(f"The expected {e['pair']} bridge is present but not dominant: rank {rank or 'none'} "
                         f"among lasting moves, rank {e['detour_rank'] or 'none'} among detours.")
        out[name] = s
    return out


# ----------------------------------------------------------------------------- run

def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items() if not str(k).startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, pd.DataFrame):
        return o.to_dict(orient="records")
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if not np.isfinite(o) else float(o)
    if isinstance(o, np.ndarray):
        return [_jsonable(v) for v in o.tolist()]
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def run(cases_root: str, mathlib_labels: str, mathlib_steps: str, mathlib_premises: str | None, out: str, *,
        projects: list[str] | None = None, n_boot: int = 1000, seed: int = 0, rho: bool = True,
        bins_rho: bool = True, command: str = "", log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    mathlib = {"labels": mathlib_labels, "steps": mathlib_steps, "premises": mathlib_premises}
    res: dict = {}
    missing = []
    prem: dict = {}
    for name in projects or PROJECTS:
        log(f"{name}: loading")
        d = load_project(name, Path(cases_root), mathlib)
        if d is None:
            log(f"{name}: no Claude labels; left out")
            missing.append(name)
            continue
        prem[name] = d["premises"]
        res[name] = analyse(name, d, n_boot=n_boot, seed=seed, rho=rho, bins_rho=bins_rho, log=log)
        del d
    # standardise to Mathlib's tactic-count mix (8+ bins only)
    if "mathlib" in res:
        mb = tactic_bin(res["mathlib"]["_ps"].n_tactics)
        mix = np.array([(mb == k).mean() for k in range(len(TACTIC_BINS))])
        for name, r in res.items():
            r["standardised"] = standardised(r["_ps"], mix, n_boot, seed)
        S_mix = dict(zip(BIN_NAMES, mix.tolist()))
    else:
        S_mix = {}
    # bridges
    br = {}
    ml_pairs = pair_counts(moves_table(res["mathlib"]["_st"], "consensus")) if "mathlib" in res else None
    for name, r in res.items():
        if name == "mathlib":
            continue
        br[name] = bridges(name, r["_st"], prem.get(name), ml_pairs)
    tab = project_rows(res)
    gaps = gap_rows(res)
    bins = bin_rows(res)
    var = variant_rows(res)
    text = conclusions(res, tab, br, gaps)
    text["bridges"] = bridge_sentences(br)
    text["bridge_summary"] = bridge_summary(br)
    S = {"command": command, "missing": missing, "n_boot": n_boot, "seed": seed, "min_tactics": MIN_TACTICS,
         "mathlib_tactic_mix_8plus": S_mix, "text": text, "seconds": None, "_gaps": gaps,
         "gaps": gaps.to_dict(orient="records")}
    tab.to_csv(out / "projects.csv", index=False)
    gaps.to_csv(out / "gaps.csv", index=False)
    bins.to_csv(out / "length_bins.csv", index=False)
    var.to_csv(out / "variants.csv", index=False)
    bt = pd.concat([b["pairs"].assign(project=n) for n, b in br.items()], ignore_index=True) if br else pd.DataFrame()
    if len(bt):
        bt.to_csv(out / "bridges.csv", index=False)
    ex = pd.DataFrame([{"project": n, **e, "cited": "; ".join(e["cited"])} for n, b in br.items() for e in b["examples"]])
    ex.to_csv(out / "bridge_examples.csv", index=False)
    try:
        S["figure"] = [str(p) for p in draw(tab, out)]
    except Exception as e:  # the figure is optional; never lose the tables for it
        S["figure_error"] = repr(e)
        log(f"figure failed: {e!r}")
    S["seconds"] = round(time.time() - t0)
    (out / "REPORT.md").write_text(markdown(S, tab, bins, var, br))
    summary = {**S, "projects": {n: {k: v for k, v in r.items() if not k.startswith("_")} for n, r in res.items()},
               "bridges": {n: {k: v for k, v in b.items() if k != "pairs"} for n, b in br.items()}}
    (out / "summary.json").write_text(json.dumps(_jsonable(summary), indent=1))
    log(f"done in {S['seconds']}s -> {out}")
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--cases-root", default="data/repro/case_labels/results", help="folder holding cases/<name>/ and pfr/")
    ap.add_argument("--mathlib-labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--mathlib-steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--mathlib-premises", default="data/repro/premise_labels.parquet")
    ap.add_argument("--out", default="results/robustness/projects_compare")
    ap.add_argument("--projects", nargs="*", default=None)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-rho", action="store_true", help="skip rho_wp (fast)")
    ap.add_argument("--no-bin-rho", action="store_true", help="skip rho_wp within tactic-count bins")
    ap.add_argument("--redraw", action="store_true",
                    help="only redraw the figure from <out>/projects.csv (no computation)")
    ap.add_argument("--paper-figure", default=None, metavar="STEM",
                    help="with --redraw, also write the figure here (e.g. paper/figures/fig_projects_like)")
    a = ap.parse_args(argv)
    if a.redraw:
        tab = pd.read_csv(Path(a.out) / "projects.csv")
        paths = draw(tab, Path(a.out))
        if a.paper_figure:
            paths += draw(tab, Path(a.paper_figure).parent, name=Path(a.paper_figure).name)
        print("\n".join(map(str, paths)))
        return 0
    cmd = "python -m markov_lean.projects_compare " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    run(a.cases_root, a.mathlib_labels, a.mathlib_steps, a.mathlib_premises, a.out, projects=a.projects,
        n_boot=a.n_boot, seed=a.seed, rho=not a.no_rho, bins_rho=not a.no_bin_rho, command=cmd,
        log=lambda m: print(m, flush=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
