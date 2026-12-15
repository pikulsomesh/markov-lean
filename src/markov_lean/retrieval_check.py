"""Premise retrieval with and without the step's area: does knowing the area help or hurt a real retriever?

    python -m markov_lean.retrieval_check \\
        --premise results/premise-switches/all_proofs/labels.parquet \\
        --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \\
        --corpus data/leandojo/leandojo_train.parquet data/leandojo/leandojo_val.parquet \\
                 data/leandojo/leandojo_test.parquet \\
        --out results/robustness/retrieval_check --cache /tmp/work/retrieval_cache

No API call.  About 15 minutes on two CPU cores, more than half of it in the goal-text area models (cached).

**Question.**  The paper counts that limiting premise retrieval to lemmas from the goal's own area
would exclude a cited premise on a third of steps.  That count uses no retriever.  This module runs a
retriever and measures recall with and without area information.

**Premise corpus.**  Every theorem of the LeanDojo Benchmark 4 Mathlib tables (train, val and test),
the same 61,540 names that place cited lemmas in files for the premise labels, so the Mathlib version
matches the sample exactly.  A premise's text is its full name followed by its statement, taken as the
goal before the first tactic of its own proof (the hypotheses and the conclusion, pretty-printed by
Lean).  The corpus holds only theorems with a tactic proof: definitions, instances and lemmas proved by
a term are missing, so it is a fraction of LeanDojo's full premise corpus.

**Steps and targets.**  Steps the two Claude judges labelled with the same two-digit MSC 2020 class
(Mathematics Subject Classification), with at least one cited premise found in the corpus.  Cited
premises are the lemma names parsed from the tactic text and resolved exactly or inside the theorem's
own namespaces (the "strict" resolver tiers of ``bridge_lemmas``); the theorem being proved is never a
target or a candidate.  A step *switches* when the consensus area of the next step differs from its
own, and *stays* when it is the same.

**Retrievers.**

1. BM25 (Okapi best matching 25), a bag-of-words ranking: a premise scores the sum, over the distinct
   terms of the goal, of the term's inverse document frequency times a saturating function of how often
   the term occurs in the premise, normalised by premise length (k1 = 1.2, b = 0.75).  Terms are the
   lower-cased identifiers of the text, their dotted and underscored parts, and the non-ASCII symbols.
2. BM25 with a popularity prior: the BM25 score divided by the query's top score, plus gamma times the
   premise's log citation count in Mathlib proofs from files in the other four folds (normalised to
   [0, 1]); gamma tuned on the tuning fold.

The LeanDojo ReProver dense retriever was planned as a third; see REPORT.md for why it was not run.

**Conditions** for each retriever:

* ``none``: no filter.
* ``area``: hard filter to premises whose area (the MSC class of their Mathlib folder,
  ``configs/premise_msc.yaml`` with glue folders keeping their code) equals the step's consensus area.
* ``area_wl``: ``area`` plus an infrastructure whitelist that is always allowed (:func:`is_infrastructure`).
* ``file``: hard filter to the area of the theorem's own file (the file-area baseline).
* ``file_wl``: ``file`` plus the whitelist.
* ``stmt``: hard filter to premises whose folder area equals the area of the theorem statement (the judges'
  consensus whole-proof label, which the judge prompt defines as the area of the theorem's statement).
  A step whose theorem has no consensus statement area is left unfiltered.
* ``stmt_wl``: ``stmt`` plus the whitelist.
* ``content``: hard filter to premises whose *content* area equals the step's consensus area.  A premise's
  content area is the top area the goal-text model of :func:`area_models` (trained on the judged step goals
  of the other folds) gives its statement, so it describes what the lemma says rather than where it is filed.
* ``content_wl``: ``content`` plus the whitelist.
* ``pred3_wl``: hard filter to the three areas a goal-text model predicts for the current step, plus the
  whitelist (what a prover could do without judges).
* ``boost_area``: no filter; premises in the step's consensus area get a bonus beta added to the score
  divided by the query's top score.
* ``boost_next3``: the same bonus for premises in the three areas a goal-text model predicts for the
  next step.

Boost sizes and gamma are tuned on one fold of the data (folds are Mathlib files hashed into five
groups) to maximise mean recall@10 over all steps; every number reported comes from the other four.

**Metric.**  Recall@k of a step is the share of its cited premises that appear among the k premises the
retriever ranks highest (ties broken uniformly at random, in expectation).  We report its mean over
steps for k in {1, 10, 50, 100}, and recall@all, the share of cited premises the filter lets through at
all.  95% intervals: 2,000 bootstraps over proofs; differences between conditions are paired.

**Removed premises.**  For each filter, the number and share of target premises (cited lemmas the corpus
holds) that the filter takes out of the candidate pool entirely, so that no retriever using it can rank
them; counted over targets, split by stay and switch steps, with the share of steps that lose at least one
target.  Soft bonuses remove nothing by construction.  The four notions of area are kept apart: the current
goal's area (judges), the theorem statement's area (judges' whole-proof label), the area of the folder a
lemma is filed in, and the area of the lemma's content (goal-text model on its statement); the theorem's own
file folder is a fifth anchor, used by ``file``.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``recall.csv``, ``removed.csv``, ``tuning.csv``.

**Extended run** (``--reframe``, default ``--out results/reframe/retrieval``): the same steps, targets and
folds with four retrievers (BM25, BM25 + popularity, latent semantic analysis over TF-IDF with a 256-dimension
truncated SVD, which is not a neural embedder, and its reciprocal rank fusion with BM25), recall@10/50/100 and
the mean reciprocal rank, the conditions of ``REFRAME_CONDITIONS`` (hard filter with fallback, a bonus for
premises of other areas, and the same filter and bonus with a random area drawn from the step's proof or from
all judged steps), and splits by step (stay, switch) and by proof (with or without an area transition).  It
leaves the run above and its outputs unchanged.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import time
from pathlib import Path
from typing import Any, Iterable

import numpy as np
import pandas as pd
from scipy import sparse

KEY = ["proof_id", "step"]
KS = (1, 10, 50, 100)
FOLDS = 5
TUNE_FOLD = 0
BETAS = (0.0, 0.02, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
GAMMAS = (0.0, 0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
CONDITIONS = ("none", "area", "area_wl", "stmt", "stmt_wl", "file", "file_wl", "content", "content_wl",
              "pred3_wl", "boost_area", "boost_next3", "boost_area_sw", "boost_next3_sw")
HARD = ("area", "area_wl", "stmt", "stmt_wl", "file", "file_wl", "content", "content_wl", "pred3_wl")
# Which area of the step (or its theorem) each condition compares with which area of the premise.
FILTER_NOTIONS = {
    "none": ("", ""),
    "area": ("current goal (judges)", "premise folder"),
    "area_wl": ("current goal (judges)", "premise folder"),
    "stmt": ("theorem statement (judges)", "premise folder"),
    "stmt_wl": ("theorem statement (judges)", "premise folder"),
    "file": ("theorem's file folder", "premise folder"),
    "file_wl": ("theorem's file folder", "premise folder"),
    "content": ("current goal (judges)", "premise content (goal-text model)"),
    "content_wl": ("current goal (judges)", "premise content (goal-text model)"),
    "pred3_wl": ("current goal (goal-text model, top 3)", "premise folder"),
    "boost_area": ("current goal (judges)", "premise folder"),
    "boost_next3": ("next goal (goal-text model, top 3)", "premise folder"),
    "boost_area_sw": ("current goal (judges)", "premise folder"),
    "boost_next3_sw": ("next goal (goal-text model, top 3)", "premise folder"),
}
RETRIEVERS = ("bm25", "bm25_pop")
CONDITION_NOTES = {
    "none": "no filter",
    "area": "hard filter: premise area equals the step's consensus area",
    "area_wl": "hard filter to the step's area, infrastructure whitelist always allowed",
    "file": "hard filter: premise area equals the area of the theorem's file",
    "file_wl": "hard filter to the file's area, infrastructure whitelist always allowed",
    "stmt": "hard filter: premise area equals the theorem statement's area (judges' whole-proof label; steps "
            "whose theorem has no consensus statement area are left unfiltered)",
    "stmt_wl": "hard filter to the theorem statement's area, infrastructure whitelist always allowed",
    "content": "hard filter: premise content area (goal-text model on its statement) equals the step's consensus area",
    "content_wl": "hard filter on premise content area, infrastructure whitelist always allowed",
    "pred3_wl": "hard filter to the 3 areas a goal-text model predicts for this step, plus the whitelist",
    "boost_area": "no filter; bonus for premises in the step's consensus area",
    "boost_next3": "no filter; bonus for premises in the 3 areas predicted for the next step",
    "boost_area_sw": "as boost_area, with beta tuned for switch steps (an upper bound: a prover does not know "
                     "which steps switch)",
    "boost_next3_sw": "as boost_next3, with beta tuned for switch steps (the same upper bound)",
}

# Infrastructure whitelist by name.  A premise is infrastructure when its folder maps to no area or to a
# glue folder (logic, sets, basic order, ordered-ring inequalities, basic group and ring identities), when
# it lies outside Mathlib, or when the last part of its name is about casts, coercions or algebra maps, or
# is one of the basic ring and order identities below.
INFRA_NAME_RE = re.compile(r"(^|_)(cast|coe|coe_\w+|natCast|intCast|ratCast|ofNat|algebraMap|toReal|toNNReal|"
                           r"ofReal|lift)(_|$)|^(cast|coe|natCast|intCast|ofNat|algebraMap)", re.IGNORECASE)
BASIC_IDENTITIES = frozenset("""
mul_comm mul_assoc mul_left_comm mul_right_comm add_comm add_assoc add_left_comm add_right_comm
mul_one one_mul mul_zero zero_mul add_zero zero_add sub_zero zero_sub sub_self neg_neg neg_zero
mul_add add_mul mul_sub sub_mul neg_mul mul_neg neg_add sub_eq_add_neg add_sub_cancel sub_add_cancel
add_sub_assoc sub_sub sub_neg_eq_add two_mul mul_two pow_two sq pow_zero pow_one pow_succ pow_add pow_mul
mul_pow div_eq_mul_inv mul_inv_cancel inv_mul_cancel div_self one_div div_one mul_div_assoc smul_eq_mul
le_refl le_rfl le_trans lt_trans le_of_lt le_of_eq lt_of_le_of_lt lt_of_lt_of_le le_antisymm lt_irrefl
not_lt not_le ne_of_gt ne_of_lt lt_iff_le_and_ne le_iff_lt_or_eq max_le le_max_left le_max_right min_le_left
min_le_right le_min add_le_add add_lt_add mul_le_mul mul_lt_mul mul_pos mul_nonneg add_pos add_nonneg
sub_nonneg sub_pos abs_nonneg pow_pos pow_nonneg sq_nonneg zero_lt_one zero_le_one one_pos two_pos
eq_comm ne_comm eq_self_iff_true true_and and_true not_not
""".split())


# ----------------------------------------------------------------------------- text and metric


_DAGGER = re.compile(r"✝[⁰¹²³⁴⁵⁶⁷⁸⁹]*")
_IDENT = re.compile(r"[A-Za-z][A-Za-z0-9_']*(?:\.[A-Za-z][A-Za-z0-9_']*)*")
_SYMBOL = re.compile(r"[^\x00-\x7F\s]")


def tokenize(text: Any) -> list[str]:
    """Lower-cased identifiers, their dotted and underscored parts (2+ characters), and non-ASCII symbols."""
    if not isinstance(text, str) or not text:
        return []
    t = _DAGGER.sub("", text)
    out: list[str] = []
    for m in _IDENT.finditer(t):
        w = m.group(0).lower()
        out.append(w)
        parts = [p for p in re.split(r"[._']", w) if len(p) >= 2]
        if len(parts) > 1:
            out += parts
    out += _SYMBOL.findall(_IDENT.sub(" ", t))
    return out


def file_fold(path: Any, folds: int = FOLDS) -> int:
    """A stable fold for a Mathlib file (hash of its path), so folds group whole files."""
    return int(hashlib.md5(str(path).encode()).hexdigest()[:8], 16) % folds


def is_infrastructure(name: str, area_code: str | None, glue_code: str | None) -> bool:
    """Always-allowed premise: no area at all, a glue folder, a cast/coercion/algebra-map name or a basic identity."""
    if not isinstance(glue_code, str):  # null folder (Data/*, Tactic, Init, ...) or outside Mathlib
        return True
    if not isinstance(area_code, str):  # a glue folder (logic, sets, basic order, ...)
        return True
    last = name.split(".")[-1]
    return bool(INFRA_NAME_RE.search(last)) or last in BASIC_IDENTITIES


def expected_hits(rows: np.ndarray, target: np.ndarray, allowed: np.ndarray | None, ks: Iterable[int]) -> np.ndarray:
    """Probability that each target premise is among the top k allowed candidates, ties in random order.

    ``rows``: scores of each target's query over the corpus (J x N; disallowed or excluded candidates may
    be ``-inf``); ``target``: the target's column per row; ``allowed``: J x N mask (None: all allowed).
    With g allowed candidates scoring above the target and m others tied with it, the target's position is
    uniform on g+1 .. g+m+1, so P(position <= k) = clip((k - g) / (m + 1), 0, 1).  A disallowed target
    scores 0 for every k.  Returns J x len(ks).
    """
    ks = np.asarray(list(ks), float)
    J = len(target)
    st = rows[np.arange(J), target]
    gt = rows > st[:, None]
    eq = rows == st[:, None]
    if allowed is not None:
        gt &= allowed
        eq &= allowed
        ok = allowed[np.arange(J), target] & np.isfinite(st)
    else:
        ok = np.isfinite(st)
    g = gt.sum(1).astype(float)
    m = eq.sum(1).astype(float) - 1.0
    m = np.maximum(m, 0.0)
    p = np.clip((ks[None, :] - g[:, None]) / (m[:, None] + 1.0), 0.0, 1.0)
    return p * ok[:, None]


def step_recall(hits: np.ndarray, step_of_target: np.ndarray, n_steps: int) -> np.ndarray:
    """Mean over each step's targets of a per-target hit value (targets x columns -> steps x columns)."""
    hits = np.asarray(hits, float)
    if hits.ndim == 1:
        hits = hits[:, None]
    num = np.zeros((n_steps, hits.shape[1]))
    np.add.at(num, step_of_target, hits)
    den = np.bincount(step_of_target, minlength=n_steps).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        return num / den[:, None]


class BM25:
    """Okapi BM25 over a fixed corpus; query terms count once each."""

    def __init__(self, k1: float = 1.2, b: float = 0.75, min_df: int = 1):
        self.k1, self.b, self.min_df = k1, b, min_df

    def fit(self, docs: list[str]) -> "BM25":
        from sklearn.feature_extraction.text import CountVectorizer

        self.vec = CountVectorizer(analyzer=tokenize, min_df=self.min_df, dtype=np.float32)
        tf = self.vec.fit_transform(docs).tocsr()
        N = tf.shape[0]
        df = np.bincount(tf.indices, minlength=tf.shape[1])
        self.idf = np.log((N - df + 0.5) / (df + 0.5) + 1.0).astype(np.float32)
        dl = np.asarray(tf.sum(1)).ravel()
        norm = self.k1 * (1 - self.b + self.b * dl / max(dl.mean(), 1e-9))
        w = tf.copy()
        rows = np.repeat(np.arange(N), np.diff(tf.indptr))
        w.data = (tf.data * (self.k1 + 1) / (tf.data + norm[rows])) * self.idf[tf.indices]
        self.W = w.T.tocsr().astype(np.float32)  # terms x docs
        self.n_docs = N
        return self

    def query_matrix(self, queries: list[str]) -> sparse.csr_matrix:
        q = self.vec.transform(queries).tocsr()
        q.data[:] = 1.0
        return q

    def scores(self, q: sparse.csr_matrix) -> np.ndarray:
        return np.asarray((q @ self.W).todense(), dtype=np.float32)


def row_normalise(S: np.ndarray) -> np.ndarray:
    """Scores divided by the query's top finite score (1 when it is not positive)."""
    fin = np.where(np.isfinite(S), S, -np.inf)
    top = fin.max(1)
    top = np.where(top > 0, top, 1.0)
    return S / top[:, None]


