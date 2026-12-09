"""Saturation and next-area suggestions for a Lean proof in progress: the model behind the site's demo.

    python -m markov_lean.suggest_tool fit --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet \\
        --premise results/premise-switches/all_proofs/labels.parquet \\
        --corpus data/leandojo/leandojo_{train,val,test}.parquet --out site_src/assets/suggest_model.json
    python -m markov_lean.suggest_tool suggest --model site_src/assets/suggest_model.json --goals goals.txt

No API call.  Everything here is offline: a model is fitted once on the Mathlib sample and exported as one
JSON file, which the static demo page (``site_src/pages/suggest.html``) runs in the browser and the
``suggest`` command runs in Python.  ``markov_lean.suggest_eval`` scores each part on held-out files.

The tool reads a proof as a sequence of goal states (what Lean shows before each tactic) and returns:

1. **Areas.**  An *area tagger*, a logistic regression on TF-IDF features (term frequency times inverse
   document frequency) of the goal's identifiers, gives each goal a probability for every two-digit code of
   the Mathematics Subject Classification (MSC 2020).  It is trained on the steps where both Claude judges
   gave the same code (the paper's consensus labels), so it stands in for the judges at no cost.
2. **Home and excursions.**  The *home-and-excursion model* of ``markov_lean.home_model`` (a hidden
   semi-Markov model: each proof has a hidden home area, leaves it on excursions whose length is modelled
   directly, and can move home for good) is run forward over the tagged areas.  It gives the probability
   of each home, whether the proof is on an excursion and for how long, and the chance of going back home.
3. **Next area.**  The distribution of the next step's area: the home-and-excursion prediction pooled with
   the tagger's reading of the current goal (a weighted geometric mean for the destination of a switch, a
   logistic combination for whether the next step switches).  Weights are tuned on held-out files.
4. **Detour or lasting move.**  Right after a switch, the probability that the proof returns to the area
   it left (a detour) rather than staying away (a lasting move), from a small logistic regression.
5. **Stall score.**  A logistic regression trained on a prover's search trees, where an expanded node
   counts as *stalled* when no proof was found below it.  Its inputs are defined for any goal sequence
   (depth, goal size against the start, number of goals and hypotheses, the area readouts above).  On a
   finished human proof every prefix succeeded, so the score says only how much a prefix resembles the
   prover's dead branches.
6. **Lemmas.**  For each suggested area, the lemmas Mathlib proofs cited at the first step after a switch
   into it (from the area they left, falling back to any area, then to the area's most cited lemmas), and
   up to three Mathlib theorems that made the same lasting move.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]
TOKEN = r"[A-Za-z_][A-Za-z0-9_.']+"
FOLDS = 5
TUNE_FOLD = 0
DWELL_BINS = 7


# ----------------------------------------------------------------------------- data


def file_fold(path: Any, folds: int = FOLDS) -> int:
    from .retrieval_check import file_fold as ff

    return ff(path, folds)


def load_steps(labels: str | Path | pd.DataFrame, steps: str | Path | pd.DataFrame, judge: str | None = None,
               min_confidence: float = 0.0) -> pd.DataFrame:
    """Consensus-labelled steps with their goals, tactics and file, in proof order (columns below)."""
    from .area_dynamics import consensus_areas
    from .bridges import read_table

    lab = labels if isinstance(labels, pd.DataFrame) else read_table(labels)
    st = steps if isinstance(steps, pd.DataFrame) else read_table(steps)
    areas = consensus_areas(lab, judge=judge, min_confidence=min_confidence)
    cols = [c for c in ("proof_id", "step", "file_path", "tactic", "state_before", "state_after", "theorem")
            if c in st.columns]
    st = st[cols].assign(proof_id=st["proof_id"].astype(str), step=pd.to_numeric(st["step"]).astype("int64"))
    st = st.drop_duplicates(KEY)
    a = areas.merge(st, on=KEY, how="left").sort_values(KEY).reset_index(drop=True)
    for c in ("file_path", "tactic", "state_before", "state_after", "theorem"):
        if c not in a.columns:
            a[c] = ""
        a[c] = a[c].fillna("").astype(str)
    a["folder"] = [f.split("/")[1] if f.count("/") >= 1 else "?" for f in a["file_path"]]
    a["fold"] = [file_fold(f) for f in a["file_path"]]
    return a


def sequences(a: pd.DataFrame, areas: list[str], min_len: int = 2) -> pd.DataFrame:
    """One row per proof: area indices and per-step text, dropping steps whose area is not in ``areas``."""
    ix = {x: i for i, x in enumerate(areas)}
    a = a[a["area"].isin(ix)]
    rows = []
    for pid, g in a.groupby("proof_id", sort=True):
        if len(g) < min_len:
            continue
        rows.append(dict(proof_id=pid, file=g["file_path"].iloc[0], folder=g["folder"].iloc[0],
                         fold=int(g["fold"].iloc[0]), theorem=g["theorem"].iloc[0],
                         seq=g["area"].map(ix).to_numpy(), steps=g["step"].to_numpy(),
                         goals=g["state_before"].tolist(), after=g["state_after"].tolist(),
                         tactics=g["tactic"].tolist()))
    return pd.DataFrame(rows)


# ----------------------------------------------------------------------------- area tagger


class Tagger:
    """P(area | goal text): TF-IDF over identifiers, multinomial logistic regression, all ``k`` columns."""

    def __init__(self, k: int, C: float = 2.0, max_features: int = 30000, min_df: int = 3):
        self.k, self.C, self.max_features, self.min_df = k, C, max_features, min_df

    def fit(self, texts: list[str], y: np.ndarray) -> "Tagger":
        from sklearn.feature_extraction.text import TfidfVectorizer
        from sklearn.linear_model import LogisticRegression

        self.vec = TfidfVectorizer(token_pattern=TOKEN, min_df=self.min_df, max_features=self.max_features,
                                   sublinear_tf=True)
        X = self.vec.fit_transform(texts)
        lr = LogisticRegression(max_iter=400, C=self.C).fit(X, y)
        self.W = np.zeros((X.shape[1], self.k))
        self.W[:, lr.classes_] = lr.coef_.T
        self.b = np.full(self.k, -30.0)
        self.b[lr.classes_] = lr.intercept_
        return self

    def proba(self, texts: list[str]) -> np.ndarray:
        X = self.vec.transform(texts)
        z = np.asarray(X @ self.W) + self.b
        z -= z.max(1, keepdims=True)
        p = np.exp(z)
        return p / p.sum(1, keepdims=True)

    def prune(self, keep: int) -> "Tagger":
        """Zero all but the ``keep`` largest weights in absolute value (the exported, smaller model)."""
        flat = np.abs(self.W).ravel()
        if keep < flat.size:
            thr = np.partition(flat, flat.size - keep)[flat.size - keep]
            self.W = np.where(np.abs(self.W) >= thr, self.W, 0.0)
        return self

    def export(self, digits: int = 3) -> dict:
        vocab = self.vec.get_feature_names_out()
        idf = self.vec.idf_
        used = np.flatnonzero(np.abs(self.W).sum(1) > 0)
        terms, weights = {}, []
        for j, t in enumerate(used):
            nz = np.flatnonzero(self.W[t])
            terms[str(vocab[t])] = j
            weights.append([[int(c), round(float(self.W[t, c]), digits)] for c in nz])
        return {"token": TOKEN, "lowercase": True, "sublinear_tf": True,
                "idf": [round(float(idf[t]), 4) for t in used], "terms": terms, "weights": weights,
                "bias": [round(float(x), 4) for x in self.b],
                "note": "tf-idf with sublinear tf, l2 norm over all fitted terms (norm uses every term of "
                        "the full vocabulary, see full_vocab_norm), softmax over areas"}


# ----------------------------------------------------------------------------- home-and-excursion filter


def tagged_areas(T: np.ndarray, threshold: float = 0.5) -> np.ndarray:
    """Areas from tagger probabilities, changing area only when the tagger is at least ``threshold`` sure."""
    x = T.argmax(1)
    out = x.copy()
    for t in range(1, len(x)):
        out[t] = x[t] if T[t, x[t]] >= threshold else out[t - 1]
    return out


def m2_filter(model, seqs: list[np.ndarray], folders: list[str]) -> list[tuple[np.ndarray, np.ndarray]]:
    """Per proof: filtered state after each step (T x k x D) and the predictive of each next step ((T-1) x k)."""
    out: list = [None] * len(seqs)

    def fn(X, L, F):
        A, _, P = model._forward(X, L, F, preds=True)
        return A, P

    for idx, (A, P) in model._run(seqs, folders, fn):
        for j, i in enumerate(idx):
            T = len(seqs[i])
            out[i] = (A[:T, j].copy(), P[: T - 1, j].copy())
    return out


def m2_readout(model, alpha: np.ndarray, cur: int) -> dict:
    """Home posterior, excursion probability, expected time away and next-step return chance from one state."""
    home = alpha.sum(-1)
    away = alpha.copy()
    away[cur] = 0
    p_away = float(away.sum())
    d = away.sum(0)
    t_away = float((d * (np.arange(len(d)) + 1)).sum() / max(p_away, 1e-12))
    p_ret = float((away * model.ret[None]).sum() / max(p_away, 1e-12))
    return {"home": home, "p_excursion": p_away, "time_away": t_away, "p_return_next": p_ret}


def export_m2(model, areas: list[str]) -> dict:
    r = lambda x: [round(float(v), 6) for v in np.ravel(x)]  # noqa: E731
    return {"k": model.k, "D": model.D, "lam": r(model.lam), "ret": r(model.ret), "hop": r(model.hop),
            "phiH": float(model.phiH), "phiE": float(model.phiE), "pi": float(model.pi),
            "Q": [r(row) for row in model.Q], "H": [r(row) for row in model.H], "glob": r(model.glob),
            "areas": areas}


# ----------------------------------------------------------------------------- pooling


def _norm_rows(p: np.ndarray) -> np.ndarray:
    return p / np.clip(p.sum(1, keepdims=True), 1e-300, None)


def destination(p: np.ndarray, cur: np.ndarray) -> np.ndarray:
    """Distribution over the other areas: p with the current area removed, renormalised."""
    d = np.clip(p.astype(float), 1e-12, None).copy()
    d[np.arange(len(cur)), cur] = 0
    return _norm_rows(d)


def pool_destination(d_seq: np.ndarray, d_text: np.ndarray, a: float, b: float) -> np.ndarray:
    z = a * np.log(np.clip(d_seq, 1e-12, None)) + b * np.log(np.clip(d_text, 1e-12, None))
    z -= z.max(1, keepdims=True)
    q = np.exp(z)
    q[d_seq == 0] = 0
    return _norm_rows(q)


def _logit(p: np.ndarray) -> np.ndarray:
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def switch_features(s_seq: np.ndarray, s_text: np.ndarray) -> np.ndarray:
    return np.stack([_logit(s_seq), _logit(s_text)], 1)


def combine(cur: np.ndarray, s: np.ndarray, dest: np.ndarray) -> np.ndarray:
    p = dest * s[:, None]
    p[np.arange(len(cur)), cur] = 1 - s
    return p


def tune_pooling(cur: np.ndarray, nxt: np.ndarray, p_seq: np.ndarray, p_text: np.ndarray) -> dict:
    """Destination weights (a, b) by switch-move log likelihood; a logistic regression for the switch."""
    from sklearn.linear_model import LogisticRegression

    sw = cur != nxt
    ds, dt = destination(p_seq[sw], cur[sw]), destination(p_text[sw], cur[sw])
    best = None
    for a in (0.5, 0.75, 1.0, 1.25):
        for b in (0.0, 0.25, 0.5, 0.75, 1.0, 1.5, 2.0):
            q = pool_destination(ds, dt, a, b)
            ll = float(np.log(np.clip(q[np.arange(sw.sum()), nxt[sw]], 1e-12, None)).mean())
            if best is None or ll > best["dest_loglik"]:
                best = {"a": a, "b": b, "dest_loglik": ll}
    ar = np.arange(len(cur))
    X = switch_features(1 - p_seq[ar, cur], 1 - p_text[ar, cur])
    lr = LogisticRegression(C=10.0).fit(X, sw.astype(int))
    best.update(switch_coef=[float(x) for x in lr.coef_[0]], switch_intercept=float(lr.intercept_[0]))
    return best


def apply_pooling(cur: np.ndarray, p_seq: np.ndarray, p_text: np.ndarray, w: dict) -> np.ndarray:
    ar = np.arange(len(cur))
    X = switch_features(1 - p_seq[ar, cur], 1 - p_text[ar, cur])
    s = 1 / (1 + np.exp(-(X @ np.asarray(w["switch_coef"]) + w["switch_intercept"])))
    dest = pool_destination(destination(p_seq, cur), destination(p_text, cur), w["a"], w["b"])
    return combine(cur, s, dest)


# ----------------------------------------------------------------------------- goal-shape features


_TURNSTILE = "⊢"


def goal_shape(text: str) -> tuple[float, int, int]:
    """Characters, number of goals (turnstiles) and hypotheses (lines with ' : ' before the first turnstile)."""
    t = text or ""
    n_goals = t.count(_TURNSTILE)
    hyps = sum(1 for line in t.split("\n") if " : " in line and not line.lstrip().startswith(_TURNSTILE))
    return float(len(t)), n_goals, hyps


STALL_FEATURES = ("log_depth", "log_len", "log_len_vs_root", "log_len_vs_parent", "n_goals", "log_hyps",
                  "goals_vs_root", "no_goals")
STALL_AREA_FEATURES = ("off_root_area", "time_off_root", "p_excursion", "p_return_next", "tag_entropy",
                       "tag_root_area")


def path_features(goals: list[str], tag: np.ndarray | None = None, readouts: list[dict] | None = None,
                  root_area: int | None = None) -> dict:
    """Stall features of the last goal of a path (root first), from the path alone."""
    L = [goal_shape(g) for g in goals]
    ln, ng, nh = L[-1]
    root, par = L[0], L[-2] if len(L) > 1 else L[0]
    f = {"log_depth": math.log1p(len(goals) - 1), "log_len": math.log1p(ln),
         "log_len_vs_root": math.log1p(ln) - math.log1p(root[0]), "log_len_vs_parent": math.log1p(ln) - math.log1p(par[0]),
         "n_goals": float(min(ng, 6)), "log_hyps": math.log1p(nh), "goals_vs_root": float(ng - root[1]),
         "no_goals": float(ng == 0)}
    if tag is not None:
        cur = tag[-1]
        ra = int(np.argmax(tag[0])) if root_area is None else root_area
        areas = tag.argmax(1)
        off = 0
        for x in areas[::-1]:
            if x == ra:
                break
            off += 1
        ro = readouts[-1] if readouts else {"p_excursion": float(areas[-1] != ra), "p_return_next": 0.0}
        f.update(off_root_area=float(areas[-1] != ra), time_off_root=math.log1p(off),
                 p_excursion=float(ro["p_excursion"]), p_return_next=float(ro["p_return_next"]),
                 tag_entropy=float(-(cur * np.log(np.clip(cur, 1e-12, None))).sum()),
                 tag_root_area=float(cur[ra]))
    return f


# ----------------------------------------------------------------------------- lemma tables


def lemma_tables(premise_path: str | Path, labels: str | Path, steps: str | Path, corpus_paths: list[str],
                 areas: list[str], top: int = 8) -> dict:
    """Bridge lemmas per (from, to) area pair, per destination area, and per area, from all Mathlib steps."""
    from .bridge_lemmas import load
    from .bridges import read_table
    from .msc import CODES
    from .premise_areas import STRICT_TIERS

    premise = read_table(premise_path)
    data = load(premise, read_table(labels), read_table(steps))
    st, cites = data.steps, data.cites
    cites = cites[cites["tier"].isin(STRICT_TIERS)]
    cites = cites[cites["lemma"] != st.loc[cites["sidx"], "theorem"].fillna("").to_numpy()]
    code = {i: c for i, c in enumerate(CODES)}
    st = st.assign(area=[code.get(g) if g >= 0 else None for g in st["goal"]])
    prev = prev_labelled_area(st[["proof_id", "step", "area"]])
    st = st.assign(prev=prev)
    from .retrieval_check import is_infrastructure

    # name test only (casts, coercions, basic identities); the folder test needs codes we do not have here
    cites = cites[[not is_infrastructure(str(n), "x", "x") for n in cites["lemma"]]]
    lem = cites.groupby("sidx")["lemma"].apply(lambda s: list(dict.fromkeys(s)))
    pair, dest, area = defaultdict(Counter), defaultdict(Counter), defaultdict(Counter)
    for sidx, names in lem.items():
        a, p = st.at[sidx, "area"], st.at[sidx, "prev"]
        if a is None:
            continue
        for n in names:
            area[a][n] += 1
            if p is not None and p != a:
                dest[a][n] += 1
                pair[(p, a)][n] += 1
    keep = set(areas)
    out = {"pair": {f"{p}>{a}": c.most_common(top) for (p, a), c in pair.items() if p in keep and a in keep
                    and sum(c.values()) >= 3},
           "dest": {a: c.most_common(top) for a, c in dest.items() if a in keep},
           "area": {a: c.most_common(top) for a, c in area.items() if a in keep}}
    return out


def prev_labelled_area(st: pd.DataFrame) -> list:
    """For each row, the area of the previous labelled step of the same proof (None at the first)."""
    out, last_pid, last = [], None, None
    for pid, a in zip(st["proof_id"], st["area"]):
        if pid != last_pid:
            last_pid, last = pid, None
        out.append(last)
        if a is not None and not (isinstance(a, float) and math.isnan(a)):
            last = a
    return out


def example_moves(seqs: pd.DataFrame, areas: list[str], per_pair: int = 3) -> dict:
    """Up to ``per_pair`` Mathlib theorems per lasting move (from, to): the proof never returns to ``from``."""
    import hashlib

    ex: dict = defaultdict(list)
    order = sorted(range(len(seqs)), key=lambda i: hashlib.md5(str(seqs["proof_id"].iloc[i]).encode()).hexdigest())
    for r in seqs.iloc[order].itertuples():
        s = r.seq
        for i in range(len(s) - 1):
            a, b = s[i], s[i + 1]
            if a != b and a not in s[i + 1:]:
                key = f"{areas[a]}>{areas[b]}"
                if len(ex[key]) < per_pair and r.file not in [e[1] for e in ex[key]]:
                    ex[key].append([r.theorem, r.file])
    return dict(ex)


def demo_proofs(seqs: pd.DataFrame, areas: list[str], n: int = 4, max_chars: int = 700) -> list[dict]:
    """A few short Mathlib proofs with a lasting move, for the demo page's example buttons."""
    out, seen = [], set()
    for r in seqs.sort_values("proof_id").itertuples():
        s = r.seq
        if not 4 <= len(s) <= 9 or any(len(g) > max_chars for g in r.goals):
            continue
        lasting = [i for i in range(len(s) - 1) if s[i] != s[i + 1] and s[i] not in s[i + 1:]]
        if not lasting or s[0] in seen:
            continue
        i = lasting[0]
        seen.add(s[0])
        out.append({"theorem": r.theorem, "file": r.file, "goals": list(r.goals[: i + 1]),
                    "areas": [areas[x] for x in s], "next_area": areas[s[i + 1]], "cut": i + 1})
        if len(out) == n:
            break
    return out


