"""Judge families on the gold sets: per-area accuracy, shared errors, and what the errors do to the switch ratio.

    python -m markov_lean.judge_families run --gold-labels results/gold results/judge_families \\
        --out results/judge_families/analysis --figures paper/figures

The paper's area labels come from language-model judges of several model families (Anthropic's Claude
Haiku and Sonnet; NVIDIA-hosted Nemotron, GLM, Step, Mistral and MiniMax; a local Qwen). One accuracy
number per judge hides two questions this module answers on the gold problems (``gold.py``) that every
compared judge labelled:

1. **Per area.** For each judge and gold area ``c``: the true positive rate ``TPR_c = P(pred = c | gold = c)``
   (recall), the false positive rate ``FPR_c = P(pred = c | gold != c)``, precision, and the over-prediction
   ``P(pred = c) - P(gold = c)`` (positive: the judge pulls other areas into ``c``).  Where a family is better
   or worse is the paired difference of these numbers on the same problems.
2. **Shared or private errors.** The judge-by-problem error matrix: pairwise Cohen's kappa of the error
   indicators, the lift ``P(both wrong) / (P(a wrong) P(b wrong))``, how often two judges that are both wrong
   give the same wrong code, Fleiss' kappa of the error indicators, and the number of judges wrong on each
   problem against the number expected if every judge erred independently at its own rate.  A logistic model
   of an error on the problem's features (gold area, source, statement length, notation) with judge effects
   says which properties of a problem make every family miss it, and an interaction with the Claude family
   says which make Claude miss it more or less than the others.

A third part, ``switch_sim``, asks what each family's confusion pattern does to the within-proof matched
ratio ``rho_wp`` (``confound.matched_ratio``, all-three-measures cells): the Claude consensus labels of the
pilot are corrupted with each judge's gold confusion matrix and the ratio is recomputed on the same pairs and
cells.  Two corruption models bracket real errors: ``step`` draws every step's error independently (errors
that come and go between neighbouring steps, the most switch-making case) and ``proof`` draws one error per
(proof, area) and applies it to every step of that area in the proof (a judge that always reads one kind of
goal the same wrong way).

Expert step labels (``results/calibration/expert``) add a step-level check where the judges labelled those
steps (Claude's production labels; the free NVIDIA judges once ``judge-families.yml`` has run).

All intervals are 95% percentile bootstraps over problems (gold) or steps (expert), 2000 resamples unless
``--n-boot`` says otherwise; paired differences resample the same problems.  No API call.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pandas as pd

from markov_lean import gold as G
from markov_lean import judge_accuracy as JA
from markov_lean import msc

DEFAULT_OUT = "results/judge_families/analysis"
DEFAULT_FIGURES = "paper/figures"
DEFAULT_EXPERT = "results/calibration/expert/items.csv"

# judge id -> (short name, family, developer); order = display order
JUDGES: dict[str, tuple[str, str, str]] = {
    "claude-haiku-5-5": ("Haiku", "Claude", "Anthropic"),
    "claude-sonnet-5-5": ("Sonnet", "Claude", "Anthropic"),
    "nim/nvidia/nemotron-3.5-super-vl-120b-a12b": ("Nemotron", "Nemotron", "NVIDIA"),
    "nim/z-ai/glm-5.3-flash": ("GLM", "GLM", "Z.ai"),
    # v26: displayed as StepFun, the name the paper uses (Step clashed with "proof step")
    "nim/stepfun-ai/step-5-preview": ("StepFun", "StepFun", "StepFun"),
    "nim/mistralai/mistral-large-4-1t-a52b": ("Mistral", "Mistral", "Mistral AI"),
    "nim/minimaxai/minimax-m3.1-flash": ("MiniMax", "MiniMax", "MiniMax"),
    "nim/nvidia/nemotron-3.5-lightning-30b-a3b": ("Nemotron 30B", "Nemotron", "NVIDIA"),
    "nim/nvidia/nemotron-3-ultra-550b-a55b": ("Nemotron 550B", "Nemotron", "NVIDIA"),
    "nim/moonshotai/kimi-k3.1-pro": ("Kimi", "Kimi", "Moonshot AI"),
    "nim/google/gemma-3-12b-it": ("Gemma 12B", "Gemma", "Google"),
    "nim/google/gemma-3-4b-it": ("Gemma 4B", "Gemma", "Google"),
    "ollama/qwen2.5:7b-instruct@v2": ("Qwen 7B", "Qwen", "Alibaba"),
}
# models added by judge-families.yml are named from their id: family = the vendor prefix
VENDOR_FAMILY = {"meta": "Llama", "qwen": "Qwen", "deepseek-ai": "DeepSeek", "nvidia": "Nemotron",
                 "google": "Gemma", "microsoft": "Phi", "ibm": "Granite", "moonshotai": "Kimi",
                 "openai": "GPT-OSS", "mistralai": "Mistral", "z-ai": "GLM", "stepfun-ai": "StepFun",
                 "minimaxai": "MiniMax"}
LEVELS = {-1: "statement", 0: "goal"}
PREVIEW = Path(DEFAULT_OUT) / "preview"   # grayscale and deuteranopia previews of the figures

# coarse neighbourhoods of MSC top-level classes, for "near" vs "far" errors (MSC 2020's own grouping of the
# classes into foundations, discrete, algebra, analysis, geometry and topology, applied)
NEIGHBOURHOODS = {
    "foundations": ["00", "01", "03", "08", "18"],
    "discrete": ["05", "06", "68"],
    "algebra": ["11", "12", "13", "14", "15", "16", "17", "19", "20", "22"],
    "analysis": ["26", "28", "30", "31", "32", "33", "34", "35", "37", "39", "40", "41", "42", "43", "44", "45",
                 "46", "47", "49"],
    "geometry": ["51", "52", "53", "54", "55", "57", "58"],
    "applied": ["60", "62", "65", "90", "91", "93", "94"],
}
HOOD = {c: k for k, cs in NEIGHBOURHOODS.items() for c in cs}

# notation features of a Lean statement (regexes on the statement text)
NOTATION = {
    "reals": r"ℝ|Real\.",
    "complex": r"ℂ|Complex\.",
    "integers": r"ℤ|ℕ|Int\.|Nat\.",
    "finset_sum": r"∑|∏|Finset",
    "matrix_linear": r"Matrix|LinearMap|Module|→ₗ|FiniteDimensional|Submodule",
    "group": r"Group|Subgroup|MulAction|orderOf|QuotientGroup|IsCyclic",
    "ring_field": r"Ring|Ideal|Field|Polynomial|IsIntegral|Algebra",
    "topology": r"Topolog|IsOpen|IsClosed|IsCompact|Continuous|Metric|𝓝|Filter",
    "limits": r"Tendsto|deriv|∫|HasDerivAt|Summable|atTop|CauchySeq",
    "sets_functions": r"Set\b|Function\.|Injective|Surjective|Bijective|∈|⊆",
}


def judge_meta(j: str) -> tuple[str, str, str]:
    if j in JUDGES:
        return JUDGES[j]
    m = re.match(r"(?:nim/)?([^/]+)/(.+)", j)
    vendor, name = (m.group(1), m.group(2)) if m else ("", j)
    fam = VENDOR_FAMILY.get(vendor, vendor or "other")
    if fam == "Nemotron" and "llama" in name.lower():
        fam = "Llama"   # NVIDIA's Llama-based Nemotron models are Llama fine-tunes
    short = re.sub(r"-instruct.*|-preview|-flash", "", name)
    return short, fam, vendor


def short(j: str) -> str:
    return judge_meta(j)[0]


def family(j: str) -> str:
    return judge_meta(j)[1]


def judge_order(judges) -> list[str]:
    known = [j for j in JUDGES if j in set(judges)]
    rest = sorted(j for j in judges if j not in JUDGES)
    return known + rest


# --------------------------------------------------------------------------- inputs


def find_label_files(paths: Sequence[str | Path]) -> list[Path]:
    out = []
    for p in map(Path, paths):
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            out += sorted(q for q in p.rglob("labels.parquet") if "bench" not in q.parts and "expert" not in q.parts)
    return out


def read_gold_labels(paths: Sequence[str | Path]) -> pd.DataFrame:
    """Long table: judge, proof_id, level ('statement' = step -1, 'goal' = step 0), pred, confidence."""
    parts = []
    for f in find_label_files(paths):
        d = pd.read_parquet(f)
        if not {"proof_id", "step", "judge", "msc"} <= set(d.columns):
            continue
        if "confidence" not in d.columns:
            d["confidence"] = np.nan
        parts.append(d[["proof_id", "step", "judge", "msc", "confidence"]])
    lab = JA.clean_labels(pd.concat(parts, ignore_index=True))
    lab = lab[lab.step.isin(LEVELS)].drop_duplicates(["judge", "proof_id", "step"], keep="last")
    lab["level"] = lab.step.map(LEVELS)
    lab = lab.rename(columns={"msc": "pred"})
    lab["confidence"] = pd.to_numeric(lab.confidence, errors="coerce")
    return lab[["judge", "proof_id", "level", "pred", "confidence"]].reset_index(drop=True)


def problem_features(gold: pd.DataFrame) -> pd.DataFrame:
    g = gold.set_index("id")
    st = g.statement.fillna("").astype(str)
    f = pd.DataFrame({"gold": g.msc, "source": g.source, "chars": st.str.len()}, index=g.index)
    f["log_chars"] = np.log10(f.chars.clip(lower=10))
    for k, rx in NOTATION.items():
        f[k] = st.str.contains(rx, regex=True).astype(int)
    f["hood"] = f.gold.map(HOOD).fillna("other")
    return f


def wide_predictions(lab: pd.DataFrame, level: str, judges: list[str], items: set) -> pd.DataFrame:
    w = lab[(lab.level == level) & lab.judge.isin(judges) & lab.proof_id.isin(items)]
    return w.pivot_table(index="proof_id", columns="judge", values="pred", aggfunc="first")


def shared_items(lab: pd.DataFrame, judges: list[str], strict_ids: set, level: str = "statement") -> set:
    s = None
    for j in judges:
        ids = set(lab.proof_id[(lab.judge == j) & (lab.level == level) & lab.pred.notna()])
        s = ids if s is None else s & ids
    return (s or set()) & strict_ids


# --------------------------------------------------------------------------- statistics


def boot_weights(n: int, B: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.multinomial(n, np.full(n, 1 / n), size=B).astype(float) if n else np.zeros((B, 0))


def q(x, level=0.95) -> list[float]:
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if not len(x):
        return [float("nan"), float("nan")]
    a = (1 - level) / 2
    return [float(np.quantile(x, a)), float(np.quantile(x, 1 - a))]


def wratio(num: np.ndarray, den: np.ndarray, W: np.ndarray) -> tuple[float, list[float]]:
    """sum(num)/sum(den) and its bootstrap interval (num, den per item; W the (B, n) weights)."""
    d0 = den.sum()
    est = float(num.sum() / d0) if d0 > 0 else float("nan")
    dd = W @ den
    bb = np.divide(W @ num, dd, out=np.full(len(W), np.nan), where=dd > 0)
    return est, q(bb)


def per_area(golds: np.ndarray, preds: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    """TPR, FPR, precision and over-prediction per judge and gold area, with bootstrap intervals."""
    rows = []
    areas = sorted(set(golds))
    n = len(golds)
    for j in preds.columns:
        p = preds[j].fillna("").to_numpy(object)
        for c in areas:
            pos, hit = golds == c, (p == c)
            tp = (pos & hit).astype(float)
            fp = (~pos & hit).astype(float)
            tpr = wratio(tp, pos.astype(float), W)
            fpr = wratio(fp, (~pos).astype(float), W)
            prec = wratio(tp, hit.astype(float), W)
            over = hit.astype(float) - pos.astype(float)
            ob = (W @ over) / n
            rows.append({"judge": j, "short": short(j), "family": family(j), "area": c, "n_gold": int(pos.sum()),
                         "n_pred": int(hit.sum()), "tpr": tpr[0], "tpr_ci": tpr[1], "fpr": fpr[0], "fpr_ci": fpr[1],
                         "precision": prec[0], "precision_ci": prec[1], "over": float(over.mean()), "over_ci": q(ob)})
    return pd.DataFrame(rows)


def accuracy_table(golds: np.ndarray, preds: pd.DataFrame, W: np.ndarray) -> pd.DataFrame:
    rows = []
    areas = sorted(set(golds))
    for j in preds.columns:
        p = preds[j].fillna("").to_numpy(object)
        ok = (p == golds).astype(float)
        acc = wratio(ok, np.ones(len(ok)), W)
        rec = np.array([[(W[b] * ok * (golds == c)).sum() / max((W[b] * (golds == c)).sum(), 1e-12) for c in areas]
                        for b in range(min(len(W), 1000))])
        bal0 = float(np.mean([ok[golds == c].mean() for c in areas]))
        wrong = p != golds
        near = wrong & np.array([HOOD.get(a) == HOOD.get(b) and HOOD.get(a) is not None for a, b in zip(p, golds)])
        rows.append({"judge": j, "short": short(j), "family": family(j), "n": len(ok), "accuracy": acc[0],
                     "accuracy_ci": acc[1], "balanced_accuracy": bal0, "balanced_ci": q(rec.mean(1)),
                     "errors": int(wrong.sum()), "near_share": float(near.sum() / max(wrong.sum(), 1))})
    return pd.DataFrame(rows)


def cohen(a: np.ndarray, b: np.ndarray, w: np.ndarray | None = None) -> float:
    w = np.ones(len(a)) if w is None else w
    s = w.sum()
    pa, pb = (w * a).sum() / s, (w * b).sum() / s
    po = (w * (a == b)).sum() / s
    pe = pa * pb + (1 - pa) * (1 - pb)
    return float((po - pe) / (1 - pe)) if pe < 1 else float("nan")


def fleiss_binary(E: np.ndarray, w: np.ndarray | None = None) -> float:
    """Fleiss' kappa of a (items, raters) 0/1 matrix, items weighted by ``w``."""
    n_i, k = E.shape
    w = np.ones(n_i) if w is None else w
    ones = E.sum(1)
    P_i = (ones * (ones - 1) + (k - ones) * (k - ones - 1)) / (k * (k - 1))
    Pbar = (w * P_i).sum() / w.sum()
    p1 = (w * ones).sum() / (w.sum() * k)
    Pe = p1 ** 2 + (1 - p1) ** 2
    return float((Pbar - Pe) / (1 - Pe)) if Pe < 1 else float("nan")