def area_mask(doc_area: np.ndarray, areas: np.ndarray) -> np.ndarray:
    """Rows x docs: the document's area is in the row's area set (areas: rows x a, -1 entries ignored)."""
    areas = np.asarray(areas)
    if areas.ndim == 1:
        areas = areas[:, None]
    m = np.zeros((areas.shape[0], len(doc_area)), bool)
    for j in range(areas.shape[1]):
        a = areas[:, j]
        m |= (doc_area[None, :] == a[:, None]) & (a[:, None] >= 0)
    return m


# ----------------------------------------------------------------------------- inputs


def load_corpus(paths: list[str | Path], amap) -> pd.DataFrame:
    """One row per uniquely filed theorem: name, file, text (name and statement), area index, whitelist, fold."""
    from .msc import CODES

    code_index = {c: i for i, c in enumerate(CODES)}

    cols = ["proof_id", "step", "theorem", "file_path", "state_before"]
    t = pd.concat([pd.read_parquet(p, columns=cols) for p in paths], ignore_index=True)
    files = t[["theorem", "file_path"]].drop_duplicates().groupby("theorem")["file_path"].agg(list)
    uniq = files[files.map(len) == 1].map(lambda x: x[0])
    first = t.sort_values(["proof_id", "step"]).drop_duplicates("theorem")
    first = first[first["theorem"].isin(uniq.index)]
    c = pd.DataFrame({"name": first["theorem"].astype(str).values, "file": first["file_path"].astype(str).values,
                      "statement": first["state_before"].fillna("").astype(str).values})
    c = c.sort_values("name").reset_index(drop=True)
    c["text"] = c["name"] + "\n" + c["statement"]
    # lists, not columns: pandas would turn None into NaN
    area_code = [amap.area(f, glue=False) for f in c["file"]]
    glue_code = [amap.area(f, glue=True) for f in c["file"]]
    c["infra"] = [is_infrastructure(n, a, g) for n, a, g in zip(c["name"], area_code, glue_code)]
    c["area"] = [code_index.get(g, -1) if g else -1 for g in glue_code]
    c["fold"] = [file_fold(f) for f in c["file"]]
    return c.drop(columns="statement")


def popularity(premise: pd.DataFrame, resolver, name_ix: dict[str, int], folds: int = FOLDS) -> np.ndarray:
    """Citations of each corpus premise, by the fold of the citing proof's file (folds x N), strict tiers only."""
    from .bridge_lemmas import canonical, canonical_names

    by_last = canonical_names(resolver)
    pop = np.zeros((folds, len(name_ix)), np.float64)
    sub = premise[premise["cited"].fillna("") != ""]
    for cited, thm, f in zip(sub["cited"], sub["theorem"].fillna(""), sub["file_path"]):
        fo = file_fold(f, folds)
        for n in cited.split():
            _, tier = resolver.resolve(n, thm)
            if tier is None:
                continue
            lemma, _ = canonical(resolver, by_last, n, thm, tier)
            j = name_ix.get(lemma)
            if j is not None and lemma != thm:
                pop[fo, j] += 1
    return pop


def popularity_prior(pop: np.ndarray) -> np.ndarray:
    """For each fold f, log(1 + citations from the other folds), scaled to [0, 1]."""
    tot = pop.sum(0)
    out = np.log1p(tot[None, :] - pop)
    return (out / np.maximum(out.max(1, keepdims=True), 1e-9)).astype(np.float32)


def area_models(st: pd.DataFrame, folds: int = FOLDS, say=print, extra: pd.DataFrame | None = None
                ) -> tuple[np.ndarray, np.ndarray, np.ndarray | None]:
    """Out-of-fold top-3 areas for the current step (goal text) and for the next step (goal text + area).

    Logistic regressions on TF-IDF (term frequency times inverse document frequency) features of the
    goal's identifiers; the next-step model also sees the step's consensus area.  Trained on the
    labelled steps of the other folds.  Returns two arrays (rows of ``st`` x 3) of area indices, and a
    third for the rows of ``extra`` (columns ``text, fold``; None when not given): the current-step model
    applied to other texts of the same fold, such as premise statements (their content area).
    """
    from scipy.sparse import hstack
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression

    from .bridge_lemmas import K

    cur = np.full((len(st), 3), -1, np.int64)
    nxt = np.full((len(st), 3), -1, np.int64)
    eye = sparse.identity(K, format="csr", dtype=np.float64)
    ext = None if extra is None else np.full((len(extra), 3), -1, np.int64)
    for f in range(folds):
        tr = (st["fold"] != f).to_numpy()
        te = (st["fold"] == f).to_numpy()
        xe = None if extra is None else (extra["fold"] == f).to_numpy()
        if not te.any() and (xe is None or not xe.any()):
            continue
        vec = TfidfVectorizer(token_pattern=r"[A-Za-z_][A-Za-z0-9_.']+", min_df=3, max_features=30000,
                              sublinear_tf=True)
        a = st[tr & (st["goal"] >= 0).to_numpy()]
        xa = vec.fit_transform(a["text"])
        lr = LogisticRegression(max_iter=300, C=2.0).fit(xa, a["goal"])
        if xe is not None and xe.any():
            pe = lr.predict_proba(vec.transform(extra.loc[xe, "text"]))
            ext[xe] = lr.classes_[np.argsort(-pe, 1)[:, :3]]
        if not te.any():
            continue
        xb_text = vec.transform(st.loc[te, "text"])
        p = lr.predict_proba(xb_text)
        cur[te] = lr.classes_[np.argsort(-p, 1)[:, :3]]
        a2 = a[a["goal_next"] >= 0]
        x2 = hstack([vec.transform(a2["text"]), eye[a2["goal"].to_numpy()] * 3]).tocsr()
        gb = st.loc[te, "goal"].to_numpy().clip(min=0)
        xb2 = hstack([xb_text, eye[gb] * 3]).tocsr()
        lr2 = LogisticRegression(max_iter=300, C=2.0).fit(x2, a2["goal_next"])
        p2 = lr2.predict_proba(xb2)
        nxt[te] = lr2.classes_[np.argsort(-p2, 1)[:, :3]]
        say(f"retrieval-check: area models fold {f} done ({te.sum()} steps)")
    return cur, nxt, ext


def premise_statement(text: str) -> str:
    """The statement part of a corpus text (name on the first line, statement after it)."""
    return text.split("\n", 1)[1] if "\n" in text else ""


def prepare(premise_path, labels_path, steps_path, corpus_paths, cache: Path, say=print) -> dict:
    """Corpus, evaluation steps with targets, popularity and area predictions; cached in ``cache``."""
    from .bridge_lemmas import load
    from .bridges import read_table
    from .premise_areas import STRICT_TIERS, AreaMap, Resolver, build_index

    cache.mkdir(parents=True, exist_ok=True)
    done = cache / "prepared.json"
    if done.exists():
        say("retrieval-check: using cached inputs")
        return json.loads(done.read_text())
    amap = AreaMap.load()
    say("retrieval-check: corpus")
    corpus = load_corpus(corpus_paths, amap)
    name_ix = {n: i for i, n in enumerate(corpus["name"])}
    say(f"retrieval-check: {len(corpus)} premises; resolving citations")
    premise = read_table(premise_path)
    data = load(premise, read_table(labels_path), read_table(steps_path))
    st, cites = data.steps.copy(), data.cites
    steps = pd.read_parquet(steps_path, columns=["proof_id", "step", "state_before"])
    steps["proof_id"] = steps["proof_id"].astype(str)
    st = st.merge(steps.rename(columns={"state_before": "text"}), on=KEY, how="left")
    st["text"] = st["text"].fillna("")
    st["fold"] = [file_fold(f) for f in st["file_path"].fillna("")]
    st["self_ix"] = [name_ix.get(t, -1) for t in st["theorem"].fillna("")]

    # coverage of cited names (judged steps with a consensus area)
    resolver = Resolver(build_index([premise.assign(proof_id=premise["proof_id"].astype(str))]), amap)
    goal_steps = st[st["goal"] >= 0]
    n_names = sum(len(c.split()) for c in premise.merge(goal_steps[KEY], on=KEY)["cited"].fillna("") if c)
    strict = cites[cites["tier"].isin(STRICT_TIERS)].copy()
    strict["doc"] = strict["lemma"].map(name_ix).fillna(-1).astype(int)
    strict = strict[strict["sidx"].isin(goal_steps.index)]
    found = strict[(strict["doc"] >= 0)]
    found = found[found["doc"].to_numpy() != st.loc[found["sidx"], "self_ix"].to_numpy()]
    found = found.drop_duplicates(["sidx", "doc"])
    any_cite = premise.merge(goal_steps[KEY], on=KEY)
    coverage = {
        "corpus_premises": int(len(corpus)),
        "corpus_infra_share": float(corpus["infra"].mean()),
        "corpus_with_area_share": float((corpus["area"] >= 0).mean()),
        "judged_steps_with_area": int(len(goal_steps)),
        "judged_steps_citing_any_name": int((any_cite["n_cited"] > 0).sum()),
        "cited_names_in_judged_steps": int(n_names),
        "cited_names_resolved_strict": int(len(strict)),
        "cited_names_found_in_corpus": int(len(found)),
        "share_cited_names_found": float(len(found) / max(n_names, 1)),
        "steps_with_found_premise": int(found["sidx"].nunique()),
        "steps_all_cited_found": None,
    }
    nf = found.groupby("sidx").size()
    nc = any_cite.set_index(KEY)["n_cited"]
    keyed = st.loc[nf.index, KEY]
    allc = (nf.values >= nc.reindex(pd.MultiIndex.from_frame(keyed)).fillna(0).values)
    coverage["steps_all_cited_found"] = int(allc.sum())
    ev = st.loc[nf.index].copy()
    ev["all_found"] = allc
    ev["sidx"] = ev.index
    ev = ev.reset_index(drop=True)
    tg = found[["sidx", "doc"]].merge(ev[["sidx"]].reset_index().rename(columns={"index": "row"}), on="sidx")
    say(f"retrieval-check: {len(ev)} evaluation steps, {len(tg)} target premises; popularity")
    pop = popularity(premise, resolver, name_ix)
    am = cache / "area_models.npz"
    if am.exists() and "content3" in np.load(am).files:
        z = np.load(am)
        cur3, nxt3, content3 = z["cur3"], z["nxt3"], z["content3"]
    else:
        say("retrieval-check: area models (steps, and premise statements for their content area)")
        extra = pd.DataFrame({"text": [premise_statement(t) for t in corpus["text"]], "fold": corpus["fold"]})
        cur3, nxt3, content3 = area_models(st[["goal", "goal_next", "fold", "text"]].reset_index(drop=True),
                                           say=say, extra=extra)
        np.savez(am, cur3=cur3, nxt3=nxt3, content3=content3)
    corpus["content_area"] = content3[:, 0]
    ev["pred_cur"] = list(cur3[ev["sidx"].to_numpy()])
    ev["pred_next"] = list(nxt3[ev["sidx"].to_numpy()])
    acc = {"cur_top1": float((cur3[:, 0] == st["goal"].to_numpy())[st["goal"].to_numpy() >= 0].mean()),
           "cur_top3": float((cur3 == st["goal"].to_numpy()[:, None]).any(1)[st["goal"].to_numpy() >= 0].mean())}
    m = (st["goal_next"] >= 0).to_numpy()
    sw = m & (st["goal_next"] != st["goal"]).to_numpy()
    acc["next_top3"] = float((nxt3 == st["goal_next"].to_numpy()[:, None]).any(1)[m].mean())
    acc["next_top3_switch"] = float((nxt3 == st["goal_next"].to_numpy()[:, None]).any(1)[sw].mean())
    fa = corpus["area"].to_numpy()
    acc["premise_content_equals_folder"] = float((content3[:, 0] == fa)[fa >= 0].mean())
    acc["premise_folder_in_content_top3"] = float((content3 == fa[:, None]).any(1)[fa >= 0].mean())
    corpus.to_parquet(cache / "corpus.parquet", index=False)
    ev[["proof_id", "step", "pidx", "fold", "goal", "goal_next", "move", "file_area", "proof_area", "self_ix",
        "all_found", "text"]].assign(pred_cur=[list(x) for x in ev["pred_cur"]],
                                     pred_next=[list(x) for x in ev["pred_next"]]
                                     ).to_parquet(cache / "steps.parquet", index=False)
    tg[["row", "doc"]].to_parquet(cache / "targets.parquet", index=False)
    np.save(cache / "popularity.npy", pop)
    meta = {"coverage": coverage, "area_model_accuracy": acc, "data": data.notes}
    done.write_text(json.dumps(meta, indent=1, default=str))
    return meta


# ----------------------------------------------------------------------------- evaluation


class Scorer:
    """Scores and masks for one batch of evaluation steps under every condition."""

    def __init__(self, S: np.ndarray, ev: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray):
        self.S = S
        self.doc_area = corpus["area"].to_numpy()
        self.infra = corpus["infra"].to_numpy()
        self.ev = ev
        self.prior = prior
        self.Sn = row_normalise(S)
        g = ev["goal"].to_numpy()[:, None]
        self.m_area = area_mask(self.doc_area, g)
        self.m_file = area_mask(self.doc_area, ev["file_area"].to_numpy()[:, None])
        # the theorem statement's area (no consensus: the step is left unfiltered) and the premises' content
        # area (absent in older caches: no premise passes)
        stmt = ev["proof_area"].to_numpy() if "proof_area" in ev else np.full(len(ev), -1)
        self.m_stmt = area_mask(self.doc_area, stmt[:, None]) | (stmt < 0)[:, None]
        content = corpus["content_area"].to_numpy() if "content_area" in corpus else np.full(len(corpus), -1)
        self.m_content = area_mask(content, g)
        self.m_cur3 = area_mask(self.doc_area, np.stack(ev["pred_cur"].to_numpy()))
        self.m_next3 = area_mask(self.doc_area, np.stack(ev["pred_next"].to_numpy()))

    def base(self, retriever: str, gamma: float) -> np.ndarray:
        if retriever == "bm25":
            return self.S
        return self.Sn + gamma * self.prior[self.ev["fold"].to_numpy()]

    def condition(self, retriever: str, cond: str, gamma: float = 0.0, beta: float = 0.0
                  ) -> tuple[np.ndarray, np.ndarray | None]:
        b = self.base(retriever, gamma)
        wl = self.infra[None, :]
        if cond == "none":
            return b, None
        if cond == "area":
            return b, self.m_area
        if cond == "area_wl":
            return b, self.m_area | wl
        if cond == "file":
            return b, self.m_file
        if cond == "file_wl":
            return b, self.m_file | wl
        if cond == "stmt":
            return b, self.m_stmt
        if cond == "stmt_wl":
            return b, self.m_stmt | wl
        if cond == "content":
            return b, self.m_content
        if cond == "content_wl":
            return b, self.m_content | wl
        if cond == "pred3_wl":
            return b, self.m_cur3 | wl
        nb = row_normalise(b) if retriever == "bm25" else b
        cond = cond.removesuffix("_sw")
        if cond == "boost_area":
            return nb + beta * self.m_area, None
        if cond == "boost_next3":
            return nb + beta * self.m_next3, None
        raise ValueError(cond)


def _hits(sc: Scorer, rows: np.ndarray, docs: np.ndarray, retriever: str, cond: str, gamma: float, beta: float,
          ks) -> np.ndarray:
    scores, allowed = sc.condition(retriever, cond, gamma, beta)
    ks_all = list(ks) + [sc.S.shape[1]]
    return expected_hits(scores[rows], docs, None if allowed is None else allowed[rows], ks_all)


def batches(ev: pd.DataFrame, tg: pd.DataFrame, size: int):
    for lo in range(0, len(ev), size):
        hi = min(lo + size, len(ev))
        t = tg[(tg["row"] >= lo) & (tg["row"] < hi)]
        yield lo, hi, t["row"].to_numpy() - lo, t["doc"].to_numpy(), t.index.to_numpy()