# ----------------------------------------------------------------------------- full fit and export


def fit_all(labels, steps, out: str | Path, premise=None, corpus=None, weights: dict | None = None,
            stall: dict | None = None, detour: dict | None = None, keep_weights: int = 60000, say=print) -> dict:
    """Fit the tagger and the home-and-excursion model on all Mathlib proofs and write the JSON model."""
    from .home_model import D_MAX, HomeExcursion
    from .msc import MSC2020_SHORT

    a = load_steps(labels, steps)
    areas = sorted(a["area"].unique())
    k = len(areas)
    seqs = sequences(a, areas)
    say(f"suggest: {len(seqs)} proofs, {k} areas; tagger")
    ix = {x: i for i, x in enumerate(areas)}
    tg = Tagger(k).fit(a["state_before"].tolist(), a["area"].map(ix).to_numpy()).prune(keep_weights)
    say("suggest: home-and-excursion model")
    m2 = HomeExcursion(k, D_MAX).fit(list(seqs["seq"]), list(seqs["folder"]))
    model = {"version": 1, "n_proofs": int(len(seqs)), "areas": areas, "area_names": {x: MSC2020_SHORT.get(x, x) for x in areas},
             "tagger": tg.export(), "m2": export_m2(m2, areas), "pooling": weights or {},
             "stall": stall or {}, "detour": detour or {},
             "examples": example_moves(seqs, areas), "demos": demo_proofs(seqs, areas),
             "switch_threshold": (weights or {}).get("switch_threshold", 0.0)}
    # the l2 norm of a TF-IDF row uses every fitted term, so ship the idf of the terms the pruned model drops
    # only as a single number per document is impossible; instead the exported vectoriser keeps all terms
    vocab = tg.vec.get_feature_names_out()
    model["tagger"]["full_vocab_norm"] = {str(t): round(float(v), 4) for t, v in zip(vocab, tg.vec.idf_)
                                         if str(t) not in model["tagger"]["terms"]}
    if premise and corpus:
        say("suggest: lemma tables")
        model["lemmas"] = lemma_tables(premise, labels, steps, corpus, areas)
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_text(json.dumps(model, separators=(",", ":")))
    say(f"suggest: wrote {out} ({Path(out).stat().st_size / 1e6:.1f} MB)")
    return model


