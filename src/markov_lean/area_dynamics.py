"""Area dynamics on the existing consensus labels: detours, dwell, memory, direction, and next-area prediction.

    python -m markov_lean.area_dynamics --labels data/pilot3/judge_labels.parquet \\
        --steps data/pilot3/sample_steps.parquet --out results/robustness/area_dynamics

No API call; about 5 minutes on a 4-vCPU cloud machine (``--no-text`` skips the goal-text models, under a
minute). Every analysis uses the sequence of consensus-labelled steps of each proof (steps where the two
Claude judges agree, in step order), the same sequences as the paper's switch statistics.

1. **Detours and lasting moves.** Each switch from area A to area B is a *detour* when the proof comes back
   to A later and a *lasting move* when it never does; an *immediate return* is A, B, A. Shares are compared
   with a shuffle of each proof's own areas (20 shuffles), and per area pair.
2. **Dwell and return hazards.** The probability of leaving an area after d labelled steps in it, against
   the shuffle; and, taking a proof's first area as its home, the probability of returning home after d
   steps away. A falling return hazard means that a proof that has stayed away is less and less likely to
   come back: the excursion has become a move.
3. **Memory (Chapman-Kolmogorov).** The share of lag-k pairs in the same area against the k-th power of the
   pooled first-order area chain. A first-order chain that fits predicts the observed share; a share well
   above it means the sequence remembers more than its current area (a proof-level home area).
4. **Direction.** For each area pair, moves A to B against B to A (two-sided binomial test,
   Benjamini-Hochberg over pairs with 50 or more moves).
5. **Tactics at switches.** Which tactics (first word) carry the move from a step to the next, as weighted
   log-odds with an informative Dirichlet prior (Monroe et al., 2008); positive z means switch-prone.
6. **Next-area prediction** (offline, five folds grouped by Mathlib file). Log loss of the next area, area
   under the ROC curve (AUROC) for "the next step switches", and, given a switch, top-1 and top-3 accuracy
   of the destination among the other areas, split into returns to an area already seen in the proof and
   moves to a new one. Models: marginal; first-order chain; second-order chain; first-order chain within
   the Mathlib folder; first-order chain with dwell; a return-home boost; and a logistic regression on the
   goal's text (TF-IDF over identifiers) with the current and home areas.
7. **Robustness.** Sections 1 to 3 again with steps where both judges report confidence 0.7 or more, and
   with each judge alone.

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``pairs.csv``, ``tactics.csv``, ``prediction.csv``.
"""
from __future__ import annotations

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

KEY = ["proof_id", "step"]


# ----------------------------------------------------------------------------- data

def consensus_areas(labels: pd.DataFrame, judge: str | None = None, min_confidence: float = 0.0) -> pd.DataFrame:
    from .bridges import judge_areas

    areas, _ = judge_areas(labels, judge=judge, min_confidence=min_confidence)
    return areas.sort_values(KEY).reset_index(drop=True)


def sequences(areas: pd.DataFrame) -> list[list[str]]:
    s = areas.sort_values(KEY).groupby("proof_id", sort=True)["area"].apply(list)
    return [list(x) for x in s if len(x) >= 2]