def poisson_binomial(p: np.ndarray) -> np.ndarray:
    d = np.array([1.0])
    for pi in p:
        d = np.convolve(d, [1 - pi, pi])
    return d


def error_overlap(golds: np.ndarray, preds: pd.DataFrame, W: np.ndarray) -> dict:
    J = list(preds.columns)
    P = preds.fillna("").to_numpy(object)
    E = (P != golds[:, None]).astype(float)
    n, k = E.shape
    pair = []
    for a in range(k):
        for b in range(a + 1, k):
            ea, eb = E[:, a], E[:, b]
            both = ea * eb
            lift0 = both.mean() / max(ea.mean() * eb.mean(), 1e-12)
            lb = (W @ both / n) / np.maximum((W @ ea / n) * (W @ eb / n), 1e-12)
            same = both * (P[:, a] == P[:, b])
            sw = wratio(same, both, W)
            kb = [cohen(ea, eb, w) for w in W[:500]]
            pair.append({"a": J[a], "b": J[b], "a_short": short(J[a]), "b_short": short(J[b]),
                         "same_family": family(J[a]) == family(J[b]), "both_wrong": int(both.sum()),
                         "kappa_errors": cohen(ea, eb), "kappa_errors_ci": q(kb), "lift": float(lift0),
                         "lift_ci": q(lb), "same_wrong_code": sw[0], "same_wrong_code_ci": sw[1]})
    # number of judges wrong per problem against independent errors at each judge's own rate
    obs = np.bincount(E.sum(1).astype(int), minlength=k + 1) / n
    exp = poisson_binomial(E.mean(0))
    ob_b, ex_b = [], []
    for w in W[:1000]:
        ob_b.append(np.bincount(E.sum(1).astype(int), weights=w, minlength=k + 1) / w.sum())
        ex_b.append(poisson_binomial((w @ E) / w.sum()))
    ob_b, ex_b = np.array(ob_b), np.array(ex_b)
    fk = fleiss_binary(E)
    fk_b = [fleiss_binary(E, w) for w in W[:1000]]
    # share of all errors that fall on problems most judges miss
    nw = E.sum(1)
    errs = E.sum()
    shared_share = float((E[nw > k / 2].sum()) / max(errs, 1))
    ss_b = [float(((w * nw * (nw > k / 2)).sum()) / max((w * nw).sum(), 1e-12)) for w in W[:1000]]
    return {"judges": J, "n_items": int(n), "pairs": pair, "fleiss_kappa_errors": fk, "fleiss_kappa_errors_ci": q(fk_b),
            "n_wrong_observed": obs.tolist(), "n_wrong_observed_ci": [q(ob_b[:, i]) for i in range(k + 1)],
            "n_wrong_independent": exp.tolist(), "n_wrong_independent_ci": [q(ex_b[:, i]) for i in range(k + 1)],
            "all_right": float(obs[0]), "all_right_independent": float(exp[0]),
            "errors_on_majority_missed": shared_share, "errors_on_majority_missed_ci": q(ss_b),
            "errors_total": int(errs)}