# ----------------------------------------------------------------------------- running the JSON model


class Suggester:
    """Runs an exported model on a list of goal states, the same arithmetic as the demo page."""

    def __init__(self, model: dict | str | Path):
        if not isinstance(model, dict):
            model = json.loads(Path(model).read_text())
        self.m = model
        t = model["tagger"]
        self.areas = model["areas"]
        self.k = len(self.areas)
        self.terms = t["terms"]
        self.idf = np.asarray(t["idf"])
        self.extra_idf = t.get("full_vocab_norm", {})
        self.b = np.asarray(t["bias"])
        self.rx = re.compile(t["token"])
        m2 = model["m2"]
        self.lam, self.ret, self.hop = (np.asarray(m2[x]) for x in ("lam", "ret", "hop"))
        self.Q, self.H, self.glob = np.asarray(m2["Q"]), np.asarray(m2["H"]), np.asarray(m2["glob"])
        self.phiH, self.phiE, self.pi, self.D = m2["phiH"], m2["phiE"], m2["pi"], m2["D"]

    def tag(self, text: str) -> np.ndarray:
        c = Counter(self.rx.findall((text or "").lower()))
        z = self.b.copy()
        vals, norm = [], 0.0
        for w, n in c.items():
            tf = 1 + math.log(n)
            if w in self.terms:
                v = tf * self.idf[self.terms[w]]
                vals.append((self.terms[w], v))
                norm += v * v
            elif w in self.extra_idf:
                norm += (tf * self.extra_idf[w]) ** 2
        norm = math.sqrt(norm) or 1.0
        for j, v in vals:
            for cl, wt in self.m["tagger"]["weights"][j]:
                z[cl] += wt * v / norm
        z -= z.max()
        p = np.exp(z)
        return p / p.sum()

    def _forward(self, xs: list[int]) -> list[np.ndarray]:
        k, D = self.k, self.D
        x0 = xs[0]
        like = (1 - self.pi) * self.Q[:, x0]
        like[x0] = self.pi
        a = np.zeros((k, D))
        a[:, 0] = self.glob * like
        a /= a.sum()
        out = [a]
        for t in range(len(xs) - 1):
            a = self._step(a, xs[t], xs[t + 1])
            out.append(a)
        return out

    def _step(self, alpha, a, b):
        k, D = self.k, self.D
        stay_exc = 1 - self.ret - self.hop
        if a == b:
            w = np.broadcast_to(stay_exc, (k, D)).copy()
            w[a] = 1 - self.lam
            aw = alpha * w
            ns = np.zeros_like(alpha)
            ns[:, 1:] = aw[:, :-1]
            ns[:, D - 1] += aw[:, D - 1]
            return ns / ns.sum()
        L = (alpha[a] * self.lam).sum() * self.Q[a, b]
        R = (alpha[b] * self.ret).sum()
        u = self.H[a, b] / np.clip(1 - self.H[a], 1e-12, None)
        u[a] = 0
        u[b] = 0
        hm = alpha * self.hop[None] * u[:, None]
        nw = np.zeros_like(alpha)
        nw[:, 1:] = (1 - self.phiE) * hm[:, :-1]
        nw[:, D - 1] += (1 - self.phiE) * hm[:, D - 1]
        nw[b, 0] += self.phiH * L + R + self.phiE * hm.sum()
        nw[a, 0] += (1 - self.phiH) * L
        return nw / nw.sum()

    def _pred(self, alpha, a):
        stay_exc = 1 - self.ret - self.hop
        home = alpha[a]
        p = (home * self.lam).sum() * self.Q[a]
        Rv = (alpha * self.ret[None]).sum(-1)
        Rv[a] = 0
        G = (alpha * self.hop[None]).sum(-1)
        G[a] = 0
        Ha = self.H[a]
        den = np.clip(1 - Ha, 1e-12, None)
        S = (G / den).sum()
        p = p + Rv + Ha * (S - G / den)
        p[a] = (home * (1 - self.lam)).sum() + (alpha * stay_exc[None]).sum() - (home * stay_exc).sum()
        return p

    def run(self, goals: list[str], top: int = 3) -> dict:
        goals = [g for g in goals if g is not None]
        if not goals:
            return {"steps": []}
        T = np.stack([self.tag(g) for g in goals])
        xs = [int(i) for i in tagged_areas(T, self.m.get("switch_threshold", 0.0))]
        alphas = self._forward(xs)
        reads = [m2_readout(self, al, x) for al, x in zip(alphas, xs)]
        cur = xs[-1]
        p_seq = self._pred(alphas[-1], cur)
        p_seq = p_seq / p_seq.sum()
        w = self.m.get("pooling") or {"a": 1.0, "b": 0.0, "switch_coef": [1.0, 0.0], "switch_intercept": 0.0}
        p = apply_pooling(np.array([cur]), p_seq[None], T[-1:], w)[0]
        order = [int(i) for i in np.argsort(-p) if i != cur][:top]
        stall = None
        if self.m.get("stall"):
            f = path_features(goals, T, reads)
            s = self.m["stall"]
            z = s["intercept"] + sum(c * (f[n] - mu) / sd for n, c, mu, sd in
                                    zip(s["features"], s["coef"], s["mean"], s["scale"]))
            stall = 1 / (1 + math.exp(-z))
        lem = self.m.get("lemmas", {})
        A = self.areas

        def lemmas(b):
            for key, tab in ((f"{A[cur]}>{A[b]}", lem.get("pair", {})), (A[b], lem.get("dest", {})),
                             (A[b], lem.get("area", {}))):
                if key in tab:
                    return [n for n, _ in tab[key]]
            return []

        home = reads[-1]["home"]
        return {"areas": [A[x] for x in xs], "home": A[int(np.argmax(home))], "p_home": float(home.max()),
                "p_excursion": reads[-1]["p_excursion"], "p_return_next": reads[-1]["p_return_next"],
                "p_switch_next": float(1 - p[cur]), "stall": stall,
                "next": [{"area": A[b], "name": self.m["area_names"].get(A[b], A[b]), "p": float(p[b]),
                          "lemmas": lemmas(b), "examples": self.m.get("examples", {}).get(f"{A[cur]}>{A[b]}", [])}
                         for b in order]}