def transitions(areas: pd.DataFrame, steps: pd.DataFrame) -> pd.DataFrame:
    """One row per pair of consecutive labelled steps, with prefix features known before the move."""
    cols = [c for c in ("proof_id", "step", "file_path", "tactic", "state_before") if c in steps.columns]
    a = areas.merge(steps[cols].drop_duplicates(KEY), on=KEY, how="left").sort_values(KEY)
    rows = []
    for pid, g in a.groupby("proof_id", sort=True):
        ar = g["area"].tolist()
        if len(ar) < 2:
            continue
        goals = g["state_before"].fillna("").tolist() if "state_before" in g else [""] * len(ar)
        tacs = g["tactic"].fillna("").tolist() if "tactic" in g else [""] * len(ar)
        fp = str(g["file_path"].iloc[0]) if "file_path" in g else ""
        folder = fp.split("/")[1] if fp.count("/") >= 1 else "?"
        seen: Counter = Counter()
        dwell = 0
        for i in range(len(ar) - 1):
            dwell = dwell + 1 if i > 0 and ar[i] == ar[i - 1] else 1
            seen[ar[i]] += 1
            rows.append(dict(proof_id=pid, i=i, cur=ar[i], prev=ar[i - 1] if i > 0 else "START", dwell=dwell,
                             nxt=ar[i + 1], file=fp, folder=folder, goal=goals[i],
                             tac=(tacs[i].split() or [""])[0], home=seen.most_common(1)[0][0],
                             is_return=ar[i + 1] in seen))
    t = pd.DataFrame(rows)
    if not t.empty:
        t["sw"] = (t["cur"] != t["nxt"]).astype(int)
    return t


# ----------------------------------------------------------------------------- 1. detours

def detour_counts(seqs: list[list[str]]) -> Counter:
    c: Counter = Counter()
    for s in seqs:
        for i in range(len(s) - 1):
            if s[i] != s[i + 1]:
                c["switches"] += 1
                rest = s[i + 1:]
                if s[i] in rest:
                    c["detour"] += 1
                    c["immediate_return" if rest.index(s[i]) == 1 else "later_return"] += 1
                else:
                    c["lasting_move"] += 1
    return c


def _shares(c: Counter) -> dict:
    n = max(c["switches"], 1)
    return {k: c[k] / n for k in ("detour", "immediate_return", "later_return", "lasting_move")}


