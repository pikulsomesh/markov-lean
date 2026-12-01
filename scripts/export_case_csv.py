"""Export one extracted case (results/cases/<name>: steps, premises, free labels, summary) to CSV
and text, for keeping in git and reading without pandas/parquet.

    python scripts/export_case_csv.py --case rh --out results/cases/rh [--max-mb 45]

Writes <out>/csv/:
  steps_compact.csv     one row per step without the long goal texts (proof_id, step, theorem,
                        file_path, tactic cut to 300 characters, state_before length and hash)
  free_labels.csv       file/premise areas per step (the free labels)
  premises.csv          premises used per step
  steps_full-NNN.csv    every step column, split into parts of at most --max-mb MB each
  summary.txt           counts, per-module step totals, failed files, sha256 of every CSV
Every file is plain CSV/text. The parquet files stay the source of truth for the pipeline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd


def _sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def split_csv(df: pd.DataFrame, stem: Path, max_mb: float) -> list[Path]:
    """Write df as stem-001.csv, stem-002.csv, ... each at most about max_mb MB."""
    if df.empty:
        p = Path(f"{stem}-001.csv"); df.to_csv(p, index=False); return [p]
    sizes = df.astype(str).apply(lambda c: c.str.len()).sum(axis=1).to_numpy() + df.shape[1] * 3
    limit, parts, start, acc = max_mb * 1e6, [], 0, 0.0
    for i, s in enumerate(sizes):
        if acc + s > limit and i > start:
            parts.append((start, i)); start, acc = i, 0.0
        acc += s
    parts.append((start, len(df)))
    out = []
    for k, (a, b) in enumerate(parts, 1):
        p = Path(f"{stem}-{k:03d}.csv")
        df.iloc[a:b].to_csv(p, index=False)
        out.append(p)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--case", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-mb", type=float, default=45.0)
    a = ap.parse_args(argv)
    out = Path(a.out); csv = out / "csv"; csv.mkdir(parents=True, exist_ok=True)
    steps = pd.read_parquet(out / "steps.parquet")
    written: list[Path] = []

    compact = steps[["proof_id", "step", "theorem", "file_path"]].copy()
    compact["tactic"] = steps["tactic"].astype(str).str.slice(0, 300)
    sb = steps["state_before"].fillna("").astype(str)
    compact["state_before_chars"] = sb.str.len()
    compact["state_before_sha1"] = sb.map(lambda s: hashlib.sha1(s.encode()).hexdigest()[:12])
    p = csv / "steps_compact.csv"; compact.to_csv(p, index=False); written.append(p)

    for name in ("free_labels", "premises"):
        src = out / f"{name}.parquet"
        if src.exists():
            df = pd.read_parquet(src)
            for c in df.columns:  # lists/arrays -> "a;b;c"
                if df[c].map(lambda v: hasattr(v, "__len__") and not isinstance(v, str)).any():
                    df[c] = df[c].map(lambda v: ";".join(map(str, v)) if v is not None and not isinstance(v, str) else v)
            p = csv / f"{name}.csv"; df.to_csv(p, index=False); written.append(p)

    for old in csv.glob("steps_full-*.csv"):
        old.unlink()
    written += split_csv(steps, csv / "steps_full", a.max_mb)

    lines = [f"case: {a.case}", f"steps: {len(steps)}", f"proofs: {steps['proof_id'].nunique()}",
             f"files with steps: {steps['file_path'].nunique()}"]
    failed = out / "raw" / "failed.txt"
    if failed.exists():
        ff = [x for x in failed.read_text().splitlines() if x.strip()]
        lines += [f"files that failed to extract: {len(ff)}"] + [f"  {x}" for x in ff]
    bf = out / "state" / "build_failed.txt"
    if bf.exists():
        lines += ["modules left out (failed to build):"] + [f"  {x}" for x in bf.read_text().split()]
    sj = out / "summary.json"
    if sj.exists():
        lines += ["", "summary.json:", json.dumps(json.loads(sj.read_text()), indent=2)]
    lines += ["", "steps per file:"]
    lines += [f"  {n:7d}  {fp}" for fp, n in steps.groupby("file_path").size().sort_values(ascending=False).items()]
    lines += ["", "files (MB, sha256):"]
    lines += [f"  {p.name}  {p.stat().st_size / 1e6:.1f}  {_sha(p)}" for p in written]
    (csv / "summary.txt").write_text("\n".join(lines) + "\n")
    print(f"wrote {len(written) + 1} files to {csv}; "
          f"{sum(p.stat().st_size for p in written) / 1e6:.0f} MB in CSVs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
