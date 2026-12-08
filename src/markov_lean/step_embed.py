"""Embed individual proof steps and map them with UMAP.

Each tactic step is embedded from the goal it acts on, then laid out in 2-D. The test is
whether steps from the same area land near each other, and whether a proof's steps move
across the map when the area it cites changes.

* **Text.** Two views of the goal before the step: the whole state (hypotheses and target,
  first 1,500 characters) and the target alone (after the first goal's ``⊢``). The main
  embedding is both, concatenated and renormalised. Tactic text is scored too, with and
  without lemma names.
* **Embedder.** By default a TF-IDF + truncated SVD (LSA) model fitted on the sample itself,
  on Lean-aware tokens (identifiers, their dotted parts, and symbols such as ∑ or ‖), so it
  needs no download. ``--model all-MiniLM-L6-v2`` (or any sentence-transformers model) uses
  that model instead where it can be downloaded.
* **Labels.** A step's area is the MSC area of the Mathlib file its theorem lives in
  (``configs/premise_msc.yaml``, glue folders on), so no label comes from the step's own
  text. Step-level labels are the premise-folder labels (``premise-labels``). Subfields are
  the second-level Mathlib folder (``MeasureTheory/Integral``).
* **Scores.** kNN purity: the share of a step's 10 nearest neighbours (cosine) that share
  its area, with neighbours from the same file excluded, against the same score after a
  label shuffle. NMI of 100 k-means clusters against area, next to the MSM microstates' NMI
  on the same steps when an MSM assignment table is given.
* **Maps.** Plain UMAP; UMAP whose kNN graph also links each step to the steps before and
  after it in its proof (proof-order edges); supervised UMAP guided by area. One proof whose
  steps cite many areas is traced on each.

``umap-learn`` (and ``sentence-transformers`` for ``--model``) are needed only for the maps
and model embeddings; scores run without them.

    python -m markov_lean.step_embed --steps data/processed/leandojo_train.parquet \\
        --labels results/premise-switches/all_proofs/labels.parquet \\
        --assignments results/full_jump/msm/assignments.parquet \\
        --out results/step-embed --figures paper/figures
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .premise_areas import AreaMap

TOKEN = re.compile(r"[A-Za-z_][A-Za-z0-9_'.!?]*|[^\sA-Za-z0-9_()\[\],:]")
GOAL_CHARS = 1500
TARGET_CHARS = 800
# Areas coloured on the map (largest in LeanDojo); the rest are gray.
MAP_AREAS = {"28": "Measure", "11": "Number theory", "13": "Comm. algebra", "26": "Real functions",
             "54": "Topology", "18": "Category theory", "05": "Combinatorics", "15": "Linear algebra"}
SUBFIELD_AREAS = ("28", "26", "13", "11", "18", "05")


# ---------------------------------------------------------------- text
def lean_tokens(text: str | None) -> list[str]:
    """Identifiers, the parts of dotted names, and single symbols (∑, ‖, ⊢, →)."""
    out: list[str] = []
    for t in TOKEN.findall(text or ""):
        out.append(t)
        if "." in t:
            out.extend(p for p in t.split(".") if p)
    return out


def syntax_tokens(vocab: set[str]):
    """Tokenizer that keeps tactic words and symbols and turns every other name into ``ID``."""
    def tok(text: str | None) -> list[str]:
        return [t if t in vocab or not (t[0].isalpha() or t[0] == "_") else "ID" for t in TOKEN.findall(text or "")]
    return tok


def tactic_words(tactics: Iterable[str], n: int = 300) -> set[str]:
    first = pd.Series(list(tactics)).fillna("").str.extract(r"^\s*([A-Za-z_][A-Za-z0-9_'!?]*)")[0].value_counts()
    return set(first.index[:n]) | {"at", "with", "using", "only", "fun", "by", "in", "then", "else", "if", "match"}


def goal_target(state: str | None) -> str:
    """Target of the first goal: the text after its ``⊢`` (the whole goal if there is none)."""
    first = (state or "").split("\n\n")[0]
    return first.split("⊢", 1)[1].strip() if "⊢" in first else first


# ---------------------------------------------------------------- embedding
def lsa_embed(texts: list[str], analyzer=lean_tokens, dim: int = 256, seed: int = 0) -> np.ndarray:
    """TF-IDF on ``analyzer`` tokens, truncated SVD to ``dim``, rows L2-normalised."""
    from sklearn.decomposition import TruncatedSVD
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.preprocessing import normalize

    min_df = 3 if len(texts) >= 100 else 1
    X = TfidfVectorizer(analyzer=analyzer, min_df=min_df, sublinear_tf=True).fit_transform(texts)
    d = max(1, min(dim, X.shape[1] - 1, X.shape[0] - 1))
    return normalize(TruncatedSVD(d, random_state=seed).fit_transform(X))


def model_embed(texts: list[str], model: str) -> np.ndarray:
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(model, device="cpu").encode(texts, batch_size=128, normalize_embeddings=True,
                                                           show_progress_bar=False)


def combine(*Zs: np.ndarray) -> np.ndarray:
    Z = np.hstack(Zs)
    return Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-12)


# ---------------------------------------------------------------- neighbours and scores
def neighbours(Z: np.ndarray, pool: int = 80):
    from sklearn.neighbors import NearestNeighbors

    pool = min(pool, len(Z))
    nn = NearestNeighbors(n_neighbors=pool, metric="cosine", algorithm="brute", n_jobs=-1).fit(Z)
    dist, idx = nn.kneighbors(Z)
    return idx, dist


def other_file_neighbours(idx: np.ndarray, files: np.ndarray, k: int = 10) -> np.ndarray:
    """The first ``k`` neighbours of each row from a different file; -1 pads rows with fewer."""
    out = np.full((len(idx), k), -1, dtype=int)
    for i, row in enumerate(idx):
        keep = row[(row != i) & (files[row] != files[i])][:k]
        out[i, : len(keep)] = keep
    return out


def purity(nbr: np.ndarray, labels: np.ndarray) -> tuple[float, float]:
    """Mean share of neighbours with the row's label (rows and neighbours without a label skipped),
    and the same averaged per label (macro)."""
    lab = np.asarray(labels, dtype=object)
    has = pd.notna(lab)
    ok = (nbr >= 0) & has[np.where(nbr >= 0, nbr, 0)]
    rows = has & ok.any(axis=1)
    nb_lab = lab[np.where(ok, nbr, 0)]
    same = (nb_lab == lab[:, None]) & ok
    per = same.sum(1)[rows] / ok.sum(1)[rows]
    if not len(per):
        return float("nan"), float("nan")
    rl = lab[rows]
    macro = float(np.mean([per[rl == c].mean() for c in pd.unique(rl)]))
    return float(per.mean()), macro


def purity_test(nbr: np.ndarray, labels: np.ndarray, rng: np.random.Generator, n_shuffle: int = 20,
                within: np.ndarray | None = None) -> dict:
    """Purity against label shuffles; ``within`` shuffles only inside its groups."""
    labels = np.asarray(labels, dtype=object)
    real, macro = purity(nbr, labels)
    has = np.where(pd.notna(labels))[0]
    sh = []
    for _ in range(n_shuffle):
        p = labels.copy()
        if within is None:
            p[has] = rng.permutation(labels[has])
        else:
            for g in pd.unique(within[has]):
                ii = has[within[has] == g]
                p[ii] = rng.permutation(labels[ii])
        sh.append(purity(nbr, p))
    sh = np.array(sh)
    return {"purity": real, "purity_macro": macro, "shuffle": float(sh[:, 0].mean()),
            "shuffle_sd": float(sh[:, 0].std()), "shuffle_macro": float(sh[:, 1].mean()),
            "lift": real / float(sh[:, 0].mean())}


def cluster_nmi(Z: np.ndarray, labels: np.ndarray, k: int = 100, seed: int = 0) -> float:
    from sklearn.cluster import MiniBatchKMeans
    from sklearn.metrics import normalized_mutual_info_score

    k = min(k, len(Z))
    lab = MiniBatchKMeans(k, random_state=seed, n_init=3, batch_size=4096).fit_predict(Z)
    return float(normalized_mutual_info_score(labels, lab))


def step_moves(Z: np.ndarray, df: pd.DataFrame, rng: np.random.Generator, label: str = "premise") -> dict:
    """Cosine distance between consecutive steps of a proof: overall, when the step label stays,
    when it switches, and between random pairs of steps."""
    o = df.sort_values(["proof_id", "step"]).index.to_numpy()
    Zs = Z[o]
    pid = df.proof_id.to_numpy()[o]
    same = pid[1:] == pid[:-1]
    d = 1 - np.sum(Zs[1:] * Zs[:-1], axis=1)
    out = {"consecutive": float(d[same].mean())}
    if label in df:
        lab = df[label].to_numpy(dtype=object)[o]
        a, b = lab[:-1], lab[1:]
        both = same & pd.notna(a) & pd.notna(b)
        out["stay"] = float(d[both & (a == b)].mean()) if (both & (a == b)).any() else float("nan")
        out["switch"] = float(d[both & (a != b)].mean()) if (both & (a != b)).any() else float("nan")
    r = rng.integers(0, len(Z), (min(20000, len(Z) * 10), 2))
    out["random_pair"] = float((1 - np.sum(Z[r[:, 0]] * Z[r[:, 1]], axis=1)).mean())
    return out


def subfield_purity(nbr: np.ndarray, area: np.ndarray, sub: np.ndarray, areas: Iterable[str]) -> dict:
    """Inside each area: share of same-area (other-file) neighbours in the same subfolder, and chance."""
    out = {}
    for a in areas:
        ii = np.where(area == a)[0]
        if not len(ii):
            continue
        vals = []
        for i in ii:
            nb = [j for j in nbr[i] if j >= 0 and area[j] == a]
            if nb:
                vals.append(np.mean([sub[j] == sub[i] for j in nb]))
        pmf = pd.Series(sub[ii]).value_counts(normalize=True)
        out[a] = {"purity": float(np.mean(vals)) if vals else float("nan"), "chance": float((pmf ** 2).sum()),
                  "n_steps": int(len(ii)), "top_subfolders": {k: round(float(v), 3) for k, v in pmf.head(5).items()}}
    return out


# ---------------------------------------------------------------- layouts
def proof_edge_knn(idx: np.ndarray, dist: np.ndarray, df: pd.DataFrame, k: int = 15):
    """kNN graph whose last two slots are each step's predecessor and successor in its proof
    (when not already a neighbour), at the median nearest-neighbour distance."""
    kn_i, kn_d = idx[:, :k].copy(), dist[:, :k].copy()
    med = float(np.median(dist[:, 1])) if dist.shape[1] > 1 else 0.0
    pos = {key: i for i, key in enumerate(zip(df.proof_id, df.step))}
    for i, (p, st) in enumerate(zip(df.proof_id, df.step)):
        for slot, j in ((k - 1, pos.get((p, st + 1))), (k - 2, pos.get((p, st - 1)))):
            if j is not None and j not in kn_i[i, :slot]:
                kn_i[i, slot], kn_d[i, slot] = j, med
    o = np.argsort(kn_d, axis=1, kind="stable")
    return np.take_along_axis(kn_i, o, 1), np.take_along_axis(kn_d, o, 1)


def layouts(Z: np.ndarray, df: pd.DataFrame, k: int = 50, seed: int = 0) -> dict[str, np.ndarray]:
    import umap

    idx, dist = neighbours(Z, pool=k)
    y = pd.factorize(df.area)[0]
    kw = dict(n_neighbors=k, min_dist=0.0, metric="cosine", random_state=seed)
    return {
        "plain": umap.UMAP(precomputed_knn=(idx, dist), **kw).fit_transform(Z),
        "proof_edges": umap.UMAP(precomputed_knn=proof_edge_knn(idx, dist, df, k), **kw).fit_transform(Z),
        "supervised": umap.UMAP(target_weight=0.3, **kw).fit_transform(Z, y=y),
    }


def pick_cross_area_proof(df: pd.DataFrame, label: str = "premise", max_len: int = 30, min_labelled: int = 6) -> str | None:
    """Proof with the most distinct step labels, then the most switches between labelled steps."""
    best, key = None, None
    for pid, g in df.groupby("proof_id"):
        p = g.sort_values("step")[label].dropna().to_numpy()
        if len(g) > max_len or len(p) < min_labelled:
            continue
        k = (len(set(p)), int((p[1:] != p[:-1]).sum()), -len(g))
        if key is None or k > key:
            best, key = pid, k
    return best


# ---------------------------------------------------------------- figures
def _clean(ax):
    ax.set_xticks([]); ax.set_yticks([])
    for sp in ax.spines.values():
        sp.set_visible(False)


def _draw_path(ax, P, codes, *, label_steps=False):
    for i in range(len(P) - 1):
        ax.annotate("", P[i + 1], P[i], zorder=3,
                    arrowprops=dict(arrowstyle="-|>", lw=0.6, color="black", mutation_scale=6, shrinkA=1, shrinkB=1))
    if not len(P):
        return
    fill = ["white" if c is None or c != c else "black" for c in codes]
    ax.scatter(P[:, 0], P[:, 1], s=9, zorder=4, facecolor=fill, edgecolor="black", lw=0.5)
    if label_steps:
        x0, x1 = ax.get_xlim()
        right = P[0, 0] > (x0 + x1) / 2  # keep the label inside the panel
        ax.annotate("start", P[0], xytext=(-3 if right else 3, -5), textcoords="offset points",
                    ha="right" if right else "left", va="top", zorder=5)


def _area_look():
    """Atlas colours for the five largest areas (each also labelled on the map by its code); the rest gray."""
    from . import style

    cols = [style.HERO, style.CONTRAST, style.COLORS["gray_dark"], style.COLORS["red_light"],
            style.COLORS["blue_light"]]
    return dict(zip(list(MAP_AREAS)[:len(cols)], cols)), style.COLORS["gray_light"]


def _direct_labels(ax, Y, groups, names, colors, min_share: float = 0.25) -> None:
    """Write each group's name at the densest part of its points (median of the points nearest its median),
    in its colour with a white outline, so the colour is never the only cue."""
    import matplotlib.patheffects as pe

    spots = {}
    for g, nm in names.items():
        P = Y[groups == g]
        if len(P) < 20:
            continue
        m = np.median(P, 0)
        near = P[np.argsort(((P - m) ** 2).sum(1))[: max(20, int(len(P) * min_share))]]
        spots[g] = np.median(near, 0)
    if not spots:
        return
    # push labels apart so no two overlap (distance in units of the map's span), with a leader line if moved
    keys = list(spots)
    span = np.ptp(Y, axis=0).max() or 1.0
    pos = np.array([spots[g] for g in keys], dtype=float)
    gap = 0.13 * span
    for _ in range(200):
        moved = False
        for i in range(len(keys)):
            for j in range(i + 1, len(keys)):
                d = pos[i] - pos[j]
                r = np.hypot(*d)
                if r < gap:
                    u = d / r if r > 1e-9 else np.array([1.0, 0.0])
                    step = (gap - r) / 2 + 1e-6
                    pos[i] += u * step; pos[j] -= u * step
                    moved = True
        if not moved:
            break
    for (g, (x, y)) in zip(keys, pos):
        sx, sy = spots[g]
        if np.hypot(x - sx, y - sy) > 0.02 * span:
            ax.plot([sx, x], [sy, y], color=colors[g], lw=0.5, zorder=5)
        ax.text(x, y, names[g], color=colors[g], fontweight="bold", ha="center", va="center", zorder=6,
                path_effects=[pe.withStroke(linewidth=2.0, foreground="white")])


def draw_maps(maps: dict[str, np.ndarray], df: pd.DataFrame, proof: str | None, label: str = "premise"):
    """One panel per layout, the traced proof on each, and a last panel zoomed on the proof in the first layout."""
    from . import style
    from .figures import _plt, panel_letters

    _, plt = _plt()
    look, other = _area_look()
    col = np.array([look.get(a, other) for a in df.area])
    hot = np.array([a in look for a in df.area])
    path = df[df.proof_id == proof].sort_values("step") if proof else df.iloc[:0]
    codes = path[label].to_numpy(dtype=object) if label in path else np.full(len(path), None)
    names = {"plain": "UMAP", "proof_edges": "Proof-order edges", "supervised": "Area-guided UMAP"}
    zoom = len(path) > 0
    n = len(maps) + zoom
    with style.context():
        fig, axes = plt.subplots(1, n, figsize=(style.TEXT_WIDTH, 2.55), layout="constrained")
        axes = np.atleast_1d(axes)
        area = df.area.to_numpy(dtype=object)
        for i, (ax, (name, Y)) in enumerate(zip(axes, maps.items())):
            ax.scatter(Y[~hot, 0], Y[~hot, 1], s=0.3, c=other, alpha=0.35, linewidths=0, rasterized=True)
            ax.scatter(Y[hot, 0], Y[hot, 1], s=0.8, c=col[hot], alpha=0.7, linewidths=0, rasterized=True)
            _draw_path(ax, Y[path.index.to_numpy()], codes)
            _direct_labels(ax, Y, area, {a: a for a in look}, look)
            ax.set_xlabel(names.get(name, name))
            _clean(ax)
        if zoom:
            ax, Y = axes[-1], next(iter(maps.values()))
            P = Y[path.index.to_numpy()]
            c0, half = P.mean(0), max(np.ptp(P, axis=0).max() * 0.8, 1e-3)
            box = (np.abs(Y - c0) <= half).all(1)
            ax.scatter(Y[box, 0], Y[box, 1], s=3, c=col[box], alpha=0.6, linewidths=0, rasterized=True)
            ax.set_xlim(c0[0] - half, c0[0] + half); ax.set_ylim(c0[1] - half, c0[1] + half)
            _draw_path(ax, P, codes, label_steps=True)
            ax.set_xlabel("Zoom on the proof in A")
            _clean(ax)
            for sp in ax.spines.values():
                sp.set_visible(True); sp.set_linewidth(0.5)
        hs = [plt.Line2D([], [], ls="", marker="o", ms=4, color=c, label=f"{a} {MAP_AREAS[a]}") for a, c in look.items()]
        hs.append(plt.Line2D([], [], ls="", marker="o", ms=4, color=other, label="other areas"))
        hs.append(plt.Line2D([], [], color="black", lw=0.8, marker="o", ms=3, mfc="black", label="one proof's steps"))
        fig.legend(handles=hs, loc="outside lower center", ncols=4, handletextpad=0.2, columnspacing=1.0,
                   frameon=False)
        panel_letters(fig, axes)
    return fig


def _callouts(ax, Y, groups, names, colors) -> None:
    """Name each group in a column right of the map, in its colour, ordered by the height of its densest part,
    with a thin line to that point: the colour is never the only cue, and the names never overlap."""
    if not names:
        return
    spots = {}
    for g in names:
        P = Y[groups == g]
        if len(P):
            m = np.median(P, 0)
            spots[g] = np.median(P[np.argsort(((P - m) ** 2).sum(1))[: max(10, len(P) // 4)]], 0)
    order = sorted(spots, key=lambda g: -spots[g][1])
    ys = np.linspace(0.85, 0.15, len(order)) if len(order) > 1 else [0.5]
    for g, yy in zip(order, ys):
        ax.annotate(names[g], spots[g], xytext=(1.03, yy), textcoords="axes fraction", color=colors[g],
                    fontweight="bold", ha="left", va="center", annotation_clip=False,
                    arrowprops=dict(arrowstyle="-", lw=0.6, color=colors[g], shrinkA=0, shrinkB=1))


def draw_subfields(Y: np.ndarray, df: pd.DataFrame, areas: Iterable[str] = ("28", "26")):
    """Steps of each area in ``areas`` on the plain map (its central 98%), the area's five largest Mathlib
    subfolders coloured and named beside the map; every other step in light gray."""
    from . import style
    from .figures import _plt, panel_letters
    from .msc import MSC2020_TOP

    _, plt = _plt()
    areas = list(areas)
    cols = [style.HERO, style.CONTRAST, style.COLORS["gray_dark"], style.COLORS["red_light"],
            style.COLORS["blue_light"]]
    lo, hi = np.quantile(Y, 0.01, axis=0), np.quantile(Y, 0.99, axis=0)
    pad = 0.04 * (hi - lo)
    with style.context():
        fig, axes = plt.subplots(1, len(areas), figsize=(style.TEXT_WIDTH, 2.9), layout="constrained")
        axes = np.atleast_1d(axes)
        sub = df["sub"].to_numpy(dtype=object)
        for ax, a in zip(axes, areas):
            m = (df.area == a).to_numpy()
            subs = df["sub"][m].value_counts().index[:len(cols)].tolist()
            look = dict(zip(subs, cols))
            top = np.isin(sub, subs) & m
            ax.scatter(Y[~m, 0], Y[~m, 1], s=0.3, c=style.COLORS["gray_bg"], linewidths=0, rasterized=True)
            ax.scatter(Y[m & ~top, 0], Y[m & ~top, 1], s=0.8, c=style.COLORS["gray"], alpha=0.5, linewidths=0,
                       rasterized=True)
            ax.scatter(Y[top, 0], Y[top, 1], s=1.5, c=[look[x] for x in sub[top]], alpha=0.8, linewidths=0,
                       rasterized=True)
            _callouts(ax, Y[top], sub[top], {x: x.split("/", 1)[-1].removesuffix(".lean") for x in subs}, look)
            ax.set_xlim(lo[0] - pad[0], hi[0] + pad[0]); ax.set_ylim(lo[1] - pad[1], hi[1] + pad[1])
            ax.set_xlabel(f"{a} {MSC2020_TOP.get(a, '')}")
            _clean(ax)
        panel_letters(fig, axes)
    return fig


# ---------------------------------------------------------------- pipeline
def load_sample(steps: str | Path, *, assignments: str | Path | None = None, labels: str | Path | None = None,
                amap: AreaMap | None = None, n_proofs: int = 4000, min_steps: int = 8, seed: int = 0) -> pd.DataFrame:
    """Steps of ``n_proofs`` random proofs with ``min_steps``+ steps whose file has an area."""
    cols = ["proof_id", "step", "file_path", "tactic", "state_before"]
    df = pd.read_parquet(steps, columns=cols)
    if assignments:
        df = df.merge(pd.read_parquet(assignments, columns=["proof_id", "step", "microstate", "macrostate"]),
                      on=["proof_id", "step"])
    else:
        n = df.groupby("proof_id").step.transform("size")
        df = df[n >= min_steps]
    amap = amap or AreaMap.load()
    df = df.assign(area=[amap.area(p, glue=True) for p in df.file_path])
    df = df[df.area.notna()]
    pids = df.proof_id.unique()
    keep = np.random.default_rng(seed).choice(pids, size=min(n_proofs, len(pids)), replace=False)
    df = df[df.proof_id.isin(keep)].reset_index(drop=True)
    if labels:
        lab = pd.read_parquet(labels, columns=["proof_id", "step", "premise"])
        df = df.merge(lab, on=["proof_id", "step"], how="left")
        df["premise"] = df.premise.replace("", None)
    df["sub"] = df.file_path.str.split("/").str[1:3].str.join("/")
    return df


def embed_views(df: pd.DataFrame, model: str | None = None, seed: int = 0) -> dict[str, np.ndarray]:
    goal = df.state_before.fillna("").str.slice(0, GOAL_CHARS).tolist()
    target = df.state_before.map(goal_target).str.slice(0, TARGET_CHARS).tolist()
    tactic = df.tactic.fillna("").tolist()
    if model:
        views = {"goal_state": model_embed(goal, model), "target": model_embed(target, model),
                 "tactic": model_embed(tactic, model)}
    else:
        views = {"goal_state": lsa_embed(goal, seed=seed), "target": lsa_embed(target, seed=seed),
                 "tactic": lsa_embed(tactic, seed=seed),
                 "tactic_no_names": lsa_embed(tactic, syntax_tokens(tactic_words(tactic)), seed=seed)}
    views["goal_and_target"] = combine(views["goal_state"], views["target"])
    return views


def run(steps, out, *, assignments=None, labels=None, figures=None, n_proofs=4000, model=None,
        seed=0, maps=True, proof=None, map_path=None) -> dict:
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)
    df = load_sample(steps, assignments=assignments, labels=labels, amap=AreaMap.load(map_path),
                     n_proofs=n_proofs, seed=seed)
    files, area = df.file_path.to_numpy(), df.area.to_numpy(dtype=object)
    res: dict = {"embedder": model or "lsa-256 (tf-idf + svd, fitted on the sample)",
                 "n_steps": len(df), "n_proofs": int(df.proof_id.nunique()), "n_files": int(df.file_path.nunique()),
                 "n_areas": int(df.area.nunique()), "views": {}}
    if "microstate" in df:
        from sklearn.metrics import normalized_mutual_info_score as nmi
        res["msm_microstate_nmi"] = float(nmi(area, df.microstate))
        res["msm_macrostate_nmi"] = float(nmi(area, df.macrostate))
    views = embed_views(df, model, seed)
    main = views["goal_and_target"]
    for name, Z in views.items():
        idx, _ = neighbours(Z)
        nbr = other_file_neighbours(idx, files)
        r = purity_test(nbr, area, rng)
        r["kmeans100_nmi"] = cluster_nmi(Z, area, seed=seed)
        r["moves"] = step_moves(Z, df, rng)
        if name == "goal_and_target":
            if "premise" in df:
                prem = df.premise.to_numpy(dtype=object)
                r["premise"] = purity_test(nbr, prem, rng, n_shuffle=5)
                r["premise_within_file_area"] = purity_test(nbr, prem, rng, n_shuffle=5, within=area)
            r["subfields"] = subfield_purity(nbr, area, df["sub"].to_numpy(dtype=object), SUBFIELD_AREAS)
        res["views"][name] = r
        print(name, json.dumps({k: round(v, 3) for k, v in r.items() if isinstance(v, float)}), flush=True)
    if maps:
        proof = proof or (pick_cross_area_proof(df) if "premise" in df else None)
        res["traced_proof"] = proof
        L = layouts(main, df, seed=seed)
        np.savez_compressed(out / "layouts.npz", **L)
        df.drop(columns=["state_before"]).to_parquet(out / "sample.parquet")
        draw(out, figures, proof)
    (out / "metrics.json").write_text(json.dumps(res, indent=1))
    return res


def draw(out, figures=None, proof=None) -> None:
    """Draw both figures from the layouts and sample saved by :func:`run`."""
    out = Path(out)
    L = dict(np.load(out / "layouts.npz"))
    df = pd.read_parquet(out / "sample.parquet")
    if proof is None and (out / "metrics.json").exists():
        proof = json.loads((out / "metrics.json").read_text()).get("traced_proof")
    f1, f2 = draw_maps(L, df, proof), draw_subfields(L["plain"], df)
    from . import style
    for d in [out] + ([Path(figures)] if figures else []):
        for f, name in ((f1, "step_embedding"), (f2, "step_embedding_subfields")):
            style.save(f, Path(d) / name, png=d == out)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.step_embed", description=__doc__.split("\n\n")[0])
    ap.add_argument("--steps", help="LeanDojo steps parquet (train split)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--labels", help="premise-labels labels.parquet (step-level areas)")
    ap.add_argument("--assignments", help="MSM assignments.parquet (restricts to its steps; adds MSM NMI)")
    ap.add_argument("--figures", help="also write the two figure PDFs here (e.g. paper/figures)")
    ap.add_argument("--n-proofs", type=int, default=4000)
    ap.add_argument("--model", help="sentence-transformers model instead of LSA, e.g. all-MiniLM-L6-v2")
    ap.add_argument("--proof", help="proof_id to trace (default: the most cross-area proof in the sample)")
    ap.add_argument("--map", help="Mathlib folder-to-MSC table (default configs/premise_msc.yaml)")
    ap.add_argument("--no-maps", action="store_true", help="scores only (no UMAP needed)")
    ap.add_argument("--redraw", action="store_true", help="only redraw the figures from --out's saved layouts")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    if not a.redraw and not a.steps:
        ap.error("--steps is required")
    if a.redraw:
        draw(a.out, a.figures, a.proof)
        return 0
    run(a.steps, a.out, assignments=a.assignments, labels=a.labels, figures=a.figures, n_proofs=a.n_proofs,
        model=a.model, seed=a.seed, maps=not a.no_maps, proof=a.proof, map_path=a.map)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