def score_batch(bm: BM25, ev: pd.DataFrame, lo: int, hi: int) -> np.ndarray:
    S = bm.scores(bm.query_matrix(ev["text"].iloc[lo:hi].tolist()))
    si = ev["self_ix"].to_numpy()[lo:hi]
    r = np.where(si >= 0)[0]
    S[r, si[r]] = -np.inf
    return S


def _tuning_rows(e: pd.DataFrame, rec: np.ndarray, grid: list[tuple]) -> list[dict]:
    subsets = (("all", np.ones(len(e), bool)), ("switch", (e["move"] == 2).to_numpy()),
               ("stay", (e["move"] == 1).to_numpy()))
    return [dict(retriever=r, condition=c, gamma=g, beta=b, steps=len(e),
                 **{f"recall10_{n}": float(np.nanmean(rec[m, i])) for n, m in subsets})
            for i, (r, c, g, b) in enumerate(grid)]


def _grid_recall(bm: BM25, e: pd.DataFrame, t: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray,
                 grid: list[tuple], batch: int) -> np.ndarray:
    hit = np.zeros((len(t), len(grid)))
    for lo, hi, rows, docs, tix in batches(e, t, batch):
        sc = Scorer(score_batch(bm, e, lo, hi), e.iloc[lo:hi], corpus, prior)
        for i, (r, c, g, b) in enumerate(grid):
            hit[tix, i] = _hits(sc, rows, docs, r, c, g, b, (10,))[:, 0]
    return step_recall(hit, t["row"].to_numpy(), len(e))


def tune_gamma(bm: BM25, ev: pd.DataFrame, tg: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray, batch: int
               ) -> tuple[float, list[dict]]:
    """The popularity weight gamma of ``bm25_pop`` on the tuning fold (mean recall@10), with the tuning rows."""
    rows_t = ev.index[ev["fold"] == TUNE_FOLD]
    e = ev.loc[rows_t].reset_index(drop=True)
    remap = pd.Series(np.arange(len(rows_t)), index=rows_t)
    t = tg[tg["row"].isin(rows_t)].assign(row=lambda d: remap[d["row"]].to_numpy()).reset_index(drop=True)
    g1 = [("bm25_pop", "none", g, 0.0) for g in GAMMAS]
    tab = _tuning_rows(e, _grid_recall(bm, e, t, corpus, prior, g1, batch), g1)
    return max(tab, key=lambda x: x["recall10_all"])["gamma"], tab


def tune(bm: BM25, ev: pd.DataFrame, tg: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray, batch: int,
         say=print) -> tuple[dict, pd.DataFrame]:
    """Gamma (popularity), then beta (boosts) with gamma fixed, on the tuning fold; objective: mean recall@10."""
    gamma, tab = tune_gamma(bm, ev, tg, corpus, prior, batch)
    say(f"retrieval-check: tuned gamma = {gamma}")
    rows_t = ev.index[ev["fold"] == TUNE_FOLD]
    e = ev.loc[rows_t].reset_index(drop=True)
    remap = pd.Series(np.arange(len(rows_t)), index=rows_t)
    t = tg[tg["row"].isin(rows_t)].assign(row=lambda d: remap[d["row"]].to_numpy()).reset_index(drop=True)
    g2 = [(r, c, gamma, b) for r in RETRIEVERS for c in ("boost_area", "boost_next3") for b in BETAS]
    tab += _tuning_rows(e, _grid_recall(bm, e, t, corpus, prior, g2, batch), g2)
    tdf = pd.DataFrame(tab)
    tdf.loc[tdf["retriever"] == "bm25", "gamma"] = np.nan
    best = {"gamma": gamma}
    for r in RETRIEVERS:
        for c in ("boost_area", "boost_next3"):
            d = tdf[(tdf["retriever"] == r) & (tdf["condition"] == c)]
            best[f"{r}:{c}"] = float(d.loc[d["recall10_all"].idxmax(), "beta"])
            best[f"{r}:{c}_sw"] = float(d.loc[d["recall10_switch"].idxmax(), "beta"])
    say(f"retrieval-check: tuned {best}")
    return best, tdf


def evaluate(bm: BM25, ev: pd.DataFrame, tg: pd.DataFrame, corpus: pd.DataFrame, prior: np.ndarray, best: dict,
             batch: int, say=print) -> tuple[pd.DataFrame, np.ndarray, np.ndarray, list[tuple[str, str]], pd.DataFrame]:
    """Per-step recall at KS and at 'all' for every retriever and condition, on the evaluation folds."""
    keep = ev.index[ev["fold"] != TUNE_FOLD]
    e = ev.loc[keep].reset_index(drop=True)
    remap = pd.Series(np.arange(len(keep)), index=keep)
    t = tg[tg["row"].isin(keep)].assign(row=lambda d: remap[d["row"]].to_numpy()).reset_index(drop=True)
    combos = [(r, c) for r in RETRIEVERS for c in CONDITIONS]
    nk = len(KS) + 1
    H = np.zeros((len(t), len(combos) * nk), np.float32)
    t0 = time.time()
    for bi, (lo, hi, rows, docs, tix) in enumerate(batches(e, t, batch)):
        sc = Scorer(score_batch(bm, e, lo, hi), e.iloc[lo:hi], corpus, prior)
        for ci, (r, c) in enumerate(combos):
            H[tix, ci * nk:(ci + 1) * nk] = _hits(sc, rows, docs, r, c, best["gamma"], best.get(f"{r}:{c}", 0.0), KS)
        if bi % 10 == 0:
            say(f"retrieval-check: evaluated {hi}/{len(e)} steps ({time.time() - t0:.0f}s)")
    R = step_recall(H, t["row"].to_numpy(), len(e))
    ni = ~corpus["infra"].to_numpy()[t["doc"].to_numpy()]
    R_ni = step_recall(H[ni], t["row"].to_numpy()[ni], len(e))
    # target-level view: how the unfiltered retrievers rank premises inside and outside the step's area
    tl = t[["row", "doc"]].copy()
    tl["inside"] = corpus["area"].to_numpy()[tl["doc"]] == e["goal"].to_numpy()[tl["row"]]
    tl["infra"] = ~ni
    tl["move"] = e["move"].to_numpy()[tl["row"]]
    if "content_area" in corpus:
        tl["content_inside"] = corpus["content_area"].to_numpy()[tl["doc"]] == e["goal"].to_numpy()[tl["row"]]
    # whether each filter lets the target into the candidate pool at all (its recall@all, 0 or 1)
    for c in CONDITIONS:
        tl[f"allowed:{c}"] = H[:, combos.index(("bm25", c)) * nk + len(KS)] > 0.5
    for r in RETRIEVERS:
        ci = combos.index((r, "none"))
        for j, k in enumerate(KS):
            tl[f"{r}@{k}"] = H[:, ci * nk + j]
    return e, R, R_ni, combos, tl


def removal(tl: pd.DataFrame, pidx_of_row: np.ndarray, boot, conditions=CONDITIONS[1:]) -> tuple[dict, pd.DataFrame]:
    """What each filter takes out of the candidate pool: target premises with ``allowed:<cond>`` False.

    ``tl``: one row per target with ``row`` (its step), ``move`` (1 stay, 2 switch) and ``allowed:<cond>``
    columns; ``pidx_of_row``: the proof of each step row.  For all, stay and switch steps: the number of
    targets, the number and share removed, and the share of steps that lose at least one target, with
    bootstrap intervals over proofs (``boot``).
    """
    rows = tl["row"].to_numpy()
    tp = np.asarray(pidx_of_row)[rows]
    mv = tl["move"].to_numpy()
    subsets = {"all": np.ones(len(tl), bool), "stay": mv == 1, "switch": mv == 2}
    out, recs = {}, []
    for c in conditions:
        rem = ~tl[f"allowed:{c}"].to_numpy(bool)
        for sname, m in subsets.items():
            x = boot.ratio(tp[m], rem[m].astype(float))
            st_rows, inv = np.unique(rows[m], return_inverse=True)
            lost = np.zeros(len(st_rows))
            np.maximum.at(lost, inv, rem[m].astype(float))
            y = boot.ratio(np.asarray(pidx_of_row)[st_rows], lost)
            d = {"targets": int(m.sum()), "removed": int(rem[m].sum()),
                 "share": {"est": x["est"], "lo": x["lo"], "hi": x["hi"]}, "steps": int(len(st_rows)),
                 "steps_losing_one": {"est": y["est"], "lo": y["lo"], "hi": y["hi"]}}
            out.setdefault(c, {})[sname] = d
            recs.append(dict(condition=c, step_area=FILTER_NOTIONS[c][0], premise_area=FILTER_NOTIONS[c][1],
                             steps=sname, n_targets=d["targets"], n_removed=d["removed"], share=x["est"],
                             share_lo=x["lo"], share_hi=x["hi"], n_steps=d["steps"],
                             steps_losing_one=y["est"], steps_losing_one_lo=y["lo"], steps_losing_one_hi=y["hi"]))
    return out, pd.DataFrame(recs)


def notion_crosstab(tl: pd.DataFrame, pidx_of_row: np.ndarray, boot) -> dict:
    """Targets by whether their folder area and their content area equal the current goal's area."""
    if "content_inside" not in tl:
        return {}
    tp = np.asarray(pidx_of_row)[tl["row"].to_numpy()]
    fo, co = tl["inside"].to_numpy(bool), tl["content_inside"].to_numpy(bool)
    out = {"n": int(len(tl))}
    for name, v in (("folder_inside", fo), ("content_inside", co), ("both_inside", fo & co),
                    ("folder_only", fo & ~co), ("content_only", ~fo & co), ("neither", ~fo & ~co)):
        x = boot.ratio(tp, v.astype(float))
        out[name] = {"n": int(v.sum()), "est": x["est"], "lo": x["lo"], "hi": x["hi"]}
    x = boot.ratio(tp[~fo], co[~fo].astype(float))
    out["content_inside_given_folder_outside"] = {"n": int((~fo).sum()), "est": x["est"], "lo": x["lo"],
                                                  "hi": x["hi"]}
    x = boot.ratio(tp[fo], (~co[fo]).astype(float))
    out["content_outside_given_folder_inside"] = {"n": int(fo.sum()), "est": x["est"], "lo": x["lo"], "hi": x["hi"]}
    return out


def summarise(e: pd.DataFrame, R: np.ndarray, R_ni: np.ndarray, combos, n_boot: int, seed: int,
              tl: pd.DataFrame | None = None) -> tuple[dict, pd.DataFrame]:
    from .bridge_lemmas import Boot, interval

    proofs = {p: i for i, p in enumerate(dict.fromkeys(e["proof_id"]))}
    pidx = e["proof_id"].map(proofs).to_numpy()
    boot = Boot(len(proofs), n_boot, seed)
    nk = len(KS) + 1
    klab = [str(k) for k in KS] + ["all"]
    subsets = {"all": np.ones(len(e), bool), "switch": (e["move"] == 2).to_numpy(),
               "stay": (e["move"] == 1).to_numpy(), "all_cited_found": e["all_found"].to_numpy(),
               "non_infra_targets": np.isfinite(R_ni[:, 0])}
    mats = {s: (R_ni if s == "non_infra_targets" else R) for s in subsets}
    rows, out = [], {}

    def mean_ci(v, m):
        r = boot.ratio(pidx[m], v[m])
        return {"est": r["est"], "lo": r["lo"], "hi": r["hi"]}

    for ci, (r, c) in enumerate(combos):
        for s, m in subsets.items():
            for j, k in enumerate(klab):
                v = mats[s][:, ci * nk + j]
                x = mean_ci(v, m)
                rows.append(dict(retriever=r, condition=c, steps=s, n_steps=int(m.sum()),
                                 n_proofs=int(len(np.unique(pidx[m]))), k=k, **x))
                out.setdefault(r, {}).setdefault(c, {}).setdefault(s, {})[k] = x
    # paired differences against the unfiltered retriever, and switch minus stay
    diffs = []
    for r in RETRIEVERS:
        base = combos.index((r, "none"))
        for c in CONDITIONS[1:]:
            ci = combos.index((r, c))
            for s in ("all", "switch", "stay", "non_infra_targets"):
                m, M = subsets[s], mats[s]
                for j, k in enumerate(klab):
                    d = M[:, ci * nk + j] - M[:, base * nk + j]
                    x = mean_ci(d, m)
                    diffs.append(dict(retriever=r, condition=c, steps=s, k=k, **x))
            # does the condition's effect differ between switch and stay steps?
            for j, k in enumerate(klab):
                d = R[:, ci * nk + j] - R[:, base * nk + j]
                sw, stay = subsets["switch"], subsets["stay"]
                a_s, b_s = boot.ratio(pidx[sw], d[sw]), boot.ratio(pidx[stay], d[stay])
                iv = interval(a_s["est"] - b_s["est"], a_s["_boot"] - b_s["_boot"])
                diffs.append(dict(retriever=r, condition=c, steps="switch_minus_stay", k=k, **iv))
    # the step's judged area against the file-area baseline (paired)
    for r in RETRIEVERS:
        for a_c, f_c in (("area", "file"), ("area_wl", "file_wl")):
            ia, jf = combos.index((r, a_c)), combos.index((r, f_c))
            for s in ("all", "switch", "stay"):
                m = subsets[s]
                for j, k in enumerate(klab):
                    x = mean_ci(R[:, ia * nk + j] - R[:, jf * nk + j], m)
                    diffs.append(dict(retriever=r, condition=f"{a_c}_minus_{f_c}", steps=s, k=k, **x))
    # whitelist: share of the hard-filter loss it removes, at recall@all and recall@100
    rescue = {}
    for r in RETRIEVERS:
        for hard, wl in (("area", "area_wl"), ("stmt", "stmt_wl"), ("file", "file_wl"), ("content", "content_wl")):
            for j, k in enumerate(klab):
                if k not in ("all", "100", "10"):
                    continue
                n0 = R[:, combos.index((r, "none")) * nk + j]
                h = R[:, combos.index((r, hard)) * nk + j]
                w = R[:, combos.index((r, wl)) * nk + j]
                a = boot.ratio(pidx, w - h)
                b = boot.ratio(pidx, n0 - h)
                iv = interval(a["est"] / b["est"] if b["est"] else float("nan"), a["_boot"] / b["_boot"])
                rescue[f"{r}:{hard}:{k}"] = iv
    targets = {}
    if tl is not None:
        tp = pidx[tl["row"].to_numpy()]
        groups = {"inside_area": tl["inside"].to_numpy(), "outside_area": ~tl["inside"].to_numpy(),
                  "outside_area_not_infra": (~tl["inside"] & ~tl["infra"]).to_numpy(),
                  "outside_area_infra": (~tl["inside"] & tl["infra"]).to_numpy()}
        for r in RETRIEVERS:
            for g, m in groups.items():
                targets.setdefault(r, {})[g] = {"n": int(m.sum())}
                for k in KS:
                    x = boot.ratio(tp[m], tl[f"{r}@{k}"].to_numpy()[m])
                    targets[r][g][str(k)] = {"est": x["est"], "lo": x["lo"], "hi": x["hi"]}
    removed, removed_df, crosstab = {}, pd.DataFrame(), {}
    if tl is not None and any(c.startswith("allowed:") for c in tl.columns):
        removed, removed_df = removal(tl, pidx, boot)
        crosstab = notion_crosstab(tl, pidx, boot)
    return ({"recall": out, "differences": diffs, "whitelist_share_of_loss_removed": rescue,
             "unfiltered_recall_by_target_area": targets, "removed": removed, "area_notions": crosstab},
            pd.DataFrame(rows), removed_df)


# ----------------------------------------------------------------------------- report


def _pc(x: dict | None, nd: int = 1) -> str:
    if not x or x.get("est") is None or not np.isfinite(x["est"]):
        return "n/a"
    return f"{100 * x['est']:.{nd}f}% [{100 * x['lo']:.{nd}f}, {100 * x['hi']:.{nd}f}]"


