"""Within-proof matched ratio with sentence-embedding similarity cells in place of TF-IDF.

    PYTHONPATH=src python -m markov_lean.embedding_cells --out results/rebuild/embedding_cells

Free: no API call. Needs ``sentence-transformers`` and network access to download the encoder once (run on a GitHub
runner by ``docs/archive/workflows/embedding-cells.yml``). The matched ratio puts each pair of steps in a cell set by the
Jaccard similarity of the two targets and by the cosine distances of term frequency-inverse document frequency
(TF-IDF) vectors of the full goals and of the targets (``confound.build_matrices``). Here the two TF-IDF matrices are
replaced by unit-normalised sentence embeddings (``--model``, default all-MiniLM-L6-v2) of the same texts, so the
cosine distances, and with them the cells, come from a learned encoder; the Jaccard bins, quantile counts, pairs and
bootstrap are unchanged. Each comparison is computed twice, with TF-IDF and with embedding cells, on the same proofs.
Writes ``rho.json`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import annotation_matrix as am
from . import confound as C
from . import context_free as cf
from . import one_goal_wide_rho as w
from . import proof_view_wide_rho as pw

MODEL = "sentence-transformers/all-MiniLM-L6-v2"
JOBS = [("haiku/A", "haiku/C-all"), ("consensus/A", "haiku/C-all"), ("haiku/PV-wide", "haiku/A"),
        ("haiku/PV-wide", "haiku/C-all")]
NAMES = {"haiku/A": "Haiku, whole proof", "consensus/A": "consensus, whole proof", "haiku/C-all": "Haiku, goal only",
         "haiku/PV-wide": "Haiku, one step per request"}

_ORIG_BUILD = C.build_matrices
_ORIG_COS = C.row_cosine_distance


def row_cosine_distance(X, i: np.ndarray, j: np.ndarray) -> np.ndarray:
    """Cosine distance of rows ``i`` and ``j``: dense unit rows (embeddings) or the sparse TF-IDF path."""
    if isinstance(X, np.ndarray):
        return 1.0 - np.einsum("ij,ij->i", X[i], X[j])
    return _ORIG_COS(X, i, j)


class Embedder:
    """Unit-normalised embeddings of goal texts, each distinct text encoded once."""

    def __init__(self, encode):
        self.encode = encode
        self.cache: dict[str, np.ndarray] = {}

    def rows(self, texts: list[str]) -> np.ndarray:
        new = sorted({t for t in texts if t not in self.cache})
        if new:
            E = np.asarray(self.encode(new), dtype=np.float32)
            E /= np.maximum(np.linalg.norm(E, axis=1, keepdims=True), 1e-12)
            self.cache.update(zip(new, E))
        return np.stack([self.cache[t] for t in texts]) if texts else np.zeros((0, 1), np.float32)


def embedding_build(emb: Embedder):
    def build(steps, log=print):
        M = _ORIG_BUILD(steps, log)
        states = steps.state_before.fillna("").astype(str).tolist()
        M["Xf"] = emb.rows(states)
        M["Xt"] = emb.rows([cf.target_text(s) for s in states])
        return M
    return build


def sets() -> list:
    pil = "pilot_judge_labels.parquet"
    return [am.LabelSet("haiku/A", "Haiku", "A", "pilot", am._pilot_col("haiku"), pil),
            am.LabelSet("consensus/A", "Claude consensus", "A", "pilot", am._pilot_col("consensus"), pil),
            am.LabelSet("haiku/C-all", "Haiku", "C", "pilot", w.goal_only_rows, "goal only"),
            am.LabelSet("haiku/PV-wide", "Haiku", "PV", "pilot", pw.proof_view_rows, str(pw.FILE))]


def run_pairs(B: int, seed: int, log=print) -> list[dict]:
    data = am.load_data(am.default_paths(), sets())
    by = {s.key: s for s in data.sets}
    return [am.pair(data, by[a], by[b], B, seed) for a, b in JOBS]


def run(out: Path, model: str = MODEL, B: int = 1000, seed: int = 0, batch: int = 256) -> dict:
    t0 = time.time()
    tfidf = run_pairs(B, seed)
    from sentence_transformers import SentenceTransformer

    enc = SentenceTransformer(model, device="cpu")
    emb = Embedder(lambda xs: enc.encode(xs, batch_size=batch, show_progress_bar=False, convert_to_numpy=True))
    C.build_matrices, C.row_cosine_distance = embedding_build(emb), row_cosine_distance
    try:
        embed = run_pairs(B, seed)
    finally:
        C.build_matrices, C.row_cosine_distance = _ORIG_BUILD, _ORIG_COS
    out.mkdir(parents=True, exist_ok=True)
    res = {"model": model, "texts_encoded": len(emb.cache), "tfidf": tfidf, "embedding": embed}
    (out / "rho.json").write_text(json.dumps(res, indent=1, default=float))

    def ci(v, c):
        return f"{v:.3f} [{c[0]:.3f}, {c[1]:.3f}]"

    lines = ["# Matched ratio with sentence-embedding cells", "",
             f"Free, no API call. Command: `python -m markov_lean.embedding_cells --out {out}`. Encoder {model} "
             f"({len(emb.cache):,} distinct texts); {B} paired bootstrap resamples of proofs; run time "
             f"{time.time() - t0:.0f} s. Cells: Jaccard bins of the targets crossed with cosine-distance quantiles of "
             "the full goals and the targets, from TF-IDF vectors (as in the paper) or from the encoder.", "",
             "| a | b | proofs | cells | rho_wp a | rho_wp b | a / b |", "|---|---|---|---|---|---|---|"]
    for (a, b), rt, re_ in zip(JOBS, tfidf, embed):
        for lab, r in (("TF-IDF", rt), ("embedding", re_)):
            lines.append(f"| {NAMES[a]} | {NAMES[b]} | {r['rho_proofs']:,} | {lab} | {ci(r['rho_a'], r['rho_a_ci'])} "
                         f"| {ci(r['rho_b'], r['rho_b_ci'])} | {ci(r['rho_ratio'], r['rho_ratio_ci'])} |")
    (out / "REPORT.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return res


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default="results/rebuild/embedding_cells")
    ap.add_argument("--model", default=MODEL)
    ap.add_argument("--boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--batch", type=int, default=256)
    a = ap.parse_args(argv)
    run(Path(a.out), a.model, a.boot, a.seed, a.batch)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