def confusion_flows(golds: np.ndarray, preds: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for j in preds.columns:
        p = preds[j].fillna("none").to_numpy(object)
        for g_, p_ in zip(golds, p):
            if g_ != p_:
                rows.append({"judge": j, "short": short(j), "family": family(j), "gold": g_, "pred": p_})
    d = pd.DataFrame(rows)
    if d.empty:
        return d
    return d.groupby(["judge", "short", "family", "gold", "pred"]).size().rename("n").reset_index()


def confusion_matrices(golds: np.ndarray, preds: pd.DataFrame) -> dict[str, pd.DataFrame]:
    out = {}
    for j in preds.columns:
        p = preds[j].fillna("none").astype(str)
        out[j] = pd.crosstab(pd.Series(golds, name="gold"), pd.Series(p.to_numpy(), name="pred"))
    return out


def area_gaps(golds: np.ndarray, preds: pd.DataFrame, W: np.ndarray, group: list[str], rest: list[str]) -> pd.DataFrame:
    """Paired difference of per-area TPR: mean over ``group`` minus mean over ``rest``, on the same problems."""
    rows = []
    P = preds.fillna("").to_numpy(object)
    ok = (P == golds[:, None]).astype(float)
    gi = [list(preds.columns).index(j) for j in group]
    ri = [list(preds.columns).index(j) for j in rest]
    for c in sorted(set(golds)):
        m = (golds == c).astype(float)
        if m.sum() == 0:
            continue
        diff_item = (ok[:, gi].mean(1) - ok[:, ri].mean(1)) * m
        d0 = diff_item.sum() / m.sum()
        dm = W @ m
        db = np.divide(W @ diff_item, dm, out=np.full(len(W), np.nan), where=dm > 0)
        g0 = (ok[:, gi].mean(1) * m).sum() / m.sum()
        r0 = (ok[:, ri].mean(1) * m).sum() / m.sum()
        rows.append({"area": c, "n_gold": int(m.sum()), "group_tpr": float(g0), "rest_tpr": float(r0),
                     "diff": float(d0), "diff_ci": q(db)})
    return pd.DataFrame(rows)


def feature_effects(golds: np.ndarray, preds: pd.DataFrame, feats: pd.DataFrame, items: list[str], W: np.ndarray,
                    group: list[str] | None = None) -> pd.DataFrame:
    """Error rate (mean over judges) on problems with and without each feature, the difference, and (with
    ``group``) how much larger that difference is for the group (Claude) than for the other judges.  One row per
    feature; intervals resample problems.  (Too few problems for a joint model: with 160 problems and ~20
    features a logistic fit separates.)"""
    J = list(preds.columns)
    E = (preds.fillna("").to_numpy(object) != golds[:, None]).astype(float)
    f = feats.loc[items]
    bins = {k: f[k].to_numpy(int) for k in NOTATION}
    bins["long statement"] = (f.chars > f.chars.median()).to_numpy(int)
    for s_ in sorted(f.source.unique()):
        bins[f"source {s_}"] = (f.source == s_).to_numpy(int)
    gi = [J.index(j) for j in group] if group else []
    ri = [k for k in range(len(J)) if k not in gi]
    e_all = E.mean(1)
    e_g = E[:, gi].mean(1) if gi else None
    e_r = E[:, ri].mean(1) if gi else None
    rows = []
    for name, x in bins.items():
        n1 = int(x.sum())
        if n1 < 5 or n1 > len(x) - 5:
            continue
        x = x.astype(float)
        def diff(e, w=None):
            w = np.ones(len(x)) if w is None else w
            a, b = (w * x).sum(), (w * (1 - x)).sum()
            return (w * x * e).sum() / a - (w * (1 - x) * e).sum() / b if a > 0 and b > 0 else np.nan
        r = {"feature": name, "n_with": n1, "err_with": float((x * e_all).sum() / x.sum()),
             "err_without": float(((1 - x) * e_all).sum() / (1 - x).sum()), "diff": float(diff(e_all)),
             "diff_ci": q([diff(e_all, w) for w in W[:1000]])}
        if gi:
            dd = lambda w=None: diff(e_g, w) - diff(e_r, w)
            r.update({"claude_minus_others": float(dd()), "claude_minus_others_ci": q([dd(w) for w in W[:1000]])})
        rows.append(r)
    return pd.DataFrame(rows)


def error_kinds(golds: np.ndarray, preds: pd.DataFrame) -> tuple[pd.DataFrame, list[dict]]:
    """Per judge: errors on problems few other judges miss (private: at most one other judge wrong) and on
    problems most judges miss (shared), and how many of its errors fall on contested problems, where a majority
    of judges agree on one code that is not the gold code (the benchmark's label and the statement's content
    plausibly differ there)."""
    J = list(preds.columns)
    P = preds.fillna("").to_numpy(object)
    E = P != golds[:, None]
    k = len(J)
    nw = E.sum(1)
    contested = []
    cflag = np.zeros(len(golds), bool)
    for i in range(len(golds)):
        v = pd.Series(P[i][E[i]]).value_counts()
        if len(v) and v.iloc[0] > k / 2:
            cflag[i] = True
            contested.append({"id": preds.index[i], "gold": golds[i], "majority": v.index[0], "votes": int(v.iloc[0])})
    rows = []
    for a, j in enumerate(J):
        e = E[:, a]
        rows.append({"judge": j, "short": short(j), "family": family(j), "errors": int(e.sum()),
                     "private": int((e & (nw <= 2)).sum()), "shared": int((e & (nw > k / 2)).sum()),
                     "on_contested": int((e & cflag).sum())})
    return pd.DataFrame(rows), contested


def confidence_auc(lab: pd.DataFrame, golds: pd.Series, level: str) -> pd.DataFrame:
    """Does a judge's stated confidence separate its right from its wrong answers (AUROC)?"""
    from sklearn.metrics import roc_auc_score
    rows = []
    for j, d in lab[lab.level == level].groupby("judge"):
        d = d[d.proof_id.isin(golds.index) & d.confidence.notna()]
        if len(d) < 20:
            continue
        ok = (d.pred.to_numpy(object) == golds.loc[d.proof_id].to_numpy(object)).astype(int)
        if ok.min() == ok.max():
            continue
        rows.append({"judge": j, "short": short(j), "n": len(d), "auroc": float(roc_auc_score(ok, d.confidence)),
                     "conf_right": float(d.confidence[ok == 1].mean()), "conf_wrong": float(d.confidence[ok == 0].mean())})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- expert step labels


def expert_steps(items_csv: str | Path, label_paths: Sequence[str | Path], W_seed: int = 0, n_boot: int = 2000) -> dict | None:
    """Each judge's step labels against the author's expert labels (sure items only)."""
    p = Path(items_csv)
    if not p.exists():
        return None
    it = pd.read_csv(p, dtype=str)
    it = it[(it.unsure.astype(str) == "0") & it.expert.notna()].copy()
    it["step"] = it.step.astype(int)
    it["expert"] = it.expert.map(msc.normalize)
    parts = []
    for f in map(Path, label_paths):
        files = [f] if f.is_file() else sorted(f.rglob("labels.parquet")) if f.is_dir() else []
        for g in files:
            d = pd.read_parquet(g, columns=["proof_id", "step", "judge", "msc"])
            d["proof_id"] = d.proof_id.astype(str)
            d = d[d.proof_id.isin(set(it.proof_id))]
            parts.append(d)
    if not parts:
        return None
    lab = JA.clean_labels(pd.concat(parts, ignore_index=True)).drop_duplicates(["judge", "proof_id", "step"], keep="last")
    m = it.merge(lab, on=["proof_id", "step"], how="inner")
    out = {"items_sure": len(it), "judges": {}}
    W = boot_weights(len(it), n_boot, W_seed)
    key = it.proof_id + "#" + it.step.astype(str)
    for j, d in m.groupby("judge"):
        if d.msc.notna().sum() < 50:
            continue
        s = pd.Series((d.msc.to_numpy(object) == d.expert.to_numpy(object)).astype(float),
                      index=d.proof_id + "#" + d.step.astype(str))
        has = key.isin(s.index).to_numpy().astype(float)
        ok = key.map(s).fillna(0).to_numpy(float)
        a = wratio(ok, has, W)
        out["judges"][j] = {"short": short(j), "family": family(j), "n": int(has.sum()), "agreement": a[0],
                            "agreement_ci": a[1]}
    # judges on the common steps they all labelled
    piv = m.pivot_table(index=["proof_id", "step"], columns="judge", values="msc", aggfunc="first")
    piv = piv[[j for j in out["judges"]]].dropna()
    if len(piv) >= 30 and piv.shape[1] >= 2:
        ex = it.set_index(["proof_id", "step"]).expert.loc[piv.index].to_numpy(object)
        Wc = boot_weights(len(piv), n_boot, W_seed + 1)
        out["common"] = {"n": len(piv), "judges": {}}
        for j in piv.columns:
            ok = (piv[j].to_numpy(object) == ex).astype(float)
            a = wratio(ok, np.ones(len(ok)), Wc)
            out["common"]["judges"][j] = {"short": short(j), "agreement": a[0], "agreement_ci": a[1]}
    return out


# --------------------------------------------------------------------------- switch-ratio simulation


def corruption_matrix(cm: pd.DataFrame, areas: list[str], smooth: float = 0.5) -> tuple[np.ndarray, float, np.ndarray]:
    """Row-stochastic ``P(pred | true)`` over ``areas`` from a gold confusion table (rows gold, columns pred),
    with ``smooth`` pseudo-counts on the diagonal; also the judge's overall error rate and the distribution of
    its wrong answers, used for true areas the gold set does not hold."""
    K = len(areas)
    ix = {a: i for i, a in enumerate(areas)}
    C = np.zeros((K, K))
    have = np.zeros(K, bool)
    wrong_to = np.zeros(K)
    tot = err = 0.0
    for g_, row in cm.iterrows():
        for p_, n in row.items():
            if n <= 0:
                continue
            tot += n
            if g_ != p_:
                err += n
                if p_ in ix:
                    wrong_to[ix[p_]] += n
            if g_ in ix and p_ in ix:
                C[ix[g_], ix[p_]] += n
                have[ix[g_]] = True
    eps = err / max(tot, 1)
    wrong_to = wrong_to / wrong_to.sum() if wrong_to.sum() else np.full(K, 1 / K)
    T = np.zeros((K, K))
    for i in range(K):
        if have[i]:
            r = C[i].copy()
            r[i] += smooth
            T[i] = r / r.sum()
        else:
            r = wrong_to.copy()
            r[i] = 0
            r = r / r.sum() if r.sum() else np.full(K, 1 / K)
            T[i] = (1 - eps) * np.eye(K)[i] + eps * r
    return T, eps, have


def _draw(T: np.ndarray, y: np.ndarray, rng) -> np.ndarray:
    cdf = np.cumsum(T[y], 1)
    cdf[:, -1] = 1.0
    u = rng.random(len(y))[:, None]
    return (u > cdf).sum(1)


def switch_sim(cms: dict[str, pd.DataFrame], labels_path: str, steps_path: str, *, reps: int = 20, n_boot: int = 200,
               seed: int = 0, log=print) -> pd.DataFrame | None:
    """rho_wp (all-three-measures cells) of the pilot's Claude consensus labels after corruption with each judge's
    gold confusion matrix, per corruption model, over ``reps`` draws."""
    if not (Path(labels_path).exists() and Path(steps_path).exists()):
        log(f"switch_sim: {labels_path} or {steps_path} missing; skipped")
        return None
    from markov_lean import confound as cf
    from markov_lean.context_free import proof_bootstrap

    d = cf.load_pilot(labels_path, steps_path)
    st = d["steps"]
    M = cf.build_matrices(st, log)
    pr = cf.Pairs(st, st["consensus"].to_numpy(object), M)
    cell = pr.cells("all3")
    W = proof_bootstrap(pr.P, n_boot, seed)
    yl = st["consensus"].to_numpy(object)[pr.rows].astype(str)
    areas = sorted(set(yl))
    ix = {a: i for i, a in enumerate(areas)}
    y = np.array([ix[a] for a in yl])
    base = cf.matched_ratio(pr.switch, pr.lag, cell, pr.proof, pr.P, W=W)
    rows = [{"judge": "none", "short": "consensus as read", "model": "none", "rep": 0, "error_rate": 0.0,
             "ratio_wp": base["ratio_wp"], "ratio_wp_ci": base.get("ratio_wp_ci"),
             "adjacent_rate": base["adjacent_rate"], "far_rate": base["far_rate_matched"]}]
    rng = np.random.default_rng(seed)
    # one group per (proof, true area), for the proof-level model
    grp = pd.factorize(pd.Series(pr.pidx).astype(str) + "#" + pd.Series(y).astype(str))[0]
    for j, cm in cms.items():
        T, eps, _ = corruption_matrix(cm, areas)
        # a matched-rate control: the same error rate, wrong answers spread over the judges' area mix
        mix = np.bincount(y, minlength=len(areas)).astype(float)
        mix /= mix.sum()
        U = np.tile(mix, (len(areas), 1)) * eps
        U[np.arange(len(areas)), np.arange(len(areas))] = 0
        U = U / U.sum(1, keepdims=True) * eps
        U[np.arange(len(areas)), np.arange(len(areas))] = 1 - eps
        for model, Tm in (("step", T), ("proof", T), ("step, uniform errors", U)):
            for r in range(reps):
                if model == "proof":
                    g_true = np.zeros(grp.max() + 1, int)
                    g_true[grp] = y
                    yy = _draw(Tm, g_true, rng)[grp]
                else:
                    yy = _draw(Tm, y, rng)
                sw = (yy[pr.I] != yy[pr.J]).astype(np.int8)
                res = cf.matched_ratio(sw, pr.lag, cell, pr.proof, pr.P, W=W if r == 0 else None)
                rows.append({"judge": j, "short": short(j), "model": model, "rep": r, "error_rate": float(eps),
                             "label_change": float((yy != y).mean()), "ratio_wp": res["ratio_wp"],
                             "ratio_wp_ci": res.get("ratio_wp_ci"), "adjacent_rate": res["adjacent_rate"],
                             "far_rate": res["far_rate_matched"]})
        log(f"switch_sim: {short(j)} done")
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- figures


def figure_areas(pa: pd.DataFrame, acc: pd.DataFrame, judges: list[str], stem: Path, n_items: int) -> list[Path]:
    import matplotlib.pyplot as plt

    from markov_lean import style

    areas = sorted(pa.area.unique())
    names = [short(j) for j in judges]
    T = pa.pivot(index="judge", columns="area", values="tpr").loc[judges, areas]
    Fp = pa.pivot(index="judge", columns="area", values="fpr").loc[judges, areas] * 100
    ng = pa.drop_duplicates("area").set_index("area").n_gold.loc[areas]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 0.32 * len(judges) + 1.5), layout="constrained")
        for ax, M, title, fmt, cmap, vmax in ((axes[0], T, "True positive rate (recall)", "{:.2f}", style.seq_cmap(), 1),
                                              (axes[1], Fp, "False positive rate (%)", "{:.1f}", style.seq_cmap(), None)):
            v = M.to_numpy(float)
            ax.imshow(v, aspect="auto", cmap=cmap, vmin=0, vmax=vmax or max(np.nanmax(v), 1))
            for (r, c), x in np.ndenumerate(v):
                if np.isfinite(x):
                    dark = x > (0.6 * (vmax or np.nanmax(v)))
                    ax.text(c, r, fmt.format(x).lstrip("0") if fmt == "{:.2f}" and x < 1 else fmt.format(x),
                            ha="center", va="center", fontsize=6.5, color="white" if dark else style.COLORS["gray_dark"])
            ax.set_xticks(range(len(areas)), [f"{a}\n({ng[a]})" for a in areas], fontsize=7)
            ax.set_yticks(range(len(judges)), names)
            ax.set_xlabel("Gold area (MSC code, problems)")
            ax.set_title(title)
            ax.tick_params(length=0)
            for s in ax.spines.values():
                s.set_visible(False)
        axes[1].set_yticklabels([])
        style.panel_labels(axes, xs=[-0.2, -0.04])
        out = style.save(fig, stem)
        style.check(fig, PREVIEW / Path(stem).name)
        plt.close(fig)
    return out