def _pp(x: dict | None, nd: int = 1) -> str:
    if not x or not np.isfinite(x.get("est", np.nan)):
        return "n/a"
    return f"{100 * x['est']:+.{nd}f} [{100 * x['lo']:+.{nd}f}, {100 * x['hi']:+.{nd}f}]"


def render(s: dict) -> str:
    cov, acc, tuned = s["coverage"], s["area_model_accuracy"], s["tuned"]
    rec, diff = s["results"]["recall"], s["results"]["differences"]

    def d(r, c, st, k):
        for x in diff:
            if x["retriever"] == r and x["condition"] == c and x["steps"] == st and x["k"] == k:
                return x
        return None

    L = ["# Premise retrieval with and without the step's area", "",
         "Does knowing a step's mathematical area help or hurt a real premise retriever? The paper's count "
         "(limiting retrieval to the goal's area would exclude a cited premise on 33.1% [31.9, 34.4] of steps) "
         "uses no retriever. Here a retriever ranks the whole premise corpus for each step's goal, and we measure "
         "how many of the step's cited premises it finds, with and without area information.", "",
         "## Plain-language summary", "", "SUMMARY_PLACEHOLDER", "",
         "## Definitions", "",
         "* **Area**: a two-digit MSC 2020 class (Mathematics Subject Classification). A step's area is the "
         "class both Claude judges gave its goal (the consensus). A premise's area is the class of its Mathlib "
         "folder (`configs/premise_msc.yaml`, glue folders keeping their code).",
         "* **Cited premises** (the targets): lemma names parsed from the tactic text and resolved exactly or "
         "inside the theorem's own namespaces, kept when the lemma is in the corpus. The theorem being proved "
         "is never a target or a candidate.",
         "* **Recall@k**: the share of a step's cited premises among the k premises the retriever ranks highest, "
         "averaged over steps (ties in random order, in expectation). **Recall@all** is the share a filter lets "
         "through at all, the ceiling for any retriever that uses the filter.",
         "* **BM25** (Okapi best matching 25): a bag-of-words ranking. Each distinct term of the goal adds its "
         "inverse document frequency (rarer terms weigh more) times a saturating function of how often it "
         "occurs in the premise, normalised by premise length (k1 = 1.2, b = 0.75). Terms are identifiers, "
         "their dotted and underscored parts, and non-ASCII symbols such as ∑ or ≤.",
         "* **BM25 + popularity**: BM25 divided by the query's top score, plus gamma times the premise's log "
         "citation count in Mathlib proofs from other folds, scaled to [0, 1]; gamma tuned on the tuning fold "
         f"(gamma = {tuned['gamma']}).",
         "* **Switch step**: the next step's consensus area differs from this step's. **Stay step**: it is the "
         "same. Steps whose next step has no consensus area count only in \"all\".",
         "* **Infrastructure whitelist** (always allowed in the `_wl` conditions): premises in folders that map "
         "to no area or to a glue folder (logic, sets, basic order, `Data/Fin`, `Data/Fintype`, `Data/List`, "
         "intervals, `Algebra/Order` inequalities, the basic group and ring identities), premises outside "
         "Mathlib, names whose last part is about casts, coercions or algebra maps (`cast`, `coe`, `natCast`, "
         "`intCast`, `ofNat`, `algebraMap`, `toReal`, `ofReal`, `lift`), and basic ring and order identities "
         "by name (`mul_comm`, `add_assoc`, `mul_one`, `sub_self`, `two_mul`, `le_trans`, `mul_pos`, "
         "`add_le_add`, `sq_nonneg` and about 120 others; `INFRA_NAME_RE` and `BASIC_IDENTITIES` in the module).",
         "", "Conditions:", ""]
    for c in CONDITIONS:
        L.append(f"* `{c}`: {CONDITION_NOTES[c]}" + (
            f" (tuned beta = {tuned.get('bm25:' + c)} for BM25, {tuned.get('bm25_pop:' + c)} with popularity;"
            " beta = 0 means no boost helped on the tuning fold, so the condition equals `none`)"
            if c.startswith("boost") else ""))
    L += ["", "## Data", "",
          f"* Corpus: {cov['corpus_premises']:,} premises, every uniquely filed theorem of the LeanDojo Benchmark 4 "
          "Mathlib tables (the same index that places cited lemmas for the premise labels, so the Mathlib "
          "version is the sample's own). Text: full name and statement (the goal before the first tactic of "
          f"its own proof). {100 * cov['corpus_infra_share']:.1f}% of premises are on the whitelist.",
          f"* Judged steps with a consensus area: {cov['judged_steps_with_area']:,}; "
          f"{cov['judged_steps_citing_any_name']:,} cite at least one name in the tactic text, "
          f"{cov['cited_names_in_judged_steps']:,} names in all.",
          f"* Cited names found in the corpus: {cov['cited_names_found_in_corpus']:,} "
          f"({100 * cov['share_cited_names_found']:.1f}% of cited names). The rest are local hypotheses the "
          "parser could not rule out, definitions, instances, term-proved lemmas and Lean core names, none of "
          "which the corpus holds.",
          f"* Evaluation steps: {cov['steps_with_found_premise']:,} with at least one found premise "
          f"({cov['steps_all_cited_found']:,} with every cited name found). Fold "
          f"{TUNE_FOLD} of 5 (Mathlib files hashed) tunes gamma and beta; all numbers below are on the other four "
          f"folds: {s['eval']['steps']:,} steps in {s['eval']['proofs']:,} proofs "
          f"({s['eval']['switch']:,} switch steps, {s['eval']['stay']:,} stay steps).",
          "* Goal-text area models (logistic regression on TF-IDF features, term frequency times inverse document "
          f"frequency of the goal's identifiers, trained out of fold): current area top-1 "
          f"{100 * acc['cur_top1']:.1f}%, top-3 {100 * acc['cur_top3']:.1f}%; next area top-3 "
          f"{100 * acc['next_top3']:.1f}% (on switch steps {100 * acc['next_top3_switch']:.1f}%).", ""]
    L += removal_section(s)
    L += ["## Recall of every retriever and filter", "",
          "Mean recall over all evaluation steps, and in brackets below each level the paired change against the "
          "same retriever with no filter (percentage points, 95% intervals over proofs). Every retriever and "
          "filter cell is in this one table; the per-retriever sections below add recall@1, recall@50, "
          "recall@all and the split by move type.", "",
          "| condition | step area | premise area | BM25 @10 | BM25 @100 | BM25 + pop. @10 | BM25 + pop. @100 |",
          "|---|---|---|---|---|---|---|"]
    for c in CONDITIONS:
        a, b = FILTER_NOTIONS[c]
        cells = []
        for r in RETRIEVERS:
            for k in ("10", "100"):
                lev = _pc(rec[r][c]["all"][k])
                cells.append(lev if c == "none" else f"{lev}<br>{_pp(d(r, c, 'all', k))}")
        L.append(f"| `{c}` | {a or 'none'} | {b or 'none'} | " + " | ".join(cells) + " |")
    L.append("")
    for r, title in (("bm25", "BM25"), ("bm25_pop", "BM25 + popularity")):
        L += [f"## {title}: recall on all evaluation steps", "",
              "| condition | recall@1 | recall@10 | recall@50 | recall@100 | recall@all |", "|---|---|---|---|---|---|"]
        for c in CONDITIONS:
            x = rec[r][c]["all"]
            L.append(f"| `{c}` | " + " | ".join(_pc(x[k]) for k in ("1", "10", "50", "100", "all")) + " |")
        L += ["", "Change against no filter (percentage points, paired):", "",
              "| condition | steps | recall@1 | recall@10 | recall@50 | recall@100 | recall@all |",
              "|---|---|---|---|---|---|---|"]
        for c in CONDITIONS[1:]:
            for st in ("all", "switch", "stay", "switch_minus_stay"):
                L.append(f"| `{c}` | {st.replace('_', ' ')} | " +
                         " | ".join(_pp(d(r, c, st, k)) for k in ("1", "10", "50", "100", "all")) + " |")
        L += ["", "Recall by move type:", "",
              "| condition | switch @10 | stay @10 | switch @100 | stay @100 | switch @all | stay @all |",
              "|---|---|---|---|---|---|---|"]
        for c in CONDITIONS:
            L.append(f"| `{c}` | " + " | ".join(_pc(rec[r][c][st][k]) for k in ("10", "100", "all")
                                                 for st in ("switch", "stay")) + " |")
        L.append("")
    L += ["## Cited premises outside the whitelist", "",
          "The same measures on each step's non-infrastructure cited premises only (steps with at least one; "
          f"{s['eval']['non_infra_steps']:,} steps). These are the lemmas a whitelist cannot rescue.", "",
          "| retriever | condition | recall@10 | recall@100 | recall@all | change @10 | change @100 | change @all |",
          "|---|---|---|---|---|---|---|---|"]
    for r in RETRIEVERS:
        for c in CONDITIONS:
            x = rec[r][c]["non_infra_targets"]
            ch = [_pp(d(r, c, "non_infra_targets", k)) if c != "none" else "" for k in ("10", "100", "all")]
            L.append(f"| {r} | `{c}` | " + " | ".join(_pc(x[k]) for k in ("10", "100", "all")) + " | "
                     + " | ".join(ch) + " |")
    tt = s["results"].get("unfiltered_recall_by_target_area") or {}
    if tt:
        L += ["", "## Where the unfiltered retriever ranks premises from other areas", "",
              "Recall of single cited premises (not averaged per step) by the unfiltered retriever, for premises "
              "inside the step's area and outside it. Outside-area premises that the whitelist does not cover are "
              "the ones a filter with a whitelist still removes.", "",
              "| retriever | premises | n | recall@10 | recall@100 |", "|---|---|---|---|---|"]
        for r in RETRIEVERS:
            for g in ("inside_area", "outside_area", "outside_area_infra", "outside_area_not_infra"):
                x = tt[r][g]
                L.append(f"| {r} | {g.replace('_', ' ')} | {x['n']:,} | {_pc(x['10'])} | {_pc(x['100'])} |")
    L += ["", "## Judged step area against the file-area baseline", "",
          "Paired difference in recall (percentage points), step-area filter minus file-area filter.", "",
          "| retriever | comparison | steps | recall@10 | recall@100 | recall@all |", "|---|---|---|---|---|---|"]
    for r in RETRIEVERS:
        for cmp_ in ("area_minus_file", "area_wl_minus_file_wl"):
            for st in ("all", "switch", "stay"):
                cells = " | ".join(_pp(d(r, cmp_, st, k)) for k in ("10", "100", "all"))
                L.append(f"| {r} | `{cmp_}` | {st} | {cells} |")
    w = s["results"]["whitelist_share_of_loss_removed"]
    L += ["", "## How much of the hard-filter loss the whitelist removes", "",
          "Share of the recall lost by a hard filter (against no filter) that adding the whitelist wins back.", "",
          "| retriever | filter | recall@10 | recall@100 | recall@all |", "|---|---|---|---|---|"]
    for r in RETRIEVERS:
        for h in ("area", "stmt", "file", "content"):
            L.append(f"| {r} | `{h}` | " + " | ".join(_pc(w.get(f"{r}:{h}:{k}")) for k in ("10", "100", "all")) + " |")
    L += ["", "## Sensitivity: steps whose every cited name is in the corpus", "",
          "| retriever | condition | recall@10 | recall@100 | recall@all |", "|---|---|---|---|---|"]
    for r in RETRIEVERS:
        for c in CONDITIONS:
            x = rec[r][c]["all_cited_found"]
            L.append(f"| {r} | `{c}` | " + " | ".join(_pc(x[k]) for k in ("10", "100", "all")) + " |")
    L += ["", f"## Tuning fold (fold {TUNE_FOLD}, recall@10)", "",
          f"Popularity weight gamma = {tuned['gamma']}. Boost size beta against recall@10 on the tuning fold "
          "(BM25 + popularity):", "",
          "| beta | `boost_area` all | `boost_area` switch | `boost_next3` all | `boost_next3` switch |",
          "|---|---|---|---|---|"]
    tun = pd.DataFrame(s["tuning"])
    tp = tun[tun["retriever"] == "bm25_pop"]
    for b in BETAS:
        ra = tp[(tp["condition"] == "boost_area") & (tp["beta"] == b)]
        rn = tp[(tp["condition"] == "boost_next3") & (tp["beta"] == b)]
        if len(ra) and len(rn):
            L.append(f"| {b} | {100 * ra['recall10_all'].iloc[0]:.1f}% | {100 * ra['recall10_switch'].iloc[0]:.1f}% | "
                     f"{100 * rn['recall10_all'].iloc[0]:.1f}% | {100 * rn['recall10_switch'].iloc[0]:.1f}% |")
    L += ["", f"The tuning fold has {int(tp['steps'].iloc[0]):,} steps; its switch-step numbers rest on a few "
          "hundred steps, so the switch-tuned betas are noisy. Whole grid: `tuning.csv`.", "",
          "## What was not run, and caveats", "",
          "* **ReProver** (the LeanDojo dense retriever, `kaiyuy/leandojo-lean4-retriever-byt5-small`) was not "
          "run: this environment's network proxy refuses connections to Hugging Face and to Zenodo, so neither "
          "the model weights nor the LeanDojo Benchmark 4 `corpus.jsonl` could be downloaded. BM25 is the "
          "standard sparse baseline in the LeanDojo paper; the popularity prior is a cheap stand-in for what a "
          "trained retriever learns about frequently used lemmas. A dense retriever ranks better, which moves "
          "the filtered conditions toward their recall@all ceilings; recall@all does not depend on the retriever.",
          "* The corpus holds only theorems with tactic proofs, a fraction of LeanDojo's full premise corpus (which "
          "also has definitions, instances and term-proved lemmas), so absolute recall is higher than it would be "
          "with the full corpus; this inflates every condition alike, and the ceilings (recall@all) do not depend "
          "on the corpus size.",
          "* Candidates are not restricted to premises accessible at the step (defined earlier in imported "
          "files), because the tables carry no positions; the same holds for every condition.",
          "* Targets come from the tactic text, which misses lemmas used inside `simp` sets and automation; "
          "those tend to be infrastructure, so the whitelist's role is probably understated.",
          "* The `area` filter and the `boost_area` bonus use the judges' consensus area of the step, which a "
          "prover would not have; `pred3_wl` shows what a goal-text model gives instead.",
          "* Areas of premises come from their Mathlib folder, a judgement-call map; a step's area comes from "
          "the judges. The two disagree on about 30% of steps even when a step's premises agree with each other.",
          "", "## Command", "",
          "From the repository root, with the LeanDojo tables in `data/leandojo/`, the judge sample in "
          "`data/pilot3/` and the premise labels of `markov-lean premise-labels`:", "", "```",
          "PYTHONPATH=src python -m markov_lean.retrieval_check \\",
          "    --premise results/premise-switches/all_proofs/labels.parquet \\",
          "    --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \\",
          "    --corpus data/leandojo/leandojo_train.parquet data/leandojo/leandojo_val.parquet "
          "data/leandojo/leandojo_test.parquet \\",
          "    --out results/robustness/retrieval_check --cache /tmp/work/retrieval_cache", "```", "",
          "Runtime: about 15 minutes on two CPU cores from scratch, about 6 once the inputs and the goal-text "
          "area models are cached in `--cache`. Tests: `PYTHONPATH=src python -m pytest -q "
          "tests/test_retrieval_check.py`.", ""]
    return "\n".join(L)