def read_goals(text: str) -> list[str]:
    """Goal states separated by lines of three or more dashes, or by blank lines between goals."""
    if re.search(r"^\s*-{3,}\s*$", text, re.M):
        parts = re.split(r"^\s*-{3,}\s*$", text, flags=re.M)
    else:
        parts = re.split(r"\n\s*\n", text)
    return [p.strip() for p in parts if p.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fit", help="fit on all Mathlib proofs and export the JSON model")
    f.add_argument("--labels", required=True)
    f.add_argument("--steps", required=True)
    f.add_argument("--premise")
    f.add_argument("--corpus", nargs="*")
    f.add_argument("--eval-summary", help="suggest_eval summary.json: pooling weights, stall and detour models")
    f.add_argument("--with-stall", action="store_true",
                   help="ship the stall score (off by default: on search trees it did no better than goal shape)")
    f.add_argument("--out", default="site_src/assets/suggest_model.json")
    s = sub.add_parser("suggest", help="run an exported model on goal states (separated by --- lines)")
    s.add_argument("--model", default="site_src/assets/suggest_model.json")
    s.add_argument("--goals", required=True, help="text file of goal states, or - for standard input")
    a = ap.parse_args(argv)
    if a.cmd == "fit":
        ev = json.loads(Path(a.eval_summary).read_text()) if a.eval_summary else {}
        exp = ev.get("export", {})
        fit_all(a.labels, a.steps, a.out, a.premise, a.corpus, weights=exp.get("pooling"), stall=exp.get("stall") if a.with_stall else None,
                detour=exp.get("detour"))
    else:
        import sys

        text = sys.stdin.read() if a.goals == "-" else Path(a.goals).read_text()
        print(json.dumps(Suggester(a.model).run(read_goals(text)), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