def figure_errors(ov: dict, gaps: pd.DataFrame, stem: Path) -> list[Path]:
    import matplotlib.pyplot as plt

    from markov_lean import style

    J = ov["judges"]
    k = len(J)
    K = np.full((k, k), np.nan)
    for p in ov["pairs"]:
        a, b = J.index(p["a"]), J.index(p["b"])
        K[a, b] = K[b, a] = p["kappa_errors"]
    with style.context():
        fig, axes = plt.subplots(1, 3, figsize=(style.TEXT_WIDTH, 2.4), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.15, 1, 1]})
        ax = axes[0]
        ax.imshow(K, cmap=style.div_cmap(), vmin=-1, vmax=1)
        for (r, c), x in np.ndenumerate(K):
            if np.isfinite(x):
                ax.text(c, r, f"{x:.2f}".replace("0.", "."), ha="center", va="center", fontsize=6,
                        color="white" if abs(x) > 0.6 else style.COLORS["gray_dark"])
        ax.set_xticks(range(k), [short(j) for j in J], rotation=60, ha="right", fontsize=7)
        ax.set_yticks(range(k), [short(j) for j in J], fontsize=7)
        ax.set_title("Kappa of error indicators", fontsize=8)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
        ax = axes[1]
        x = np.arange(k + 1)
        obs, exp = np.array(ov["n_wrong_observed"]), np.array(ov["n_wrong_independent"])
        oc = np.array(ov["n_wrong_observed_ci"])
        c_obs = style.ROLE["result"][0]
        c_exp = style.ROLE["baseline"][0]
        ax.bar(x - 0.2, obs, width=0.4, color=c_obs, label="observed")
        ax.errorbar(x - 0.2, obs, yerr=[obs - oc[:, 0], oc[:, 1] - obs], fmt="none", ecolor=style.COLORS["gray_dark"], lw=0.8)
        ax.bar(x + 0.2, exp, width=0.4, color=style.COLORS["blue_light"], hatch="///", edgecolor=c_exp, lw=0.5,
               label="independent errors")
        ax.set_xticks(x)
        ax.set_xlabel("Judges wrong on a problem")
        ax.set_ylabel("Share of problems")
        ax.legend(frameon=False, fontsize=7)
        ax = axes[2]
        g = gaps.sort_values("area")
        yv = np.arange(len(g))
        d = g["diff"].to_numpy()
        ci = np.array(g.diff_ci.tolist())
        c, m = style.ROLE["result"]
        ax.errorbar(d, yv, xerr=[d - ci[:, 0], ci[:, 1] - d], fmt=m, color=c, ms=4, lw=1)
        ax.axvline(0, **style.REFERENCE_LINE)
        ax.set_yticks(yv, [f"{a} ({n})" for a, n in zip(g.area, g.n_gold)], fontsize=7)
        ax.invert_yaxis()
        ax.set_xlabel("Claude minus other\nfamilies, recall")
        style.panel_labels(axes, xs=[-0.35, -0.3, -0.45])
        out = style.save(fig, stem)
        style.check(fig, PREVIEW / Path(stem).name)
        plt.close(fig)
    return out