def removal_section(s: dict) -> list[str]:
    """REPORT.md lines: the targets each filter removes from the pool, and how the area notions relate."""
    rm = s["results"].get("removed") or {}
    if not rm:
        return []
    acc = s["area_model_accuracy"]
    L = ["## What each filter removes from the candidate pool", "",
         "A filter removes a target premise (a cited lemma the corpus holds) when it takes it out of the candidate "
         "pool entirely, so that no retriever using the filter can rank it; this does not depend on the retriever. "
         "Counts are over target premises of the evaluation folds; shares are removed targets over all targets "
         "(95% intervals over proofs). The last columns give the share of steps that lose at least one target. "
         "Soft bonuses reorder the pool and remove nothing.", "",
         "Four notions of area enter the filters and are kept apart here: (1) the area of the current goal, the "
         "judges' consensus label of the step; (2) the area of the theorem statement, the judges' consensus "
         "whole-proof label (the judge prompt asks for the area of the theorem's statement); (3) the area of the "
         "folder a lemma is filed in (`configs/premise_msc.yaml`); (4) the area of a lemma's own content, the top "
         "area the goal-text model (trained on judged step goals of the other folds) gives the lemma's statement. "
         "The `file` filters use a fifth anchor, the folder area of the theorem's own file.", "",
         "| condition | step area | premise area | targets removed (all) | share removed: all | stay | switch | "
         "steps losing one: stay | switch |",
         "|---|---|---|---|---|---|---|---|---|"]
    for c in CONDITIONS[1:]:
        x = rm[c]
        a, b = FILTER_NOTIONS[c]
        L.append(f"| `{c}` | {a} | {b} | {x['all']['removed']:,} of {x['all']['targets']:,} | "
                 f"{_pc(x['all']['share'])} | {_pc(x['stay']['share'])} | {_pc(x['switch']['share'])} | "
                 f"{_pc(x['stay']['steps_losing_one'])} | {_pc(x['switch']['steps_losing_one'])} |")
    x = rm["area"]
    ev = s["eval"]
    L += ["", f"Missing anchors: {ev.get('steps_without_statement_area') or 0:,} evaluation steps belong to theorems "
          "whose two judges gave different statement areas; `stmt` and `stmt_wl` leave those steps unfiltered. "
          f"{ev.get('steps_without_file_area') or 0:,} steps have a theorem file whose folder maps to no area; "
          "`file` lets no premise through on them and `file_wl` only the whitelist, as in the earlier version of "
          "this check.", ""]
    L += [f"Stay steps hold {x['stay']['targets']:,} targets ({x['stay']['steps']:,} steps) and switch steps "
          f"{x['switch']['targets']:,} ({x['switch']['steps']:,} steps); steps whose next step has no consensus "
          "area count only in \"all\".", ""]
    ct = s["results"].get("area_notions") or {}
    if ct:
        L += ["How the premise's folder area and content area relate to the current goal's area, over target "
              "premises (share of all targets unless stated):", "",
              "| targets | n | share |", "|---|---|---|"]
        for k, lab in (("folder_inside", "folder area equals the goal's area"),
                       ("content_inside", "content area equals the goal's area"),
                       ("both_inside", "both equal it"), ("folder_only", "folder area only"),
                       ("content_only", "content area only"), ("neither", "neither"),
                       ("content_inside_given_folder_outside", "content area equals it, among targets whose folder "
                        "area does not"),
                       ("content_outside_given_folder_inside", "content area differs, among targets whose folder "
                        "area equals it")):
            L.append(f"| {lab} | {ct[k]['n']:,} | {_pc(ct[k])} |")
        L += ["", f"The content tagger is a goal-text model with top-1 accuracy {100 * acc['cur_top1']:.1f}% on judged "
              f"step goals; on premise statements its top area equals the premise's folder area for "
              f"{100 * acc['premise_content_equals_folder']:.1f}% of premises with a folder area (top 3: "
              f"{100 * acc['premise_folder_in_content_top3']:.1f}%). Part of the gap between notions (3) and (4) "
              "is tagger error, not mathematics.", ""]
    return L


def plain_summary(s: dict) -> str:
    rec, diff = s["results"]["recall"], s["results"]["differences"]
    w = s["results"]["whitelist_share_of_loss_removed"]
    tuned = s["tuned"]

    def d(r, c, st, k):
        return next((x for x in diff if x["retriever"] == r and x["condition"] == c and x["steps"] == st
                     and x["k"] == k), None)

    r = "bm25_pop"
    R = rec[r]
    T = s["results"]["unfiltered_recall_by_target_area"][r]
    p = [f"Numbers are for BM25 + popularity, the stronger of the two retrievers, on {s['eval']['steps']:,} steps "
         f"of {s['eval']['proofs']:,} proofs; the BM25 tables below point the same way.", ""]
    p.append(f"* **A hard area filter loses recall.** Filtering to the step's area lets through "
             f"{_pc(R['area']['all']['all'])} of cited premises (recall@all), so a filtered retriever can never find "
             f"the rest. Recall@10 falls from {_pc(R['none']['all']['10'])} to {_pc(R['area']['all']['10'])} "
             f"({_pp(d(r, 'area', 'all', '10'))} points) and recall@100 from {_pc(R['none']['all']['100'])} to "
             f"{_pc(R['area']['all']['100'])} ({_pp(d(r, 'area', 'all', '100'))} points). The loss in the top 10 "
             "is smaller than the share filtered out because the unfiltered retriever already ranks premises from "
             f"other areas low: it puts {_pc(T['outside_area']['10'])} of them in its top 10, against "
             f"{_pc(T['inside_area']['10'])} of premises from the step's own area.")
    rm = s["results"].get("removed") or {}
    if rm:
        def share(c, st="all"):
            return _pc(rm[c][st]["share"])
        p.append(f"* **What the filters take out of the pool.** Of {rm['area']['all']['targets']:,} cited premises, "
                 f"the filter to the current goal's area removes {rm['area']['all']['removed']:,} "
                 f"({share('area')}): {share('area', 'stay')} at stay steps and {share('area', 'switch')} at switch "
                 f"steps. With the whitelist it removes {share('area_wl')} (stay {share('area_wl', 'stay')}, switch "
                 f"{share('area_wl', 'switch')}). Filtering to the theorem statement's area removes {share('stmt')} "
                 f"({share('stmt_wl')} with the whitelist), to the theorem file's folder area {share('file')}, and to "
                 f"the premises' content area rather than their folder area {share('content')} "
                 f"({share('content_wl')} with the whitelist). Soft bonuses remove none.")
    p.append(f"* **The whitelist removes about half of it.** Always allowing infrastructure premises raises "
             f"recall@all to {_pc(R['area_wl']['all']['all'])}; it wins back {_pc(w.get(r + ':area:100'))} of the "
             f"recall@100 the area filter lost and {_pc(w.get(r + ':area:10'))} of the recall@10. The filtered "
             f"retriever still trails the unfiltered one ({_pp(d(r, 'area_wl', 'all', '10'))} points at 10, "
             f"{_pp(d(r, 'area_wl', 'all', '100'))} at 100). The rest of the loss is ordinary mathematics from "
             f"other areas: of the cited premises outside the whitelist, the step's area holds "
             f"{_pc(R['area']['non_infra_targets']['all'])} (so about 3 in 10 lie elsewhere, in line with the "
             "paper's count without a retriever).")
    p.append(f"* **The file-area baseline is at least as good.** Filtering to the area of the theorem's file lets "
             f"through {_pc(R['file']['all']['all'])} of cited premises (step area minus file area: "
             f"{_pp(d(r, 'area_minus_file', 'all', 'all'))} points) and changes recall@10 by "
             f"{_pp(d(r, 'file', 'all', '10'))} points, against {_pp(d(r, 'area', 'all', '10'))} for "
             f"the judged step area (difference {_pp(d(r, 'area_minus_file', 'all', '10'))}). As a hard filter, "
             "the judges' step area does worse than the file's folder.")
    p.append(f"* **Switch steps.** A hard area filter lets through {_pc(R['area']['switch']['all'])} of the premises "
             f"cited at switch steps against {_pc(R['area']['stay']['all'])} at stay steps. A soft bonus for the "
             f"step's own area (beta = {tuned.get(r + ':boost_area')}) changes recall@10 by "
             f"{_pp(d(r, 'boost_area', 'switch', '10'))} points on switch steps and "
             f"{_pp(d(r, 'boost_area', 'stay', '10'))} on stay steps ({_pp(d(r, 'boost_area', 'all', '10'))} "
             "on all steps): small, and on switch steps only. A bonus for the three predicted next areas "
             f"did not help on the tuning fold (beta = {tuned.get(r + ':boost_next3')}); tuned for switch steps "
             f"(beta = {tuned.get(r + ':boost_next3_sw')}, an upper bound) it changes recall@10 on switch steps by "
             f"{_pp(d(r, 'boost_next3_sw', 'switch', '10'))} points and on stay steps by "
             f"{_pp(d(r, 'boost_next3_sw', 'stay', '10'))}.")
    return "\n".join(p)


def run(premise: str, labels: str, steps: str, corpus_paths: list[str], out: str, cache: str, *,
        n_boot: int = 2000, seed: int = 0, batch: int = 128, command: str = "", say=print) -> dict:
    t0 = time.time()
    cache_p, out_p = Path(cache), Path(out)
    out_p.mkdir(parents=True, exist_ok=True)
    meta = prepare(premise, labels, steps, corpus_paths, cache_p, say=say)
    corpus = pd.read_parquet(cache_p / "corpus.parquet")
    ev = pd.read_parquet(cache_p / "steps.parquet")
    ev["pred_cur"] = [np.asarray(x, int) for x in ev["pred_cur"]]
    ev["pred_next"] = [np.asarray(x, int) for x in ev["pred_next"]]
    tg = pd.read_parquet(cache_p / "targets.parquet")
    prior = popularity_prior(np.load(cache_p / "popularity.npy"))
    say("retrieval-check: BM25 index")
    bm = BM25().fit(corpus["text"].tolist())
    say(f"retrieval-check: {bm.W.shape[0]} terms; tuning")
    best, tdf = tune(bm, ev, tg, corpus, prior, batch, say=say)
    tdf.to_csv(out_p / "tuning.csv", index=False)
    e, R, R_ni, combos, tl = evaluate(bm, ev, tg, corpus, prior, best, batch, say=say)
    res, table, removed_df = summarise(e, R, R_ni, combos, n_boot, seed, tl)
    table.to_csv(out_p / "recall.csv", index=False, float_format="%.5f")
    removed_df.to_csv(out_p / "removed.csv", index=False, float_format="%.5f")
    s = {"inputs": {"premise": premise, "labels": labels, "steps": steps, "corpus": corpus_paths},
         "settings": {"ks": list(KS), "folds": FOLDS, "tune_fold": TUNE_FOLD, "betas": list(BETAS),
                      "gammas": list(GAMMAS), "bm25": {"k1": bm.k1, "b": bm.b}, "n_boot": n_boot, "seed": seed,
                      "resampling_unit": "proof"},
         "coverage": meta["coverage"], "area_model_accuracy": meta["area_model_accuracy"], "tuned": best,
         "eval": {"steps": int(len(e)), "proofs": int(e["proof_id"].nunique()),
                  "switch": int((e["move"] == 2).sum()), "stay": int((e["move"] == 1).sum()),
                  "targets_per_step": float(len(tg[tg["row"].isin(ev.index[ev["fold"] != TUNE_FOLD])]) / len(e))},
         "results": res, "tuning": tdf.to_dict("records"), "command": command,
         "seconds": round(time.time() - t0, 1)}
    s["eval"]["non_infra_steps"] = int(np.isfinite(R_ni[:, 0]).sum())
    s["eval"]["steps_without_statement_area"] = int((e["proof_area"] < 0).sum()) if "proof_area" in e else None
    s["eval"]["steps_without_file_area"] = int((e["file_area"] < 0).sum())
    (out_p / "summary.json").write_text(json.dumps(s, indent=1, default=float))
    (out_p / "REPORT.md").write_text(render(s).replace("SUMMARY_PLACEHOLDER", plain_summary(s)))
    say(f"retrieval-check: wrote {out_p} ({time.time() - t0:.0f}s)")
    return s


# ----------------------------------------------------------------------------- reframe extension
#
# A second run of the same evaluation (``--reframe``), written to its own folder, that adds a dense retriever
# (latent semantic analysis), its fusion with BM25, a hard filter with fallback, a cross-area bonus and
# randomised area labels, with recall@10/50/100 and the mean reciprocal rank.  The conditions and retrievers of
# the run above are untouched: their code paths, tuning and outputs are the same.

REFRAME_RETRIEVERS = ("bm25", "bm25_pop", "lsa", "bm25_lsa_rrf")
REFRAME_CONDITIONS = ("none", "area", "area_wl", "area_fill", "area_wl_fill", "boost_area", "boost_area_sw",
                      "boost_next3", "boost_cross", "area_rand_proof", "area_rand_global", "boost_rand_proof",
                      "boost_rand_global")
RANDOM_CONDITIONS = ("area_rand_proof", "area_rand_global", "boost_rand_proof", "boost_rand_global")
# bonuses whose size is the tuned boost_area beta, so that only which premises get the bonus changes
MIRROR_BETA = ("boost_cross", "boost_rand_proof", "boost_rand_global")
REFRAME_BOOSTS = ("boost_area", "boost_next3", "boost_cross")
SWEEP_BETAS = (0.05, 0.1, 0.2, 0.3, 0.5, 1.0)
SWEEP_CONDITIONS = ("boost_area", "boost_cross", "boost_rand_proof", "boost_rand_global")
SWEEP_RETRIEVER = "bm25_pop"
LSA_DIMS = 256
RRF_K = 60
N_DRAWS = 4
REFRAME_NOTES = {
    "none": "no filter",
    "area": "hard filter: premise area equals the step's consensus area",
    "area_wl": "hard filter to the step's area, infrastructure whitelist always allowed",
    "area_fill": "rerank with fallback: premises of the step's area first, in the retriever's order, then every "
                 "other premise in the retriever's order, so no premise is unreachable",
    "area_wl_fill": "as area_fill, with the whitelist counted as inside the area",
    "boost_area": "no filter; bonus beta for premises in the step's consensus area",
    "boost_area_sw": "as boost_area, beta tuned for switch steps (an upper bound: a prover does not know which "
                     "steps switch)",
    "boost_next3": "no filter; bonus for premises in the 3 areas predicted for the next step",
    "boost_cross": "no filter; bonus (the boost_area beta) for premises filed in another area than the step's, "
                   "whitelist excluded",
    "area_rand_proof": "hard filter to a random area drawn from the consensus areas of the step's own proof",
    "area_rand_global": "hard filter to a random area drawn from the consensus areas of all judged steps",
    "boost_rand_proof": "bonus (the boost_area beta) for a random area drawn from the step's own proof",
    "boost_rand_global": "bonus (the boost_area beta) for a random area drawn from all judged steps",
}
RETRIEVER_NAMES = {"bm25": "BM25", "bm25_pop": "BM25 + popularity", "lsa": "LSA (TF-IDF + SVD)",
                   "bm25_lsa_rrf": "BM25 + LSA fused (RRF)"}


class LSA:
    """Latent semantic analysis: TF-IDF over the BM25 terms, truncated SVD, cosine similarity.

    A linear projection of word counts, not a neural embedder.
    """

    def __init__(self, dims: int = LSA_DIMS, seed: int = 0, min_df: int = 2):
        self.dims, self.seed, self.min_df = dims, seed, min_df

    def fit(self, docs: list[str]) -> "LSA":
        from sklearn.decomposition import TruncatedSVD
        from sklearn.feature_extraction.text import TfidfVectorizer

        self.vec = TfidfVectorizer(analyzer=tokenize, min_df=self.min_df, sublinear_tf=True, dtype=np.float32)
        X = self.vec.fit_transform(docs)
        k = max(1, min(self.dims, X.shape[1] - 1, X.shape[0] - 1))
        self.svd = TruncatedSVD(n_components=k, random_state=self.seed)
        self.Z = self._unit(self.svd.fit_transform(X))
        self.explained = float(self.svd.explained_variance_ratio_.sum())
        return self

    @staticmethod
    def _unit(Z: np.ndarray) -> np.ndarray:
        n = np.linalg.norm(Z, axis=1, keepdims=True)
        return (Z / np.where(n > 0, n, 1.0)).astype(np.float32)

    def embed(self, queries: list[str]) -> np.ndarray:
        return self._unit(self.svd.transform(self.vec.transform(queries)))

    def scores(self, queries: list[str]) -> np.ndarray:
        return self.embed(queries) @ self.Z.T