def detours(seqs: list[list[str]], n_shuffle: int = 20, n_boot: int = 500, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    per = [detour_counts([s]) for s in seqs]
    obs = sum(per, Counter())
    null = [_shares(detour_counts([list(rng.permutation(s)) for s in seqs])) for _ in range(n_shuffle)]
    # bootstrap over proofs for the observed shares
    keys = ("switches", "detour", "immediate_return", "lasting_move")
    mat = np.array([[p[k] for k in keys] for p in per], dtype=float)
    boot = []
    for _ in range(n_boot):
        m = mat[rng.integers(0, len(mat), len(mat))].sum(0)
        boot.append(m[1:] / max(m[0], 1))
    lo, hi = np.percentile(boot, [2.5, 97.5], axis=0)
    out = {"switches": int(obs["switches"]), "observed": _shares(obs),
           "ci95": {k: [float(a), float(b)] for k, a, b in zip(keys[1:], lo, hi)},
           "shuffle": {k: float(np.mean([n[k] for n in null])) for k in null[0]}}
    sw = [s for s in seqs if len(set(s)) > 1]
    out["switching_proofs"] = len(sw)
    out["switching_proofs_end_elsewhere"] = float(np.mean([s[0] != s[-1] for s in sw])) if sw else float("nan")
    return out


def pair_table(seqs: list[list[str]], min_moves: int = 50) -> pd.DataFrame:
    from scipy.stats import binomtest

    from .msc import short_title

    c: dict = defaultdict(Counter)
    for s in seqs:
        for i in range(len(s) - 1):
            a, b = s[i], s[i + 1]
            if a == b:
                continue
            rest = s[i + 1:]
            c[(a, b)]["moves"] += 1
            c[(a, b)]["detours"] += a in rest
            c[(a, b)]["immediate_returns"] += len(rest) > 1 and rest[1] == a
            c[(a, b)]["proof_ends_in_dst"] += s[-1] == b
    t = pd.DataFrame([dict(src=k[0], dst=k[1], **v) for k, v in c.items()])
    if t.empty:
        return t
    back = t.set_index(["src", "dst"])["moves"]
    t["reverse_moves"] = [int(back.get((b, a), 0)) for a, b in zip(t["src"], t["dst"])]
    t["detour_share"] = t["detours"] / t["moves"]
    t["net_share"] = t["moves"] / (t["moves"] + t["reverse_moves"])
    t["p_direction"] = [binomtest(int(n), int(n + r), 0.5).pvalue for n, r in zip(t["moves"], t["reverse_moves"])]
    big = (t["moves"] + t["reverse_moves"]) >= min_moves
    t["q_direction"] = np.nan
    t.loc[big, "q_direction"] = _bh(t.loc[big, "p_direction"].to_numpy())
    t["pair"] = [f"{short_title(a, False)} -> {short_title(b, False)}" for a, b in zip(t["src"], t["dst"])]
    return t.sort_values("moves", ascending=False).reset_index(drop=True)


def _bh(p: np.ndarray) -> np.ndarray:
    n = len(p)
    if n == 0:
        return p
    order = np.argsort(p)
    q = p[order] * n / np.arange(1, n + 1)
    q = np.minimum.accumulate(q[::-1])[::-1]
    out = np.empty(n)
    out[order] = np.minimum(q, 1.0)
    return out


# ----------------------------------------------------------------------------- 2. hazards

def dwell_hazard(seqs: list[list[str]], max_d: int = 10) -> list[float]:
    """P(next step leaves the area | d labelled steps in it so far); runs at the proof end are censored."""
    at, ev = np.zeros(max_d + 1), np.zeros(max_d + 1)
    for s in seqs:
        n, i = len(s), 0
        while i < n:
            j = i
            while j + 1 < n and s[j + 1] == s[i]:
                j += 1
            length = j - i + 1
            for d in range(1, min(length, max_d) + 1):
                if i + d < n:
                    at[d] += 1
            if j < n - 1 and length <= max_d:
                ev[length] += 1
            i = j + 1
    return (ev[1:] / np.maximum(at[1:], 1)).tolist()


def return_hazard(seqs: list[list[str]], max_d: int = 5) -> dict:
    """Home = the proof's first area. P(next step is home | d steps away so far), d capped at max_d."""
    at, ev = Counter(), Counter()
    for s in seqs:
        home, d = s[0], 0
        for i in range(1, len(s)):
            if s[i - 1] != home:
                d += 1
                k = min(d, max_d)
                at[k] += 1
                ev[k] += s[i] == home
            else:
                d = 0
    return {str(k): {"p": ev[k] / at[k], "n": int(at[k])} for k in sorted(at)}


# ----------------------------------------------------------------------------- 3. memory

def chapman_kolmogorov(seqs: list[list[str]], lags=(2, 3, 4, 6), pseudo: float = 0.1) -> list[dict]:
    areas = sorted({a for s in seqs for a in s})
    ix = {a: i for i, a in enumerate(areas)}
    k = len(areas)

    def counts(lag: int) -> np.ndarray:
        m = np.zeros((k, k))
        for s in seqs:
            for i in range(len(s) - lag):
                m[ix[s[i]], ix[s[i + lag]]] += 1
        return m

    c1 = counts(1)
    p = (c1 + pseudo) / (c1 + pseudo).sum(1, keepdims=True)
    out = []
    for lag in lags:
        ck = counts(lag)
        tot = ck.sum()
        if tot == 0:
            continue
        w = ck.sum(1) / tot
        out.append({"lag": lag, "pairs": int(tot), "same_area_observed": float(np.trace(ck) / tot),
                    "same_area_first_order_chain": float((np.diag(np.linalg.matrix_power(p, lag)) * w).sum())})
    return out


# ----------------------------------------------------------------------------- 5. tactics

def tactic_table(t: pd.DataFrame, min_count: int = 50, prior_strength: float = 500.0) -> pd.DataFrame:
    c = t.groupby(["tac", "sw"]).size().unstack(fill_value=0).reindex(columns=[0, 1], fill_value=0)
    c.columns = ["stays", "switches"]
    c = c[c.sum(axis=1) >= min_count]
    if c.empty:
        return c
    a = c.sum(axis=1) / c.to_numpy().sum() * prior_strength
    a0 = a.sum()
    ys, yn = c["switches"], c["stays"]
    ns, nn = ys.sum(), yn.sum()
    delta = np.log((ys + a) / (ns + a0 - ys - a)) - np.log((yn + a) / (nn + a0 - yn - a))
    c["switch_rate"] = ys / (ys + yn)
    c["z"] = delta / np.sqrt(1 / (ys + a) + 1 / (yn + a))
    return c.sort_values("z", ascending=False).reset_index()


# ----------------------------------------------------------------------------- 6. prediction

def predict(t: pd.DataFrame, folds: int = 5, text: bool = True, alpha: float = 0.5) -> pd.DataFrame:
    from sklearn.metrics import roc_auc_score
    from sklearn.model_selection import GroupKFold

    areas = sorted(set(t["cur"]) | set(t["nxt"]))
    ix = {a: i for i, a in enumerate(areas)}
    k = len(areas)
    rec: dict = defaultdict(list)

    for tr, te in GroupKFold(folds).split(t, groups=t["file"]):
        a, b = t.iloc[tr], t.iloc[te]
        ci, yi = b["cur"].map(ix).to_numpy(), b["nxt"].map(ix).to_numpy()
        n = len(b)
        marg = np.bincount(a["nxt"].map(ix), minlength=k) + alpha
        marg = marg / marg.sum()
        c1 = np.full((k, k), alpha)
        np.add.at(c1, (a["cur"].map(ix), a["nxt"].map(ix)), 1)
        p1 = c1 / c1.sum(1, keepdims=True)

        def backoff(keys_tr, keys_te, lam: float = 5.0) -> np.ndarray:
            cc: dict = defaultdict(lambda: np.zeros(k))
            for key, nxt in zip(keys_tr, a["nxt"].map(ix)):
                cc[key][nxt] += 1
            out = np.empty((n, k))
            for r, (key, cur) in enumerate(zip(keys_te, ci)):
                v = cc.get(key)
                out[r] = p1[cur] if v is None else (v + lam * p1[cur]) / (v.sum() + lam)
            return out

        p2 = backoff(list(zip(a["prev"], a["cur"])), list(zip(b["prev"], b["cur"])))
        pf = backoff(list(zip(a["folder"], a["cur"])), list(zip(b["folder"], b["cur"])))
        # dwell: P(switch | cur, dwell) times the switch-destination row
        sd: dict = defaultdict(lambda: np.zeros(2))
        for cur, d, s in zip(a["cur"], a["dwell"], a["sw"]):
            sd[(cur, min(d, 6))][s] += 1
        dmat = np.full((k, k), alpha)
        sa = a[a["sw"] == 1]
        np.add.at(dmat, (sa["cur"].map(ix), sa["nxt"].map(ix)), 1)
        np.fill_diagonal(dmat, 0)
        pdest = dmat / dmat.sum(1, keepdims=True)
        pdw = np.empty((n, k))
        for r, (cur, d) in enumerate(zip(b["cur"], b["dwell"])):
            v, base = sd.get((cur, min(d, 6)), np.zeros(2)), 1 - p1[ix[cur], ix[cur]]
            ps = (v[1] + 10 * base) / (v.sum() + 10)
            pdw[r] = ps * pdest[ix[cur]]
            pdw[r, ix[cur]] = 1 - ps
        home = p1[ci].copy()
        hi = b["home"].map(ix).to_numpy()
        boost = (b["home"] != b["cur"]).to_numpy()
        home[np.arange(n)[boost], hi[boost]] += 3 * home[boost].max(1)
        models = {"marginal": np.tile(marg, (n, 1)), "first-order chain": p1[ci], "second-order chain": p2,
                  "first-order chain within folder": pf, "first-order chain with dwell": pdw,
                  "first-order chain, return-home boost": home}
        if text:
            models.update(_text_models(a, b, ix, k))
        sw = b["sw"].to_numpy() == 1
        ret = b["is_return"].to_numpy()
        for name, p in models.items():
            if p is None:
                continue
            row = {"model": name}
            if "destination only" not in name:
                q = p / p.sum(1, keepdims=True)
                row["log_loss_next_area"] = float(-np.log(np.clip(q[np.arange(n), yi], 1e-12, None)).mean())
                if name != "marginal":
                    row["switch_auroc"] = float(roc_auc_score(sw, 1 - q[np.arange(n), ci]))
            d = p[sw].astype(float).copy()
            d[np.arange(sw.sum()), ci[sw]] = -np.inf
            rank = (d > d[np.arange(sw.sum()), yi[sw]][:, None]).sum(1)
            r_ret, r_new = rank[ret[sw]], rank[~ret[sw]]
            row.update(dest_top1=float((rank < 1).mean()), dest_top3=float((rank < 3).mean()),
                       dest_top3_return=float((r_ret < 3).mean()), dest_top1_new_area=float((r_new < 1).mean()),
                       dest_top3_new_area=float((r_new < 3).mean()))
            rec[name].append(row)
        if text:
            rec["goal text, area and dwell (switch only)"].append(
                {"model": "goal text, area and dwell (switch only)", "switch_auroc": _text_switch_auc(a, b, ix, k)})
    out = []
    for name, rows in rec.items():
        df = pd.DataFrame(rows).drop(columns="model")
        out.append({"model": name, **df.mean(numeric_only=True).to_dict()})
    return pd.DataFrame(out)


def _tfidf():
    from sklearn.feature_extraction.text import TfidfVectorizer

    return TfidfVectorizer(token_pattern=r"[A-Za-z_][A-Za-z0-9_.']+", min_df=3, max_features=50000, sublinear_tf=True)


def _onehot(s: pd.Series, ix: dict, k: int):
    from scipy.sparse import csr_matrix

    return csr_matrix(np.eye(k)[s.map(ix).to_numpy()])


def _text_models(a: pd.DataFrame, b: pd.DataFrame, ix: dict, k: int) -> dict:
    """Destination given a switch, from the goal's text with the current and home areas (rows: all of b)."""
    from scipy.sparse import hstack
    from sklearn.linear_model import LogisticRegression

    sa = a[a["sw"] == 1]
    vec = _tfidf()
    xa = hstack([vec.fit_transform(sa["goal"]), _onehot(sa["cur"], ix, k) * 3, _onehot(sa["home"], ix, k) * 3]).tocsr()
    xb = hstack([vec.transform(b["goal"]), _onehot(b["cur"], ix, k) * 3, _onehot(b["home"], ix, k) * 3]).tocsr()
    lr = LogisticRegression(max_iter=3000, C=2.0).fit(xa, sa["nxt"].map(ix))
    p = np.full((len(b), k), -1.0)
    p[:, lr.classes_] = lr.predict_proba(xb)
    return {"goal text, current and home area (destination only)": p}


def _text_switch_auc(a: pd.DataFrame, b: pd.DataFrame, ix: dict, k: int) -> float:
    from scipy.sparse import csr_matrix, hstack
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score

    vec = _tfidf()

    def dw(x):
        return csr_matrix(np.eye(7)[x["dwell"].clip(upper=6).to_numpy()])

    xa = hstack([vec.fit_transform(a["goal"]), _onehot(a["cur"], ix, k) * 3, dw(a)]).tocsr()
    xb = hstack([vec.transform(b["goal"]), _onehot(b["cur"], ix, k) * 3, dw(b)]).tocsr()
    lr = LogisticRegression(max_iter=2000, C=2.0).fit(xa, a["sw"])
    return float(roc_auc_score(b["sw"], lr.predict_proba(xb)[:, 1]))


# ----------------------------------------------------------------------------- report

def _pct(x: float) -> str:
    return f"{100 * x:.1f}%"


def render(summary: dict, pairs: pd.DataFrame, tactics: pd.DataFrame, pred: pd.DataFrame) -> str:
    d = summary["detours"]
    L = ["# Area dynamics on the consensus labels", "",
         f"Inputs: {summary['inputs']}. {summary['data']['proofs']} proofs with 2+ consensus-labelled steps, "
         f"{summary['data']['moves']} moves between consecutive labelled steps. No API call.", "",
         "## 1. Detours and lasting moves", "",
         "| | observed [95% CI over proofs] | shuffle of each proof's areas |", "|---|---|---|"]
    for key in ("detour", "immediate_return", "later_return", "lasting_move"):
        ci = d["ci95"].get(key)
        cis = f" [{_pct(ci[0])}, {_pct(ci[1])}]" if ci else ""
        L.append(f"| {key.replace('_', ' ')} | {_pct(d['observed'][key])}{cis} | {_pct(d['shuffle'][key])} |")
    L += ["", f"{d['switches']} switches. Of the {d['switching_proofs']} proofs that switch, "
          f"{_pct(d['switching_proofs_end_elsewhere'])} end in a different area from the one they start in.", "",
          "## 2. Dwell and return hazards", "",
          "Leaving an area after d labelled steps in it (runs at the proof end censored):", "",
          "| d | observed | shuffle |", "|---|---|---|"]
    for i, (o, s) in enumerate(zip(summary["dwell_hazard"]["observed"], summary["dwell_hazard"]["shuffle"]), 1):
        L.append(f"| {i} | {o:.3f} | {s:.3f} |")
    L += ["", "Returning to the proof's first area after d labelled steps away (5 = 5 or more):", "",
          "| d | P(return next) | at risk |", "|---|---|---|"]
    for k, v in summary["return_hazard"].items():
        L.append(f"| {k} | {v['p']:.3f} | {v['n']} |")
    L += ["", "## 3. Memory: Chapman-Kolmogorov test of a first-order area chain", "",
          "| lag | same area, observed | predicted by the first-order chain |", "|---|---|---|"]
    for r in summary["chapman_kolmogorov"]:
        L.append(f"| {r['lag']} | {r['same_area_observed']:.3f} | {r['same_area_first_order_chain']:.3f} |")
    L += ["", "## 4. Direction (pairs with 50+ moves either way, BH q < 0.05)", "",
          "| move | moves | reverse | detour share | q |", "|---|---|---|---|---|"]
    sig = pairs[(pairs["q_direction"] < 0.05) & (pairs["net_share"] > 0.5)].head(15)
    for r in sig.itertuples():
        L.append(f"| {r.pair} | {r.moves} | {r.reverse_moves} | {_pct(r.detour_share)} | {r.q_direction:.2g} |")
    L += ["", "Top pairs by moves:", "", "| move | moves | reverse | detour share | ends in destination |",
          "|---|---|---|---|---|"]
    for r in pairs.head(12).itertuples():
        L.append(f"| {r.pair} | {r.moves} | {r.reverse_moves} | {_pct(r.detour_share)} | "
                 f"{_pct(r.proof_ends_in_dst / r.moves)} |")
    L += ["", "## 5. Tactics at switches (log-odds z; base switch rate "
          f"{_pct(summary['data']['switch_rate'])})", "", "| tactic | moves | switch rate | z |", "|---|---|---|---|"]
    show = pd.concat([tactics.head(12), tactics.tail(8)]) if len(tactics) > 20 else tactics
    for r in show.itertuples():
        L.append(f"| `{r.tac}` | {r.stays + r.switches} | {_pct(r.switch_rate)} | {r.z:+.1f} |")
    L += ["", "## 6. Next-area prediction (5 folds grouped by Mathlib file)", "",
          "| model | log loss | switch AUROC | dest. top-1 | dest. top-3 | top-3, returns | top-1, new area | top-3, new area |",
          "|---|---|---|---|---|---|---|---|"]

    def f(x):
        return "" if pd.isna(x) else f"{x:.3f}"

    for r in pred.to_dict("records"):
        L.append(f"| {r['model']} | {f(r.get('log_loss_next_area'))} | {f(r.get('switch_auroc'))} | "
                 f"{f(r.get('dest_top1'))} | {f(r.get('dest_top3'))} | {f(r.get('dest_top3_return'))} | "
                 f"{f(r.get('dest_top1_new_area'))} | {f(r.get('dest_top3_new_area'))} |")
    L += ["", f"Switch destinations: {_pct(summary['data']['dest_return_share'])} go to an area already seen in "
          "the proof. Destination accuracy ranks the true area among the other areas.", "",
          "## 7. Robustness", "", "| labels | proofs | switches | detour share | CK lag 6 observed | CK lag 6 chain |"
          " return hazard d=1 | d=5+ |", "|---|---|---|---|---|---|---|---|"]
    for name, r in summary["robustness"].items():
        ck = {x["lag"]: x for x in r["chapman_kolmogorov"]}.get(6, {})
        rh = r["return_hazard"]
        L.append(f"| {name} | {r['proofs']} | {r['switches']} | {_pct(r['detour_share'])} | "
                 f"{ck.get('same_area_observed', float('nan')):.3f} | {ck.get('same_area_first_order_chain', float('nan')):.3f} | "
                 f"{rh.get('1', {}).get('p', float('nan')):.3f} | {rh.get('5', {}).get('p', float('nan')):.3f} |")
    return "\n".join(L) + "\n"


def run(labels_path: str, steps_path: str, out: str, text: bool = True, seed: int = 0) -> dict:
    t0 = time.time()
    labels = pd.read_parquet(labels_path)
    steps = pd.read_parquet(steps_path, columns=["proof_id", "step", "file_path", "tactic", "state_before"])
    areas = consensus_areas(labels)
    seqs = sequences(areas)
    t = transitions(areas, steps)
    rng = np.random.default_rng(seed)
    summary: dict = {"inputs": {"labels": labels_path, "steps": steps_path},
                     "data": {"proofs": len(seqs), "moves": int(len(t)), "switch_rate": float(t["sw"].mean()),
                              "dest_return_share": float(t.loc[t["sw"] == 1, "is_return"].mean())}}
    summary["detours"] = detours(seqs, seed=seed)
    summary["dwell_hazard"] = {"observed": dwell_hazard(seqs), "shuffle": np.mean(
        [dwell_hazard([list(rng.permutation(s)) for s in seqs]) for _ in range(10)], axis=0).tolist()}
    summary["return_hazard"] = return_hazard(seqs)
    summary["chapman_kolmogorov"] = chapman_kolmogorov(seqs)
    pairs = pair_table(seqs)
    tactics = tactic_table(t)
    pred = predict(t, text=text)
    rob = {}
    for name, kw in {"consensus": {}, "consensus, confidence >= 0.7": {"min_confidence": 0.7},
                     "Haiku alone": {"judge": "claude-haiku-5-5"}, "Sonnet alone": {"judge": "claude-sonnet-5-5"}}.items():
        s = sequences(consensus_areas(labels, **kw))
        c = detour_counts(s)
        rob[name] = {"proofs": len(s), "switches": int(c["switches"]), "detour_share": c["detour"] / max(c["switches"], 1),
                     "chapman_kolmogorov": chapman_kolmogorov(s, lags=(6,)), "return_hazard": return_hazard(s)}
    summary["robustness"] = rob
    summary["seconds"] = round(time.time() - t0, 1)
    o = Path(out)
    o.mkdir(parents=True, exist_ok=True)
    pairs.to_csv(o / "pairs.csv", index=False)
    tactics.to_csv(o / "tactics.csv", index=False)
    pred.to_csv(o / "prediction.csv", index=False)
    (o / "summary.json").write_text(json.dumps(summary, indent=1, default=float))
    (o / "REPORT.md").write_text(render(summary, pairs, tactics, pred))
    return summary


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--out", default="results/robustness/area_dynamics")
    ap.add_argument("--no-text", action="store_true", help="skip the goal-text models (fast)")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    s = run(a.labels, a.steps, a.out, text=not a.no_text, seed=a.seed)
    print(json.dumps({"out": a.out, "seconds": s["seconds"]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