def figure_switch(sim: pd.DataFrame, stem: Path, judges: list[str]) -> list[Path]:
    import matplotlib.pyplot as plt

    from markov_lean import style

    base = float(sim[sim.model == "none"].ratio_wp.iloc[0])
    s = sim[sim.model != "none"].groupby(["judge", "model"]).ratio_wp.agg(["mean", "min", "max"]).reset_index()
    judges = [j for j in judges if j in set(s.judge)]
    models = [("step", "result"), ("proof", "baseline"), ("step, uniform errors", "control")]
    with style.context():
        # full text width and short: the appendix is one column, so the figure prints at this size
        fig, ax = plt.subplots(figsize=(style.TEXT_WIDTH, 0.23 * len(judges) + 0.75), layout="constrained")
        y0 = np.arange(len(judges))
        for k, (mname, role) in enumerate(models):
            c, mk = style.ROLE[role]
            d = s[s.model == mname].set_index("judge").reindex(judges)
            yy = y0 + (k - 1) * 0.22
            ax.errorbar(d["mean"], yy, xerr=[d["mean"] - d["min"], d["max"] - d["mean"]], fmt=mk, color=c, ms=3.5,
                        lw=0.8, label={"step": "errors per step", "proof": "errors per proof and area",
                                       "step, uniform errors": "same rate, no structure"}[mname])
        ax.axvline(base, **style.REFERENCE_LINE)
        ax.axvline(1.0, color=style.COLORS["gray_light"], lw=0.6)
        # v21: the ratio of the labels as read (dashed line) is given in the LaTeX caption, not on the panel
        ax.set_yticks(y0, [short(j) for j in judges])
        ax.set_xlabel(r"Within-proof matched ratio $\rho_{wp}$")
        ax.set_ylim(len(judges) - 0.5, -0.6)
        fig.legend(*ax.get_legend_handles_labels(), frameon=False, fontsize=8, loc="outside right upper", ncol=1)
        out = style.save(fig, stem)
        style.check(fig, PREVIEW / Path(stem).name)
        plt.close(fig)
    return out