def rrf(*score_mats: np.ndarray, k: int = RRF_K) -> np.ndarray:
    """Reciprocal rank fusion: sum over rankings of 1 / (k + rank), ranks from 1 with ties at their mean rank.

    A candidate excluded (``-inf``) by any input stays excluded.
    """
    from scipy.stats import rankdata

    out = np.zeros(score_mats[0].shape, np.float64)
    bad = np.zeros(score_mats[0].shape, bool)
    for S in score_mats:
        bad |= ~np.isfinite(S)
        out += 1.0 / (k + rankdata(-np.nan_to_num(S, neginf=-np.finfo(np.float32).max), axis=1, method="average"))
    out[bad] = -np.inf
    return out.astype(np.float32)


def fill_scores(b: np.ndarray, first: np.ndarray) -> np.ndarray:
    """Scores that put every ``first`` candidate above every other one, keeping the order within each group."""
    fin = np.isfinite(b)
    hi = np.where(fin, b, -np.inf).max(1)
    lo = np.where(fin, b, np.inf).min(1)
    span = np.where(np.isfinite(hi) & np.isfinite(lo), hi - lo, 0.0) + 1.0
    return (b.astype(np.float64) + span[:, None] * first).astype(np.float64)


def rank_stats(rows: np.ndarray, target: np.ndarray, allowed: np.ndarray | None, ks: Iterable[int]
               ) -> tuple[np.ndarray, np.ndarray]:
    """Expected hits at each k (as :func:`expected_hits`) and the expected reciprocal rank of each target.

    With g allowed candidates above the target and m tied with it, its position is uniform on g+1 .. g+m+1,
    so E[1/position] = (H(g+m+1) - H(g)) / (m+1), H the harmonic numbers.  A disallowed or excluded target
    scores 0.
    """
    from scipy.special import digamma

    ks = np.asarray(list(ks), float)
    J = len(target)
    st = rows[np.arange(J), target]
    gt = rows > st[:, None]
    eq = rows == st[:, None]
    if allowed is not None:
        gt &= allowed
        eq &= allowed
        ok = allowed[np.arange(J), target] & np.isfinite(st)
    else:
        ok = np.isfinite(st)
    g = np.count_nonzero(gt, axis=1).astype(float)
    m = np.maximum(np.count_nonzero(eq, axis=1).astype(float) - 1.0, 0.0)
    p = np.clip((ks[None, :] - g[:, None]) / (m[:, None] + 1.0), 0.0, 1.0) * ok[:, None]
    rr = (digamma(g + m + 2.0) - digamma(g + 1.0)) / (m + 1.0) * ok
    return p, rr


def step_max(values: np.ndarray, step_of_target: np.ndarray, n_steps: int) -> np.ndarray:
    """Largest per-target value of each step (steps x columns; NaN for a step without targets)."""
    values = np.asarray(values, float)
    if values.ndim == 1:
        values = values[:, None]
    out = np.full((n_steps, values.shape[1]), -np.inf)
    np.maximum.at(out, step_of_target, values)
    out[np.isneginf(out)] = np.nan
    return out


class ReframeScorer(Scorer):
    """:class:`Scorer` with the LSA and fused retrievers and the new conditions.

    ``D``: LSA scores of the batch (the theorem itself ``-inf``).  ``ev`` may carry ``rand_proof`` and
    ``rand_global`` (one array of N_DRAWS area indices per step) for the randomised controls.
    """

    def __init__(self, S, ev, corpus, prior, D: np.ndarray | None = None):
        super().__init__(S, ev, corpus, prior)
        self.D = D
        self._F = None
        self.m_cross = (self.doc_area[None, :] >= 0) & ~self.m_area & ~self.infra[None, :]
        self._rand = {}

    def base(self, retriever: str, gamma: float) -> np.ndarray:
        if retriever == "lsa":
            return self.D
        if retriever == "bm25_lsa_rrf":
            if self._F is None:
                self._F = rrf(self.S, self.D)
            return self._F
        return super().base(retriever, gamma)

    def rand_mask(self, kind: str, draw: int) -> np.ndarray:
        key = (kind, draw)
        if key not in self._rand:
            a = np.stack(self.ev[f"rand_{kind}"].to_numpy())[:, draw]
            self._rand[key] = area_mask(self.doc_area, a[:, None])
        return self._rand[key]

    def condition(self, retriever: str, cond: str, gamma: float = 0.0, beta: float = 0.0, draw: int = 0
                  ) -> tuple[np.ndarray, np.ndarray | None]:
        if cond in CONDITIONS and (retriever in RETRIEVERS or not cond.startswith("boost")):
            return super().condition(retriever, cond, gamma, beta)
        b = self.base(retriever, gamma)
        wl = self.infra[None, :]
        if cond == "area_fill":
            return fill_scores(b, self.m_area), None
        if cond == "area_wl_fill":
            return fill_scores(b, self.m_area | wl), None
        if cond in ("area_rand_proof", "area_rand_global"):
            return b, self.rand_mask(cond.split("_")[-1], draw)
        nb = b if retriever == "bm25_pop" else row_normalise(b)
        if cond.removesuffix("_sw") == "boost_area":
            return nb + beta * self.m_area, None
        if cond.removesuffix("_sw") == "boost_next3":
            return nb + beta * self.m_next3, None
        if cond == "boost_cross":
            return nb + beta * self.m_cross, None
        if cond in ("boost_rand_proof", "boost_rand_global"):
            return nb + beta * self.rand_mask(cond.split("_")[-1], draw), None
        raise ValueError(cond)


def proof_areas(labels_path, steps_path) -> pd.DataFrame:
    """Consensus area of every judged step (``proof_id, step, goal, move``), from the judge labels."""
    from .bridge_lemmas import _code, judge_tables
    from .bridges import read_table

    goal, _, _ = judge_tables(read_table(labels_path))
    st = read_table(steps_path)[KEY].assign(proof_id=lambda d: d["proof_id"].astype(str))
    st = st.drop_duplicates().sort_values(KEY, kind="stable").merge(goal[KEY + ["goal"]], on=KEY, how="left")
    st["goal"] = [_code(c) for c in st["goal"]]
    nxt = st[KEY + ["goal"]].assign(step=st["step"] - 1).rename(columns={"goal": "goal_next"})
    st = st.merge(nxt, on=KEY, how="left")
    st["goal_next"] = st["goal_next"].fillna(-1).astype("int64")
    st["move"] = np.where((st["goal"] >= 0) & (st["goal_next"] >= 0), np.where(st["goal"] == st["goal_next"], 1, 2), 0)
    return st


def random_areas(ev: pd.DataFrame, judged: pd.DataFrame, draws: int = N_DRAWS, seed: int = 0
                 ) -> tuple[np.ndarray, np.ndarray]:
    """Random areas per evaluation step: from the consensus areas of the step's own proof, and from all of them.

    Each draw takes an area with the probability it has among the judged steps (of the proof, or overall),
    so the random label has the same distribution as the real one, without its link to the step.
    """
    rng = np.random.default_rng(seed)
    lab = judged[judged["goal"] >= 0]
    pool = lab["goal"].to_numpy()
    by_proof = {p: g.to_numpy() for p, g in lab.groupby("proof_id")["goal"]}
    own = ev["goal"].to_numpy()
    rp = np.empty((len(ev), draws), np.int64)
    for i, (p, g0) in enumerate(zip(ev["proof_id"], own)):
        areas = by_proof.get(p)
        rp[i] = rng.choice(areas if areas is not None and len(areas) else np.array([g0]), size=draws)
    rg = rng.choice(pool, size=(len(ev), draws))
    return rp, rg


def _subframe(ev: pd.DataFrame, tg: pd.DataFrame, keep) -> tuple[pd.DataFrame, pd.DataFrame]:
    e = ev.loc[keep].reset_index(drop=True)
    remap = pd.Series(np.arange(len(keep)), index=keep)
    t = tg[tg["row"].isin(keep)].assign(row=lambda d: remap[d["row"]].to_numpy()).reset_index(drop=True)
    return e, t


_CTX: dict = {}


def _batch_job(lohi: tuple[int, int]) -> tuple[np.ndarray, Any]:
    """One batch of the reframe run: scores, a ReframeScorer, and ``_CTX['fn']`` applied to it."""
    lo, hi = lohi
    c = _CTX
    e, row = c["e"], c["row"]
    m = (row >= lo) & (row < hi)
    tix = np.flatnonzero(m)
    S = score_batch(c["bm"], e, lo, hi)
    D = c["lsa"].scores(e["text"].iloc[lo:hi].tolist())
    D[~np.isfinite(S)] = -np.inf  # the theorem itself
    sc = ReframeScorer(S, e.iloc[lo:hi], c["corpus"], c["prior"], D)
    return tix, c["fn"](sc, row[m] - lo, c["doc"][m])


def map_batches(fn, bm: BM25, lsa: LSA, e: pd.DataFrame, t: pd.DataFrame, corpus: pd.DataFrame,
                prior: np.ndarray, batch: int, workers: int = 1):
    """Yield (target index, ``fn(scorer, rows, docs)``) per batch of steps, in worker processes when workers > 1."""
    _CTX.clear()
    _CTX.update(fn=fn, bm=bm, lsa=lsa, e=e, row=t["row"].to_numpy(), doc=t["doc"].to_numpy(), corpus=corpus,
                prior=prior)
    jobs = [(lo, min(lo + batch, len(e))) for lo in range(0, len(e), batch)]
    try:
        if workers <= 1:
            yield from map(_batch_job, jobs)
        else:
            import multiprocessing

            with multiprocessing.get_context("fork").Pool(workers) as pool:
                yield from pool.imap(_batch_job, jobs)
    finally:
        _CTX.clear()


def tune_reframe(bm: BM25, lsa: LSA, ev: pd.DataFrame, tg: pd.DataFrame, corpus: pd.DataFrame,
                 prior: np.ndarray, gamma: float, batch: int, workers: int = 1, say=print) -> tuple[dict, pd.DataFrame]:
    """Betas of the bonuses for every retriever on the tuning fold (gamma fixed), objective mean recall@10.

    ``boost_area`` takes the best positive beta, so that its bonus is always on and the controls that reuse
    its size (``MIRROR_BETA``) have one; the other bonuses may take 0, as in the earlier check.
    """
    e, t = _subframe(ev, tg, ev.index[ev["fold"] == TUNE_FOLD])
    grid = [(r, c, gamma, b) for r in REFRAME_RETRIEVERS for c in REFRAME_BOOSTS for b in BETAS]

    def fn(sc, rows, docs):
        return np.stack([_hits(sc, rows, docs, r, c, g, b, (10,))[:, 0] for r, c, g, b in grid], 1)

    hit = np.zeros((len(t), len(grid)))
    for tix, h in map_batches(fn, bm, lsa, e, t, corpus, prior, batch, workers):
        hit[tix] = h
    tdf = pd.DataFrame(_tuning_rows(e, step_recall(hit, t["row"].to_numpy(), len(e)), grid))
    tdf.loc[tdf["retriever"] != "bm25_pop", "gamma"] = np.nan
    best = {"gamma": gamma}
    for r in REFRAME_RETRIEVERS:
        for c in REFRAME_BOOSTS:
            d = tdf[(tdf["retriever"] == r) & (tdf["condition"] == c)]
            best[f"{r}:{c}_sw"] = float(d.loc[d["recall10_switch"].idxmax(), "beta"])
            if c == "boost_area":
                d = d[d["beta"] > 0]
            best[f"{r}:{c}"] = float(d.loc[d["recall10_all"].idxmax(), "beta"])
        best[f"{r}:boost_cross_tuned"] = best.pop(f"{r}:boost_cross")
        best.pop(f"{r}:boost_cross_sw")
        best.pop(f"{r}:boost_next3_sw")
        for c in MIRROR_BETA:
            best[f"{r}:{c}"] = best[f"{r}:boost_area"]
    say(f"retrieval-reframe: tuned {best}")
    return best, tdf


def evaluate_reframe(bm: BM25, lsa: LSA, ev: pd.DataFrame, tg: pd.DataFrame, corpus: pd.DataFrame,
                     prior: np.ndarray, best: dict, batch: int, draws: int = N_DRAWS, workers: int = 1,
                     say=print) -> dict:
    """Per-target hits at KS and 'all' and reciprocal ranks for every retriever and condition (evaluation
    folds), with the random conditions averaged over their draws; plus a beta sweep of the bonuses."""
    e, t = _subframe(ev, tg, ev.index[ev["fold"] != TUNE_FOLD])
    combos = [(r, c) for r in REFRAME_RETRIEVERS for c in REFRAME_CONDITIONS]
    sweep = [(c, b) for c in SWEEP_CONDITIONS for b in SWEEP_BETAS]
    nk = len(KS) + 1
    ks_all = list(KS) + [len(corpus)]

    def fn(sc, rows, docs):
        H = np.zeros((len(rows), len(combos), nk), np.float32)
        RR = np.zeros((len(rows), len(combos)), np.float32)
        HS = np.zeros((len(rows), len(sweep)), np.float32)
        for ci, (r, c) in enumerate(combos):
            nd = draws if c in RANDOM_CONDITIONS else 1
            beta = best.get(f"{r}:{c}", 0.0)
            for d in range(nd):
                scores, allowed = sc.condition(r, c, best["gamma"], beta, draw=d)
                p, rr = rank_stats(scores[rows], docs, None if allowed is None else allowed[rows], ks_all)
                H[:, ci] += p / nd
                RR[:, ci] += rr / nd
        for si, (c, b) in enumerate(sweep):
            nd = draws if c in RANDOM_CONDITIONS else 1
            for d in range(nd):
                scores, _ = sc.condition(SWEEP_RETRIEVER, c, best["gamma"], b, draw=d)
                HS[:, si] += expected_hits(scores[rows], docs, None, (10,))[:, 0] / nd
        return H, RR, HS

    H = np.zeros((len(t), len(combos), nk), np.float32)
    RR = np.zeros((len(t), len(combos)), np.float32)
    HS = np.zeros((len(t), len(sweep)), np.float32)
    t0 = time.time()
    for bi, (tix, (h, rr, hs)) in enumerate(map_batches(fn, bm, lsa, e, t, corpus, prior, batch, workers)):
        H[tix], RR[tix], HS[tix] = h, rr, hs
        if bi % 10 == 0:
            say(f"retrieval-reframe: evaluated {bi + 1} of {-(-len(e) // batch)} batches ({time.time() - t0:.0f}s)")
    row = t["row"].to_numpy()
    R = step_recall(H.reshape(len(t), -1), row, len(e)).reshape(len(e), len(combos), nk)
    MRR = step_max(RR, row, len(e))
    RS = step_recall(HS, row, len(e))
    return {"e": e, "t": t, "combos": combos, "R": R, "MRR": MRR, "sweep": sweep, "RS": RS}


REFRAME_SUBSETS = ("all", "stay", "switch", "proof_transition", "proof_no_transition")
REFRAME_METRICS = ("1", "10", "50", "100", "all", "mrr")
# paired comparisons beyond "minus none": (condition, against)
REFRAME_PAIRS = (("boost_area", "boost_rand_proof"), ("boost_area", "boost_rand_global"),
                 ("area", "area_rand_proof"), ("area", "area_rand_global"), ("boost_area", "boost_cross"),
                 ("area_fill", "area"), ("area_wl_fill", "area_wl"))


def _est(x: dict) -> dict:
    return {k: x[k] for k in ("est", "lo", "hi")}