# --------------------------------------------------------------------------- report


def _ci(c, d=2) -> str:
    if c is None or not len(c) or not np.isfinite(c[0]):
        return ""
    return f"[{c[0]:.{d}f}, {c[1]:.{d}f}]"


def report(res: dict) -> str:
    L = ["# Judge families on the gold sets", "",
         "Gold: strict benchmark problems (one MSC 2020 top-level class from the benchmark's own metadata, "
         "`data/gold/msc_gold.csv`). 95% percentile bootstraps over problems; paired differences resample the "
         "same problems. Generated by `python -m markov_lean.judge_families run`.", ""]
    for name, S in res["sets"].items():
        L += [f"## {name}: {S['n_items']} problems, {len(S['judges'])} judges, {S['level']} labels", "",
              S["note"], "", "| judge | family | accuracy [95% CI] | balanced accuracy [95% CI] | errors | near misses |",
              "|---|---|---|---|---|---|"]
        for r in S["accuracy"]:
            L.append(f"| {r['short']} | {r['family']} | {r['accuracy']:.3f} {_ci(r['accuracy_ci'], 3)} | "
                     f"{r['balanced_accuracy']:.3f} {_ci(r['balanced_ci'], 3)} | {r['errors']} | {r['near_share']:.2f} |")
        areas = sorted({r["area"] for r in S["per_area"]})
        L += ["", "True positive rate (recall) per gold area (problems in brackets):", "",
              "| judge | " + " | ".join(f"{a} ({next(r['n_gold'] for r in S['per_area'] if r['area'] == a)})" for a in areas) + " |",
              "|---|" + "---|" * len(areas)]
        pa = pd.DataFrame(S["per_area"])
        for j in S["judges"]:
            d = pa[pa.judge == j].set_index("area")
            L.append(f"| {short(j)} | " + " | ".join(f"{d.tpr[a]:.2f}" if np.isfinite(d.tpr[a]) else "" for a in areas) + " |")
        L += ["", "False positive rate per area, % (share of problems of other areas given this code):", "",
              "| judge | " + " | ".join(areas) + " |", "|---|" + "---|" * len(areas)]
        for j in S["judges"]:
            d = pa[pa.judge == j].set_index("area")
            L.append(f"| {short(j)} | " + " | ".join(f"{100 * d.fpr[a]:.1f}" for a in areas) + " |")
        ov = S["overlap"]
        L += ["", f"Errors: {ov['errors_total']} wrong answers over {ov['n_items']} problems. Fleiss' kappa of the error "
              f"indicators {ov['fleiss_kappa_errors']:.2f} {_ci(ov['fleiss_kappa_errors_ci'])}. All judges right on "
              f"{ov['all_right']:.2f} of problems (independent errors would give {ov['all_right_independent']:.2f}). "
              f"Share of all errors on problems a majority of judges miss: {ov['errors_on_majority_missed']:.2f} "
              f"{_ci(ov['errors_on_majority_missed_ci'])}.", "",
              "| pair | same family | both wrong | kappa of errors [95% CI] | lift [95% CI] | same wrong code [95% CI] |",
              "|---|---|---|---|---|---|"]
        for p in sorted(ov["pairs"], key=lambda p: -p["kappa_errors"]):
            L.append(f"| {p['a_short']}-{p['b_short']} | {'yes' if p['same_family'] else ''} | {p['both_wrong']} | "
                     f"{p['kappa_errors']:.2f} {_ci(p['kappa_errors_ci'])} | {p['lift']:.1f} {_ci(p['lift_ci'], 1)} | "
                     f"{p['same_wrong_code']:.2f} {_ci(p['same_wrong_code_ci'])} |")
        if S.get("gaps"):
            L += ["", "Claude family minus the other families, recall per area (paired):", "",
                  "| area | problems | Claude | others | difference [95% CI] |", "|---|---|---|---|---|"]
            for g in S["gaps"]:
                L.append(f"| {g['area']} {msc.short_title(g['area'], with_code=False)} | {g['n_gold']} | {g['group_tpr']:.2f} | "
                         f"{g['rest_tpr']:.2f} | {g['diff']:+.2f} {_ci(g['diff_ci'])} |")
        fl = pd.DataFrame(S["flows"])
        if len(fl):
            top = fl.groupby(["gold", "pred"]).agg(n=("n", "sum"), judges=("short", lambda s: ", ".join(sorted(set(s)))))
            top = top.sort_values("n", ascending=False).head(15).reset_index()
            L += ["", "Most common confusions, summed over judges:", "", "| gold | given | wrong answers | judges |",
                  "|---|---|---|---|"]
            for r in top.itertuples():
                L.append(f"| {r.gold} | {r.pred} | {r.n} | {r.judges} |")
        if S.get("hard"):
            L += ["", "Problems most judges miss:", "", "| problem | gold | answers | statement (start) |", "|---|---|---|---|"]
            for h in S["hard"]:
                L.append(f"| {h['id']} | {h['gold']} | {h['answers']} | `{h['statement']}` |")
        ek = S.get("error_kinds")
        if ek and len(S["judges"]) >= 4:
            L += ["", f"Kinds of error. Private: at most one other judge also wrong. Shared: a majority of judges wrong. "
                  f"Contested problems ({len(S['contested'])}): a majority of judges agree on one code that is not the gold code.", "",
                  "| judge | errors | private | shared | on contested problems |", "|---|---|---|---|---|"]
            for r in ek:
                L.append(f"| {r['short']} | {r['errors']} | {r['private']} | {r['shared']} | {r['on_contested']} |")
        fe = S.get("features")
        if fe:
            L += ["", "Error rate (mean over judges) on problems with and without a feature of the statement:", "",
                  "| feature | problems with | error with | error without | difference [95% CI] | Claude minus others, difference [95% CI] |",
                  "|---|---|---|---|---|---|"]
            for r in sorted(fe, key=lambda r: -abs(r["diff"])):
                cm = f"{r['claude_minus_others']:+.3f} {_ci(r['claude_minus_others_ci'], 3)}" if "claude_minus_others" in r else ""
                L.append(f"| {r['feature']} | {r['n_with']} | {r['err_with']:.3f} | {r['err_without']:.3f} | "
                         f"{r['diff']:+.3f} {_ci(r['diff_ci'], 3)} | {cm} |")
        if S.get("level_agreement"):
            L += ["", "Agreement of each judge's statement label with its own goal label (step 0): " +
                  ", ".join(f"{short(j)} {v:.3f}" for j, v in S["level_agreement"].items()) + "."]
        L.append("")
    if res.get("confidence"):
        L += ["## Stated confidence", "", "| judge | problems | AUROC right vs wrong | mean confidence right | wrong |",
              "|---|---|---|---|---|"]
        for r in res["confidence"]:
            L.append(f"| {r['short']} | {r['n']} | {r['auroc']:.2f} | {r['conf_right']:.2f} | {r['conf_wrong']:.2f} |")
        L.append("")
    ex = res.get("expert")
    if ex:
        L += ["## Expert step labels (sure items)", "", "| judge | family | steps | agreement [95% CI] |", "|---|---|---|---|"]
        for j, r in ex["judges"].items():
            L.append(f"| {r['short']} | {r['family']} | {r['n']} | {r['agreement']:.3f} {_ci(r['agreement_ci'], 3)} |")
        L += ["", "The expert items were drawn from steps where Haiku and Sonnet gave the same code, so the two Claude "
              "judges tie here by construction; the other families' labels of these steps come from judge-families.yml."]
        if ex.get("common"):
            L += ["", f"On the {ex['common']['n']} sure steps every judge above labelled:", ""]
            for j, r in ex["common"]["judges"].items():
                L.append(f"- {r['short']}: {r['agreement']:.3f} {_ci(r['agreement_ci'], 3)}")
        L.append("")
    sim = res.get("switch_sim")
    if sim:
        L += ["## What each judge's errors do to the within-proof matched ratio", "",
              f"Pilot Claude consensus labels as read: rho_wp {sim['base']:.3f} {_ci(sim['base_ci'], 3)} (all-three-measures cells).",
              "Each row corrupts them with the judge's gold confusion matrix (mean and range over draws).", "",
              "| judge | error rate | errors per step | errors per proof and area | same rate, no structure |", "|---|---|---|---|---|"]
        for r in sim["rows"]:
            L.append(f"| {r['short']} | {r['error_rate']:.3f} | {r['step']} | {r['proof']} | {r['uniform']} |")
        L.append("")
    L.append(f"Total time {res.get('seconds', 0):.0f} s.")
    return "\n".join(L) + "\n"


# --------------------------------------------------------------------------- run


def analyse_set(name: str, lab: pd.DataFrame, gold: pd.DataFrame, feats: pd.DataFrame, judges: list[str], items: set,
                level: str, n_boot: int, seed: int, note: str, *, hard: int = 8, model: bool = True) -> dict:
    items = sorted(items)
    preds = wide_predictions(lab, level, judges, set(items)).reindex(index=items, columns=judges)
    golds = gold.set_index("id").msc.loc[items].to_numpy(object)
    W = boot_weights(len(items), n_boot, seed)
    acc = accuracy_table(golds, preds, W)
    pa = per_area(golds, preds, W)
    ov = error_overlap(golds, preds, W)
    flows = confusion_flows(golds, preds)
    claude = [j for j in judges if family(j) == "Claude"]
    others = [j for j in judges if family(j) != "Claude"]
    gaps = area_gaps(golds, preds, W, claude, others) if claude and others else pd.DataFrame()
    E = (preds.fillna("").to_numpy(object) != golds[:, None])
    order = np.argsort(-E.sum(1), kind="stable")[:hard]
    st = gold.set_index("id").statement.fillna("")
    hard_rows = [{"id": items[i], "gold": golds[i], "n_wrong": int(E[i].sum()),
                  "answers": ", ".join(f"{short(j)} {preds.iloc[i][j]}" for j in judges if preds.iloc[i][j] != golds[i]),
                  "statement": re.sub(r"\s+", " ", st.loc[items[i]])[:110].replace("|", "\\|").replace("`", "'")}
                 for i in order if E[i].sum() >= max(2, len(judges) // 2)]
    fe = feature_effects(golds, preds, feats, items, W, claude if claude and others else None) if model else pd.DataFrame()
    kinds, contested = error_kinds(golds, preds)
    return {"level": level, "n_items": len(items), "judges": judges, "note": note,
            "accuracy": acc.to_dict("records"), "per_area": pa.to_dict("records"), "overlap": ov,
            "flows": flows.to_dict("records"), "gaps": gaps.to_dict("records"), "hard": hard_rows,
            "features": fe.to_dict("records"), "error_kinds": kinds.to_dict("records"), "contested": contested,
            "_preds": preds, "_golds": golds}


def run(gold_labels: Sequence[str], gold_csv: str = G.DEFAULT_GOLD if hasattr(G, "DEFAULT_GOLD") else "data/gold/msc_gold.csv",
        out: str = DEFAULT_OUT, figures: str | None = DEFAULT_FIGURES, *, expert_items: str = DEFAULT_EXPERT,
        expert_labels: Sequence[str] = (), pilot_labels: str = "data/pilot3/judge_labels.parquet",
        pilot_steps: str = "data/pilot3/sample_steps.parquet", n_boot: int = 2000, seed: int = 0, sim_reps: int = 10,
        min_items: int = 100, exclude: Sequence[str] = ("ollama/qwen2.5:7b-instruct",), log=print) -> dict:
    t0 = time.time()
    outp = Path(out)
    outp.mkdir(parents=True, exist_ok=True)
    gold = G.read_gold(gold_csv)
    strict_ids = set(gold.id[gold.status == "strict"])
    feats = problem_features(gold)
    lab = read_gold_labels(gold_labels)
    lab = lab[~lab.judge.isin(set(exclude))]
    cover = (lab[(lab.level == "statement") & lab.proof_id.isin(strict_ids) & lab.pred.notna()]
             .groupby("judge").proof_id.nunique())
    log("strict problems labelled per judge: " + ", ".join(f"{short(j)} {n}" for j, n in cover.items()))
    res: dict = {"inputs": {"gold_labels": list(map(str, gold_labels)), "gold_csv": str(gold_csv), "n_boot": n_boot,
                            "seed": seed, "coverage": {j: int(n) for j, n in cover.items()}}, "sets": {}}

    # A: the largest set every judge with enough coverage labelled (judges with less coverage are dropped
    #    until the shared set reaches min_items; then B: Claude's whole strict set)
    judges = judge_order([j for j, n in cover.items() if n >= min_items])
    while True:
        items = shared_items(lab, judges, strict_ids)
        if len(items) >= min_items or len(judges) <= 2:
            break
        judges = judges[:-1]
    sets = [("shared", judges, items, "statement",
             "Every compared judge labelled these problems; the main comparison.")]
    big = judge_order([j for j, n in cover.items() if n >= 0.9 * len(strict_ids)])
    if len(big) >= 2 and len(shared_items(lab, big, strict_ids)) > len(items):
        sets.append(("all strict", big, shared_items(lab, big, strict_ids), "statement",
                     "All strict problems, the judges that labelled (almost) all of them."))
    for k, (name, js, its, level, note) in enumerate(sets):
        log(f"set {name}: {len(its)} problems, judges {', '.join(short(j) for j in js)}")
        res["sets"][name] = analyse_set(name, lab, gold, feats, js, its, level, n_boot, seed + k, note,
                                        model=level == "statement")
    S0 = res["sets"]["shared"]
    st_ = lab[lab.level == "statement"].set_index(["judge", "proof_id"]).pred
    go_ = lab[lab.level == "goal"].set_index(["judge", "proof_id"]).pred
    both = st_.to_frame("s").join(go_.rename("g"), how="inner")
    S0["level_agreement"] = {j: float((d.s == d.g).mean()) for j, d in both.groupby(level=0) if j in S0["judges"]}
    conf = confidence_auc(lab, gold.set_index("id").msc.loc[sorted(strict_ids)], "statement")
    res["confidence"] = conf[conf.judge.isin(S0["judges"])].to_dict("records") if len(conf) else []

    # expert step labels
    ex_paths = [p for p in expert_labels if Path(p).exists()]
    if Path(pilot_labels).exists():
        ex_paths = [pilot_labels, *ex_paths]
    res["expert"] = expert_steps(expert_items, ex_paths, seed, n_boot) if ex_paths else None

    # switch-ratio simulation from the shared set's confusion matrices
    cms = confusion_matrices(S0["_golds"], S0["_preds"])
    sim = switch_sim(cms, pilot_labels, pilot_steps, reps=sim_reps, seed=seed, log=log) if sim_reps else None
    if sim is not None:
        sim.to_csv(outp / "switch_sim.csv", index=False)
        b = sim[sim.model == "none"].iloc[0]
        rows = []
        for j in S0["judges"]:
            d = sim[sim.judge == j]
            if d.empty:
                continue
            def f(m, d=d):
                s = d[d.model == m].ratio_wp
                return f"{s.mean():.3f} [{s.min():.3f}, {s.max():.3f}]"
            rows.append({"judge": j, "short": short(j), "error_rate": float(d.error_rate.iloc[0]), "step": f("step"),
                         "proof": f("proof"), "uniform": f("step, uniform errors")})
        res["switch_sim"] = {"base": float(b.ratio_wp), "base_ci": b.ratio_wp_ci, "rows": rows}

    # tables
    for name, S in res["sets"].items():
        tag = re.sub(r"[^a-z0-9]+", "_", name).strip("_")
        pd.DataFrame(S["accuracy"]).to_csv(outp / f"accuracy_{tag}.csv", index=False)
        pd.DataFrame(S["per_area"]).to_csv(outp / f"per_area_{tag}.csv", index=False)
        pd.DataFrame(S["overlap"]["pairs"]).to_csv(outp / f"error_pairs_{tag}.csv", index=False)
        pd.DataFrame(S["flows"]).to_csv(outp / f"confusions_{tag}.csv", index=False)
        S["_preds"].assign(gold=S["_golds"]).to_csv(outp / f"predictions_{tag}.csv")
    if figures is not None:
        global PREVIEW
        PREVIEW = outp / "preview"
        figp = Path(figures)
        pa = pd.DataFrame(S0["per_area"])
        figure_areas(pa, pd.DataFrame(S0["accuracy"]), S0["judges"], figp / "judge_families_areas", S0["n_items"])
        figure_errors(S0["overlap"], pd.DataFrame(S0["gaps"]), figp / "judge_families_errors")
        if sim is not None:
            figure_switch(sim, figp / "judge_families_switch", S0["judges"])
    res["seconds"] = time.time() - t0
    for S in res["sets"].values():
        S.pop("_preds", None)
        S.pop("_golds", None)
    (outp / "summary.json").write_text(json.dumps(res, indent=1, default=lambda o: o.tolist() if hasattr(o, "tolist") else str(o)))
    (outp / "REPORT.md").write_text(report(res))
    log(f"wrote {outp}/REPORT.md")
    return res


# --------------------------------------------------------------------------- steps tables for the NVIDIA run


def build_steps(gold_steps: str, gold_csv: str, done_steps: str | None, expert_items: str, pilot_steps: str,
                out_dir: str = "data/judge_families") -> list[Path]:
    """The step tables `judge-families.yml` labels: strict gold problems (all, and those not yet labelled by the
    earlier NVIDIA run) and every step of the pilot proofs that hold expert-labelled steps."""
    o = Path(out_dir)
    o.mkdir(parents=True, exist_ok=True)
    gold = G.read_gold(gold_csv)
    strict = set(gold.id[gold.status == "strict"])
    a = pd.read_parquet(gold_steps)
    sa = a[a.proof_id.isin(strict)]
    paths = [o / "gold_strict_steps.parquet"]
    sa.to_parquet(paths[0], index=False)
    if done_steps:
        done = set(pd.read_parquet(done_steps).proof_id)
        paths.append(o / "gold_strict_rest_steps.parquet")
        sa[~sa.proof_id.isin(done)].to_parquet(paths[-1], index=False)
    e = pd.read_csv(expert_items, dtype=str)
    s = pd.read_parquet(pilot_steps)
    s["proof_id"] = s.proof_id.astype(str)
    paths.append(o / "expert_steps.parquet")
    s[s.proof_id.isin(set(e.proof_id))].sort_values(["proof_id", "step"]).to_parquet(paths[-1], index=False)
    return paths


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.judge_families", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="the analysis, report and figures (no API call)")
    r.add_argument("--gold-labels", nargs="+", default=["results/gold", "results/judge_families"],
                   help="labels files or folders (searched for labels.parquet)")
    r.add_argument("--gold-csv", default="data/gold/msc_gold.csv")
    r.add_argument("--out", default=DEFAULT_OUT)
    r.add_argument("--figures", default=DEFAULT_FIGURES, help="figure folder ('' to skip)")
    r.add_argument("--expert-items", default=DEFAULT_EXPERT)
    r.add_argument("--expert-labels", nargs="*", default=["results/judge_families/expert"],
                   help="judge labels of the expert proofs (files or folders)")
    r.add_argument("--pilot-labels", default="data/pilot3/judge_labels.parquet")
    r.add_argument("--pilot-steps", default="data/pilot3/sample_steps.parquet")
    r.add_argument("--n-boot", type=int, default=2000)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--sim-reps", type=int, default=10, help="corruption draws per judge and model (0 = skip)")
    r.add_argument("--min-items", type=int, default=100)
    s = sub.add_parser("steps", help="write the step tables for judge-families.yml")
    s.add_argument("--gold-steps", default="results/gold/steps_all.parquet")
    s.add_argument("--gold-csv", default="data/gold/msc_gold.csv")
    s.add_argument("--done-steps", default="results/gold/steps_strict25.parquet")
    s.add_argument("--expert-items", default=DEFAULT_EXPERT)
    s.add_argument("--pilot-steps", default="data/pilot3/sample_steps.parquet")
    s.add_argument("--out-dir", default="data/judge_families")
    d = sub.add_parser("redraw", help="redraw the three figures from <out>/summary.json and switch_sim.csv")
    d.add_argument("--out", default=DEFAULT_OUT)
    d.add_argument("--figures", default=DEFAULT_FIGURES)
    a = ap.parse_args(argv)
    if a.cmd == "redraw":
        global PREVIEW
        PREVIEW = Path(a.out) / "preview"
        S0 = json.loads((Path(a.out) / "summary.json").read_text())["sets"]["shared"]
        judges = S0["judges"]
        figp = Path(a.figures)
        for p in figure_areas(pd.DataFrame(S0["per_area"]), pd.DataFrame(S0["accuracy"]), judges,
                              figp / "judge_families_areas", S0["n_items"]):
            print(p)
        for p in figure_errors(S0["overlap"], pd.DataFrame(S0["gaps"]), figp / "judge_families_errors"):
            print(p)
        for p in figure_switch(pd.read_csv(Path(a.out) / "switch_sim.csv"), Path(a.figures) / "judge_families_switch",
                               judges):
            print(p)
        return 0
    if a.cmd == "steps":
        for p in build_steps(a.gold_steps, a.gold_csv, a.done_steps, a.expert_items, a.pilot_steps, a.out_dir):
            print(p)
        return 0
    run(a.gold_labels, a.gold_csv, a.out, a.figures or None, expert_items=a.expert_items,
        expert_labels=a.expert_labels, pilot_labels=a.pilot_labels, pilot_steps=a.pilot_steps, n_boot=a.n_boot,
        seed=a.seed, sim_reps=a.sim_reps, min_items=a.min_items)
    return 0


if __name__ == "__main__":
    sys.exit(main())