def summarise_reframe(ev_out: dict, judged: pd.DataFrame, n_boot: int, seed: int) -> tuple[dict, pd.DataFrame]:
    from .bridge_lemmas import Boot, interval

    e, R, MRR, combos = ev_out["e"], ev_out["R"], ev_out["MRR"], ev_out["combos"]
    proofs = {p: i for i, p in enumerate(dict.fromkeys(e["proof_id"]))}
    pidx = e["proof_id"].map(proofs).to_numpy()
    boot = Boot(len(proofs), n_boot, seed)
    trans = judged.groupby("proof_id")["move"].apply(lambda m: bool((m == 2).any()))
    has_t = e["proof_id"].map(trans).fillna(False).to_numpy(bool)
    subsets = {"all": np.ones(len(e), bool), "stay": (e["move"] == 1).to_numpy(), "switch": (e["move"] == 2).to_numpy(),
               "proof_transition": has_t, "proof_no_transition": ~has_t}

    def col(ci: int, metric: str) -> np.ndarray:
        return MRR[:, ci] if metric == "mrr" else R[:, ci, REFRAME_METRICS.index(metric)]

    rows, levels, diffs = [], {}, {}

    def add(r, c, comparison, s, metric, x, m):
        rows.append(dict(retriever=r, condition=c, comparison=comparison, steps=s, n_steps=int(m.sum()),
                         n_proofs=int(len(np.unique(pidx[m]))), metric=metric, est=x["est"], lo=x["lo"], hi=x["hi"]))

    boots = {}
    for ci, (r, c) in enumerate(combos):
        base = combos.index((r, "none"))
        for s, m in subsets.items():
            for metric in REFRAME_METRICS:
                x = boot.ratio(pidx[m], col(ci, metric)[m])
                levels.setdefault(r, {}).setdefault(c, {}).setdefault(s, {})[metric] = _est(x)
                add(r, c, "level", s, metric, x, m)
                if c == "none":
                    continue
                y = boot.ratio(pidx[m], col(ci, metric)[m] - col(base, metric)[m])
                boots[(r, c, s, metric)] = y
                diffs.setdefault(r, {}).setdefault(c, {}).setdefault(s, {})[metric] = _est(y)
                add(r, c, "minus_none", s, metric, y, m)
    # does the change against no filter differ between subsets?
    contrasts = {}
    for r, c in combos:
        if c == "none":
            continue
        for name, a, b in (("switch_minus_stay", "switch", "stay"),
                           ("transition_minus_no_transition", "proof_transition", "proof_no_transition")):
            for metric in ("10", "mrr"):
                ya, yb = boots[(r, c, a, metric)], boots[(r, c, b, metric)]
                iv = interval(ya["est"] - yb["est"], ya["_boot"] - yb["_boot"])
                contrasts.setdefault(r, {}).setdefault(c, {}).setdefault(name, {})[metric] = iv
                rows.append(dict(retriever=r, condition=c, comparison=f"minus_none:{name}", steps=name,
                                 n_steps=int((subsets[a] | subsets[b]).sum()), n_proofs=None, metric=metric,
                                 est=iv["est"], lo=iv["lo"], hi=iv["hi"]))
    pairs = {}
    for r in REFRAME_RETRIEVERS:
        for c, against in REFRAME_PAIRS:
            ci, cj = combos.index((r, c)), combos.index((r, against))
            for s, m in subsets.items():
                for metric in REFRAME_METRICS:
                    y = boot.ratio(pidx[m], col(ci, metric)[m] - col(cj, metric)[m])
                    pairs.setdefault(r, {}).setdefault(f"{c}_minus_{against}", {}).setdefault(s, {})[metric] = _est(y)
                    add(r, c, f"minus_{against}", s, metric, y, m)
    # beta sweep: change in recall@10 against no filter, on all, stay and switch steps
    sweep = []
    base = combos.index((SWEEP_RETRIEVER, "none"))
    for si, (c, b) in enumerate(ev_out["sweep"]):
        for s in ("all", "stay", "switch"):
            m = subsets[s]
            y = boot.ratio(pidx[m], ev_out["RS"][m, si] - R[m, base, REFRAME_METRICS.index("10")])
            sweep.append(dict(retriever=SWEEP_RETRIEVER, condition=c, beta=b, steps=s, **_est(y)))
    counts = {s: {"steps": int(m.sum()), "proofs": int(len(np.unique(pidx[m])))} for s, m in subsets.items()}
    return ({"levels": levels, "minus_none": diffs, "contrasts": contrasts, "pairs": pairs, "sweep": sweep,
             "subsets": counts}, pd.DataFrame(rows))


def reframe_figure(s: dict, stem: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    from . import style

    lv, mn, sw = s["results"]["levels"], s["results"]["minus_none"], s["results"]["sweep"]
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.7), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.15, 1.2, 1.0]})
        # A: recall@10 of each retriever under four conditions
        ax = axes[0]
        conds = [("none", "no filter", style.ROLE["baseline"]), ("area", "hard filter", style.ROLE["result"]),
                 ("area_fill", "filter + fallback", style.ROLE["secondary"]),
                 ("boost_area", "area bonus", style.ROLE["control"])]
        xs = np.arange(len(REFRAME_RETRIEVERS))
        for j, (c, lab, (col, mk)) in enumerate(conds):
            off = (j - 1.5) * 0.17
            v = [lv[r][c]["all"]["10"] for r in REFRAME_RETRIEVERS]
            est = np.array([x["est"] for x in v]) * 100
            err = np.array([[x["est"] - x["lo"], x["hi"] - x["est"]] for x in v]).T * 100
            ax.errorbar(xs + off, est, yerr=err, fmt=mk, color=col, ms=4, lw=1, capsize=0, label=lab)
        ax.set_xticks(xs, ["BM25", "BM25\n+pop.", "LSA", "BM25\n+LSA"])
        ax.set_ylabel("Recall@10 (%)")
        ax.legend(frameon=False, loc="lower left", fontsize=7, handletextpad=0.2, borderaxespad=0.1)
        lo_y = min(lv[r][c]["all"]["10"]["lo"] for r in REFRAME_RETRIEVERS for c, *_ in conds) * 100
        ax.set_ylim(max(0, lo_y - 9), None)
        # B: real area against random areas of the same distribution (BM25 + popularity), stay and switch
        ax = axes[1]
        r = SWEEP_RETRIEVER
        items = [("boost_area", "bonus: step's area"), ("boost_rand_proof", "bonus: random (proof)"),
                 ("boost_rand_global", "bonus: random (all)"), ("boost_cross", "bonus: other areas"),
                 ("area_fill", "filter + fallback"), ("area", "filter: step's area"),
                 ("area_rand_proof", "filter: random (proof)"), ("area_rand_global", "filter: random (all)")]
        ys = np.arange(len(items))[::-1]
        for (sub, lab, (col, mk), dy) in (("stay", "stay steps", style.ROLE["baseline"], 0.15),
                                          ("switch", "switch steps", style.ROLE["result"], -0.15)):
            v = [mn[r][c][sub]["10"] for c, _ in items]
            est = np.array([x["est"] for x in v]) * 100
            err = np.array([[x["est"] - x["lo"], x["hi"] - x["est"]] for x in v]).T * 100
            ax.errorbar(est, ys + dy, xerr=err, fmt=mk, color=col, ms=4, lw=1, capsize=0, label=lab)
        ax.axvline(0, **style.REFERENCE_LINE)
        ax.set_yticks(ys, [lab for _, lab in items], fontsize=7)
        ax.set_xlabel("Change in recall@10 (points)")
        ax.legend(frameon=False, loc="upper left", fontsize=7, handletextpad=0.2, borderaxespad=0.1)
        # C: beta sweep, all steps
        ax = axes[2]
        lines = [("boost_area", "step's area", style.ROLE["result"], "-"),
                 ("boost_cross", "other areas", style.ROLE["baseline"], "--"),
                 ("boost_rand_proof", "random (proof)", style.ROLE["control"], ":"),
                 ("boost_rand_global", "random (all)", style.ROLE["context"], "-.")]
        for c, lab, (col, mk), ls in lines:
            pts = sorted((x for x in sw if x["condition"] == c and x["steps"] == "all"), key=lambda x: x["beta"])
            b = np.array([x["beta"] for x in pts])
            est = np.array([x["est"] for x in pts]) * 100
            ax.fill_between(b, [x["lo"] * 100 for x in pts], [x["hi"] * 100 for x in pts], color=col, alpha=0.15, lw=0)
            ax.plot(b, est, marker=mk, ms=3.5, color=col, ls=ls, label=lab)
        ax.axhline(0, **style.REFERENCE_LINE)
        ax.set_xscale("log")
        ticks = [b for b in SWEEP_BETAS if b != 0.3]
        ax.set_xticks(ticks, [f"{b:g}" for b in ticks])
        ax.minorticks_off()
        ax.set_xlabel("Bonus size beta")
        ax.set_ylabel("Change in recall@10 (points)")
        ax.legend(frameon=False, loc="lower left", fontsize=7, handletextpad=0.3, borderaxespad=0.1)
        style.panel_labels(axes, xs=[-0.2, -0.75, -0.25])
    style.save(fig, stem)
    plt.close(fig)


def _load_cached(cache_p: Path) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, np.ndarray]:
    corpus = pd.read_parquet(cache_p / "corpus.parquet")
    ev = pd.read_parquet(cache_p / "steps.parquet")
    ev["pred_cur"] = [np.asarray(x, int) for x in ev["pred_cur"]]
    ev["pred_next"] = [np.asarray(x, int) for x in ev["pred_next"]]
    tg = pd.read_parquet(cache_p / "targets.parquet")
    prior = popularity_prior(np.load(cache_p / "popularity.npy"))
    return corpus, ev, tg, prior


def run_reframe(premise: str, labels: str, steps: str, corpus_paths: list[str], out: str, cache: str, *,
                n_boot: int = 2000, seed: int = 0, batch: int = 128, draws: int = N_DRAWS, workers: int = 1,
                command: str = "", say=print) -> dict:
    """The reframe run: four retrievers, the conditions of REFRAME_CONDITIONS, recall@k and MRR, two splits."""
    t0 = time.time()
    cache_p, out_p = Path(cache), Path(out)
    out_p.mkdir(parents=True, exist_ok=True)
    meta = prepare(premise, labels, steps, corpus_paths, cache_p, say=say)
    corpus, ev, tg, prior = _load_cached(cache_p)
    say("retrieval-reframe: BM25 and LSA indexes")
    bm = BM25().fit(corpus["text"].tolist())
    lsa = LSA().fit(corpus["text"].tolist())
    say(f"retrieval-reframe: LSA {lsa.Z.shape[1]} dims, {len(lsa.vec.vocabulary_)} terms, "
        f"{100 * lsa.explained:.1f}% of TF-IDF variance")
    judged = proof_areas(labels, steps)
    rp, rg = random_areas(ev, judged, draws, seed)
    ev["rand_proof"], ev["rand_global"] = list(rp), list(rg)
    gamma, gtab = tune_gamma(bm, ev, tg, corpus, prior, batch)
    best, tdf = tune_reframe(bm, lsa, ev, tg, corpus, prior, gamma, batch, workers, say=say)
    tdf = pd.concat([pd.DataFrame(gtab), tdf], ignore_index=True)
    tdf.to_csv(out_p / "tuning.csv", index=False)
    ev_out = evaluate_reframe(bm, lsa, ev, tg, corpus, prior, best, batch, draws, workers, say=say)
    res, table = summarise_reframe(ev_out, judged, n_boot, seed)
    table.to_csv(out_p / "recall.csv", index=False, float_format="%.5f")
    e = ev_out["e"]
    rp_e = np.stack(e["rand_proof"].to_numpy())
    rg_e = np.stack(e["rand_global"].to_numpy())
    jl = judged[judged["goal"] >= 0]
    s = {"inputs": {"premise": premise, "labels": labels, "steps": steps, "corpus": corpus_paths},
         "settings": {"ks": list(KS), "folds": FOLDS, "tune_fold": TUNE_FOLD, "betas": list(BETAS),
                      "gammas": list(GAMMAS), "bm25": {"k1": bm.k1, "b": bm.b},
                      "lsa": {"dims": int(lsa.Z.shape[1]), "terms": int(len(lsa.vec.vocabulary_)),
                              "min_df": lsa.min_df, "explained_variance": lsa.explained, "seed": lsa.seed},
                      "rrf_k": RRF_K, "random_draws": draws, "sweep_betas": list(SWEEP_BETAS),
                      "sweep_retriever": SWEEP_RETRIEVER, "n_boot": n_boot, "seed": seed, "workers": workers,
                      "resampling_unit": "proof", "retrievers": list(REFRAME_RETRIEVERS),
                      "conditions": list(REFRAME_CONDITIONS)},
         "coverage": meta["coverage"], "area_model_accuracy": meta["area_model_accuracy"], "tuned": best,
         "eval": {"steps": int(len(e)), "proofs": int(e["proof_id"].nunique()),
                  "switch": int((e["move"] == 2).sum()), "stay": int((e["move"] == 1).sum()),
                  "targets": int(len(ev_out["t"])),
                  "judged_steps": int(len(jl)), "judged_proofs": int(jl["proof_id"].nunique()),
                  "random_proof_equals_own": float((rp_e == e["goal"].to_numpy()[:, None]).mean()),
                  "random_global_equals_own": float((rg_e == e["goal"].to_numpy()[:, None]).mean())},
         "results": res, "command": command, "seconds": None}
    s["seconds"] = round(time.time() - t0, 1)
    (out_p / "summary.json").write_text(json.dumps(s, indent=1, default=float))
    reframe_figure(s, out_p / "retrieval_reframe")
    (out_p / "REPORT.md").write_text(render_reframe(s))
    say(f"retrieval-reframe: wrote {out_p} ({time.time() - t0:.0f}s)")
    return s


def _mrr(x: dict | None, signed: bool = False) -> str:
    if not x or not np.isfinite(x.get("est", np.nan)):
        return "n/a"
    f = "+.3f" if signed else ".3f"
    return f"{x['est']:{f}} [{x['lo']:{f}}, {x['hi']:{f}}]"


def _cell(x: dict | None, metric: str, signed: bool = False) -> str:
    if metric == "mrr":
        return _mrr(x, signed)
    return _pp(x) if signed else _pc(x)


SUBSET_NAMES = {"all": "all steps", "stay": "stay steps", "switch": "switch steps",
                "proof_transition": "proofs with a transition", "proof_no_transition": "proofs without one"}


def reframe_summary(s: dict) -> list[str]:
    """The plain-language bullets, written from the numbers."""
    lv, mn, pr = s["results"]["levels"], s["results"]["minus_none"], s["results"]["pairs"]
    ct, tuned = s["results"]["contrasts"], s["tuned"]
    R = SWEEP_RETRIEVER
    p = []
    best_r = max(REFRAME_RETRIEVERS, key=lambda r: lv[r]["none"]["all"]["10"]["est"])
    p.append("* **Retrievers without area information.** Recall@10 with no filter: " + "; ".join(
        f"{RETRIEVER_NAMES[r]} {_pc(lv[r]['none']['all']['10'])} (MRR {_mrr(lv[r]['none']['all']['mrr'])})"
        for r in REFRAME_RETRIEVERS) + f". The strongest at 10 is {RETRIEVER_NAMES[best_r]}. LSA is a linear "
        "projection of word counts, not a neural embedder, so it is a weak stand-in for a learned dense retriever.")
    p.append("* **A hard area filter costs recall with every retriever.** Change in recall@10 against no filter: " +
             "; ".join(f"{RETRIEVER_NAMES[r]} {_pp(mn[r]['area']['all']['10'])} points" for r in REFRAME_RETRIEVERS)
             + "; in MRR: " + "; ".join(f"{RETRIEVER_NAMES[r]} {_mrr(mn[r]['area']['all']['mrr'], True)}"
                                          for r in REFRAME_RETRIEVERS) + ".")
    p.append(f"* **Filtering with a fallback.** Putting the step's area first and filling the remaining slots from "
             f"the unfiltered ranking ({RETRIEVER_NAMES[R]}) changes recall@10 by "
             f"{_pp(mn[R]['area_fill']['all']['10'])} points and recall@100 by "
             f"{_pp(mn[R]['area_fill']['all']['100'])} against no filter, and recall@100 by "
             f"{_pp(pr[R]['area_fill_minus_area']['all']['100'])} against the plain hard filter. The fallback "
             "makes every premise reachable again but keeps the reordering that pushes other areas down (the "
             "bonus of `boost_area` at its largest size). It only differs from the hard filter where the step's "
             "area holds fewer premises than k; with the whitelist counted as inside the area (`area_wl_fill`) "
             "that never happens within the top 100, so it equals `area_wl` there "
             f"({_pp(pr[R]['area_wl_fill_minus_area_wl']['all']['100'])} at 100).")
    p.append(f"* **The real area against a random one.** With {RETRIEVER_NAMES[R]}, the soft bonus for the step's "
             f"own area (beta = {tuned[R + ':boost_area']}) changes recall@10 by "
             f"{_pp(mn[R]['boost_area']['all']['10'])} points; the same bonus for a random area drawn from the "
             f"step's own proof by {_pp(mn[R]['boost_rand_proof']['all']['10'])}, and for a random area drawn "
             f"from all judged steps by {_pp(mn[R]['boost_rand_global']['all']['10'])}. Real minus random (proof): "
             f"{_pp(pr[R]['boost_area_minus_boost_rand_proof']['all']['10'])} points, and on switch steps "
             f"{_pp(pr[R]['boost_area_minus_boost_rand_proof']['switch']['10'])}. The draw from the proof equals "
             f"the step's own area {100 * s['eval']['random_proof_equals_own']:.0f}% of the time (most proofs stay "
             "in one area), so this control differs from the real label mostly where a proof mixes areas. As a "
             "hard filter, the "
             f"step's area keeps recall@10 at {_pc(lv[R]['area']['all']['10'])}, a random area from the proof at "
             f"{_pc(lv[R]['area_rand_proof']['all']['10'])} and a random area from all steps at "
             f"{_pc(lv[R]['area_rand_global']['all']['10'])}.")
    p.append(f"* **A bonus for other areas.** Giving the same bonus to premises filed in another area "
             f"(whitelist excluded) changes recall@10 by {_pp(mn[R]['boost_cross']['all']['10'])} points "
             f"({RETRIEVER_NAMES[R]}); on switch steps by {_pp(mn[R]['boost_cross']['switch']['10'])}. "
             f"Tuned on its own on the tuning fold, its best size is beta = {tuned[R + ':boost_cross_tuned']}.")
    p.append(f"* **Stay and switch steps.** With {RETRIEVER_NAMES[R]}, the own-area bonus changes recall@10 by "
             f"{_pp(mn[R]['boost_area']['switch']['10'])} points on switch steps and "
             f"{_pp(mn[R]['boost_area']['stay']['10'])} on stay steps (switch minus stay "
             f"{_pp(ct[R]['boost_area']['switch_minus_stay']['10'])}); the hard filter by "
             f"{_pp(mn[R]['area']['switch']['10'])} and {_pp(mn[R]['area']['stay']['10'])}.")
    p.append(f"* **Proofs with and without an area transition.** With {RETRIEVER_NAMES[R]}, the hard filter "
             f"changes recall@10 by {_pp(mn[R]['area']['proof_transition']['10'])} points in proofs with at least one "
             f"transition and {_pp(mn[R]['area']['proof_no_transition']['10'])} in proofs without one; the own-area "
             f"bonus by {_pp(mn[R]['boost_area']['proof_transition']['10'])} and "
             f"{_pp(mn[R]['boost_area']['proof_no_transition']['10'])}.")
    return p


def render_reframe(s: dict) -> str:
    lv, mn, pr, ct = (s["results"][k] for k in ("levels", "minus_none", "pairs", "contrasts"))
    tuned, ev, cov, st = s["tuned"], s["eval"], s["coverage"], s["settings"]
    sub = s["results"]["subsets"]
    L = ["# Premise retrieval with area information: more retrievers, metrics and controls", "",
         "This extends the premise retrieval check in `results/robustness/retrieval_check/` (same steps, same "
         "cited premises, same folds, same BM25 and BM25 + popularity retrievers). It adds a third retriever "
         "and its fusion with BM25, recall@10/50/100 and the mean reciprocal rank for every condition, a hard "
         "filter with fallback, a bonus for premises from other areas, and controls that hand the same bonus or "
         "filter a random area of the same distribution. Numbers for the conditions both runs share are the same "
         "as in that folder.", "",
         "**The dense retriever here is not a neural embedder.** It is latent semantic analysis (LSA): TF-IDF "
         "weights of the Lean identifiers and symbols, projected onto 256 directions by a truncated singular "
         "value decomposition, and ranked by cosine similarity. It needs no GPU and no download, and it stands in "
         "for a learned dense retriever such as ReProver only in that it compares goals and premises in a "
         "low-dimensional space instead of by shared terms.", "",
         "## Plain-language summary", "", *reframe_summary(s), "",
         "All intervals are 95% bootstrap intervals over proofs (2,000 resamples); changes are paired, on the "
         "same steps. Figure: `retrieval_reframe.pdf` / `.png` (A: recall@10 of each retriever under four "
         "conditions; B: change in recall@10 against no filter for the step's area, random areas and other "
         "areas, on stay and switch steps, BM25 + popularity; C: change in recall@10 as the bonus size grows, "
         "BM25 + popularity, all steps).", "",
         "## Definitions", "",
         "* **Area**: a two-digit MSC 2020 class (Mathematics Subject Classification). A step's area is the class "
         "both Claude judges gave its goal (the consensus). A premise's area is the class of its Mathlib folder.",
         "* **Cited premises** (targets): the lemmas named in the step's tactic text that the corpus holds, as in "
         "the earlier check.",
         "* **Recall@k**: the share of a step's cited premises among the k premises ranked highest, averaged over "
         "steps (ties in random order, in expectation).",
         "* **MRR** (mean reciprocal rank): for each step, 1 divided by the rank of its best-ranked cited premise "
         "(0 when a filter removes all of them), averaged over steps. A premise's rank is its expected position "
         "when ties are put in random order; with several cited premises the step takes the largest of their "
         "expected reciprocal ranks.",
         "* **BM25** and **BM25 + popularity**: as in the earlier check (k1 = 1.2, b = 0.75; popularity weight "
         f"gamma = {tuned['gamma']}, tuned on the tuning fold).",
         "* **LSA**: TF-IDF (sublinear term frequency) over the BM25 terms that occur in at least "
         f"{st['lsa']['min_df']} premises ({st['lsa']['terms']:,} terms), truncated SVD to {st['lsa']['dims']} "
         "dimensions "
         f"({100 * st['lsa']['explained_variance']:.1f}% of the TF-IDF variance), cosine similarity between the "
         "goal and the premise text.",
         f"* **BM25 + LSA fused (RRF)**: reciprocal rank fusion, the sum over the two rankings of 1 / ({st['rrf_k']} "
         "+ rank). Under a hard filter, the fused order is restricted to the allowed premises.",
         "* **Bonus** (soft conditions): the retriever's score divided by the query's top score (BM25 + popularity "
         "is already on that scale), plus beta for the premises the condition favours.",
         "* **Stay / switch step**: the next step's consensus area equals / differs from this step's.",
         "* **Proof with a transition**: a proof in which at least one pair of consecutive judged steps has "
         "different consensus areas; every evaluation step of the proof falls in that group.",
         "* **Random area (proof)**: for each step, an area drawn at random from the consensus areas of all judged "
         "steps of its own proof, each with its frequency there (the step's own area included). **Random area "
         "(all)**: drawn from the consensus areas of all judged steps. Both keep the distribution of the real "
         f"label and drop its link to the step. Each random condition is the average of {st['random_draws']} "
         f"independent draws per step. The draw equals the step's own area {100 * ev['random_proof_equals_own']:.1f}% "
         f"of the time (proof) and {100 * ev['random_global_equals_own']:.1f}% (all).", "",
         "Conditions:", ""]
    for c in REFRAME_CONDITIONS:
        L.append(f"* `{c}`: {REFRAME_NOTES[c]}")
    L += ["", "Bonus sizes (beta), tuned on the tuning fold for mean recall@10 over all steps (`_sw`: over switch "
          "steps). `boost_area` takes the best positive beta, so its bonus is always on; `boost_cross` and the "
          "random bonuses reuse it for the same retriever, so that only which premises get the bonus changes. "
          "The last column is the best beta for the cross-area bonus tuned on its own:", "",
          "| retriever | boost_area | boost_area_sw | boost_next3 | boost_cross (own tuning) |",
          "|---|---|---|---|---|"]
    for r in REFRAME_RETRIEVERS:
        L.append(f"| {RETRIEVER_NAMES[r]} | {tuned[r + ':boost_area']} | {tuned[r + ':boost_area_sw']} | "
                 f"{tuned[r + ':boost_next3']} | {tuned[r + ':boost_cross_tuned']} |")
    L += ["", "For the other bonuses, a beta of 0 means no bonus helped on the tuning fold, so the condition equals "
          "`none`.", "",
          "## Data", "",
          f"* Corpus: {cov['corpus_premises']:,} premises (LeanDojo Benchmark 4 Mathlib theorems, name and statement).",
          f"* Evaluation: {ev['steps']:,} steps in {ev['proofs']:,} proofs with {ev['targets']:,} cited premises "
          f"(folds 1 to 4 of 5; fold 0 tunes gamma and beta). {ev['stay']:,} stay steps, {ev['switch']:,} switch "
          "steps; steps whose next step has no consensus area count in the other groups only.",
          f"* Proof split: {sub['proof_transition']['steps']:,} steps in {sub['proof_transition']['proofs']:,} "
          f"proofs with a transition, {sub['proof_no_transition']['steps']:,} steps in "
          f"{sub['proof_no_transition']['proofs']:,} proofs without one (judged steps: {ev['judged_steps']:,} in "
          f"{ev['judged_proofs']:,} proofs).", ""]
    for r in REFRAME_RETRIEVERS:
        L += [f"## {RETRIEVER_NAMES[r]}", "", "All evaluation steps; second line of each cell: paired change against "
              "no filter (percentage points for recall, raw units for MRR).", "",
              "| condition | recall@10 | recall@50 | recall@100 | MRR |", "|---|---|---|---|---|"]
        for c in REFRAME_CONDITIONS:
            cells = []
            for metric in ("10", "50", "100", "mrr"):
                x = _cell(lv[r][c]["all"][metric], metric)
                if c != "none":
                    x += "<br>" + _cell(mn[r][c]["all"][metric], metric, True)
                cells.append(x)
            L.append(f"| `{c}` | " + " | ".join(cells) + " |")
        L += ["", "Change in recall@10 against no filter by group (points):", "",
              "| condition | stay | switch | switch minus stay | proofs with a transition | proofs without one "
              "| with minus without |", "|---|---|---|---|---|---|---|"]
        for c in REFRAME_CONDITIONS[1:]:
            d = mn[r][c]
            L.append(f"| `{c}` | {_pp(d['stay']['10'])} | {_pp(d['switch']['10'])} | "
                     f"{_pp(ct[r][c]['switch_minus_stay']['10'])} | {_pp(d['proof_transition']['10'])} | "
                     f"{_pp(d['proof_no_transition']['10'])} | "
                     f"{_pp(ct[r][c]['transition_minus_no_transition']['10'])} |")
        L += ["", "Change in MRR against no filter by group:", "",
              "| condition | stay | switch | proofs with a transition | proofs without one |", "|---|---|---|---|---|"]
        for c in REFRAME_CONDITIONS[1:]:
            d = mn[r][c]
            L.append(f"| `{c}` | {_mrr(d['stay']['mrr'], True)} | {_mrr(d['switch']['mrr'], True)} | "
                     f"{_mrr(d['proof_transition']['mrr'], True)} | {_mrr(d['proof_no_transition']['mrr'], True)} |")
        L += ["", "Paired comparisons (all steps; recall in points, MRR in raw units):", "",
              "| comparison | recall@10 | recall@100 | MRR | recall@10, switch steps |", "|---|---|---|---|---|"]
        for c, against in REFRAME_PAIRS:
            d = pr[r][f"{c}_minus_{against}"]
            L.append(f"| `{c}` minus `{against}` | {_pp(d['all']['10'])} | {_pp(d['all']['100'])} | "
                     f"{_mrr(d['all']['mrr'], True)} | {_pp(d['switch']['10'])} |")
        L.append("")
    L += [f"## Bonus size ({RETRIEVER_NAMES[SWEEP_RETRIEVER]}, evaluation folds)", "",
          "Change in recall@10 against no filter (points) as beta grows; the same bonus given to the step's own "
          "area, to other areas, and to a random area. This sweep is descriptive: beta is chosen on the tuning "
          "fold above, not here.", "",
          "| beta | steps | step's area | other areas | random (proof) | random (all) |", "|---|---|---|---|---|---|"]
    sw = {(x["condition"], x["beta"], x["steps"]): x for x in s["results"]["sweep"]}
    for b in st["sweep_betas"]:
        for subn in ("all", "stay", "switch"):
            L.append(f"| {b:g} | {subn} | " + " | ".join(_pp(sw[(c, b, subn)]) for c in SWEEP_CONDITIONS) + " |")
    L += ["", "## Caveats", "",
          "* LSA is a linear, count-based model fitted on the premise corpus alone; a neural retriever trained "
          "on proof data could use area information differently, and this run says nothing about one.",
          "* The fused retriever ranks by rank positions only, so the hard filter restricts the fused order rather "
          "than fusing two filtered rankings.",
          "* The random conditions average a few draws per step; the intervals resample proofs, not draws.",
          "* Steps, targets, the whitelist and the area of a premise are those of the earlier check, with its "
          "caveats (targets from tactic text only, folder areas, no accessibility restriction).", "",
          "## Command", "",
          "From the repository root, with the inputs of the earlier check (LeanDojo tables in `data/leandojo/`, the "
          "judge sample in `data/pilot3/`, the premise labels of `markov-lean premise-labels`):", "", "```",
          "PYTHONPATH=src python -m markov_lean.retrieval_check --reframe \\",
          "    --premise results/premise-switches/all_proofs/labels.parquet \\",
          "    --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet \\",
          "    --corpus data/leandojo/leandojo_train.parquet data/leandojo/leandojo_val.parquet "
          "data/leandojo/leandojo_test.parquet \\",
          "    --out results/reframe/retrieval --cache /tmp/work/retrieval_cache", "```", "",
          *(["This checkout holds none of those four inputs, so the run behind these numbers read the same files "
             "from a copy outside the repository; `summary.json` records the exact command and paths.", ""]
            if str(s.get("inputs", {}).get("labels", "")).startswith("/") else []),
          f"Runtime: {s['seconds'] / 60:.0f} minutes on {__import__('os').cpu_count()} CPU cores with the cache of "
          "the earlier check in place (add about 15 minutes to build it). No API call, no download. Tests: "
          "`PYTHONPATH=src python -m pytest -q tests/test_retrieval_check.py tests/test_retrieval_conditions.py`.", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--premise", default="results/premise-switches/all_proofs/labels.parquet")
    ap.add_argument("--labels", default="data/pilot3/judge_labels.parquet")
    ap.add_argument("--steps", default="data/pilot3/sample_steps.parquet")
    ap.add_argument("--corpus", nargs="+", default=[f"data/leandojo/leandojo_{s}.parquet"
                                                     for s in ("train", "val", "test")])
    ap.add_argument("--out", default=None,
                    help="default results/robustness/retrieval_check, or results/reframe/retrieval with --reframe")
    ap.add_argument("--reframe", action="store_true",
                    help="the extended run: LSA and fused retrievers, fallback, cross-area and random-area "
                         "conditions, recall@10/50/100 and MRR")
    ap.add_argument("--draws", type=int, default=N_DRAWS, help="random-area draws per step (--reframe)")
    ap.add_argument("--workers", type=int, default=4, help="worker processes (--reframe)")
    ap.add_argument("--cache", default="/tmp/work/retrieval_cache")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    cmd = "python -m markov_lean.retrieval_check " + " ".join(argv if argv is not None else __import__("sys").argv[1:])
    if a.reframe:
        s = run_reframe(a.premise, a.labels, a.steps, a.corpus, a.out or "results/reframe/retrieval", a.cache,
                        n_boot=a.n_boot, seed=a.seed, batch=a.batch, draws=a.draws, workers=a.workers,
                        command=cmd)
    else:
        s = run(a.premise, a.labels, a.steps, a.corpus, a.out or "results/robustness/retrieval_check", a.cache,
                n_boot=a.n_boot, seed=a.seed, batch=a.batch, command=cmd)
    print(json.dumps({"out": a.out or ("results/reframe/retrieval" if a.reframe else
                                         "results/robustness/retrieval_check"), "seconds": s["seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
