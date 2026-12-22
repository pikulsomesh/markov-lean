"""Case-study checks on the existing case judge labels (no API call).

    python -m markov_lean.case_checks --root data/case_labels --out results/case_checks

``--root`` holds the ``case-labels`` data (``data/cases/nim/{ai,human,mixed}_steps.parquet``,
``results/ai_vs_human_nim/<judge>/{ai,human,mixed}/labels.parquet``, ``results/cases/<case>/api/labels.parquet``
and ``results/pfr/api/labels.parquet`` for Claude Haiku and Sonnet).

1. **Per project, per judge**: the shuffle ratio (each proof's switch share over its within-proof shuffle
   expectation, averaged over proofs: mean share / mean expectation) on each judge's labelled steps in step
   order, with 95% intervals that resample proofs. Claude is the Haiku-Sonnet consensus (steps where they agree).
2. **AI minus human, and leaving each project out**: the group gap (mean of the AI projects' ratios minus the
   mean of the human projects', projects weighted equally), raw and length-adjusted (each project's ratio within
   labelled-length bands 2-3, 4-7, 8-15, 16-31, 32+, weighted to the pooled band mix), with intervals that
   resample proofs within projects; then the same gap with each project left out in turn. The AI side is two
   projects from one repository, so this bounds how much one project moves the gap; it is not a test across
   many AI projects.
3. **RH analysed against missing** (F7): the Riemann-hypothesis judge sample is rebuilt exactly as the NIM
   judges drew it (``ollama_judge.plan_sample`` on ``mixed_steps``, nested parents skipped, 20,000 steps,
   seed 0); the proofs the Step judge labelled are compared with the sampled proofs it did not label (tactic
   count, labelled length, goal-state length, nested share), and the RH ratio is reweighted to the whole
   sample's length mix.

Outputs ``REPORT.md``, ``summary.json``, ``project_ratios.csv``, ``group_gap.csv``, ``rh_missing.csv``.
"""
from __future__ import annotations

import argparse
import json
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd

from .headline_checks import _jsonable

AI = ["navier_stokes", "euler"]
HUMAN = ["carleson", "pnt", "sphere_packing", "pfr"]
MIXED = ["rh"]
NIM = {"Step": "stepfun-ai_step-5-preview", "Nemotron": "nvidia_nemotron-3.5-super-vl-120b-a12b",
       "GLM": "z-ai_glm-5.3-flash"}
BANDS = [2, 4, 8, 16, 32, 10 ** 6]
BAND_NAMES = ["2-3", "4-7", "8-15", "16-31", "32+"]
NAMES = {"navier_stokes": "Navier-Stokes", "euler": "Euler", "carleson": "Carleson", "pnt": "PNT+",
         "sphere_packing": "Sphere packing", "pfr": "PFR", "rh": "Riemann hypothesis"}


def q(b):
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))] if len(b) else [np.nan, np.nan]


# --------------------------------------------------------------------------- labels


def read_labels(root: Path) -> pd.DataFrame:
    """One row per (judge, proof, step >= 0) with the project; Claude as the Haiku-Sonnet consensus."""
    parts = []
    for name, slug in NIM.items():
        for side in ("ai", "human", "mixed"):
            f = root / "results" / "ai_vs_human_nim" / slug / side / "labels.parquet"
            if f.exists():
                d = pd.read_parquet(f, columns=["proof_id", "step", "msc"])
                parts.append(d.assign(judge=name))
    claude = []
    for f in sorted((root / "results" / "cases").glob("*/api/labels.parquet")) + [root / "results/pfr/api/labels.parquet"]:
        if f.exists():
            claude.append(pd.read_parquet(f, columns=["proof_id", "step", "judge", "msc"]))
    if claude:
        c = pd.concat(claude, ignore_index=True)
        w = c.pivot_table(index=["proof_id", "step"], columns="judge", values="msc", aggfunc="first")
        h, s = w.get("claude-haiku-5-5"), w.get("claude-sonnet-5-5")
        agree = (h == s) & h.notna()
        cons = h[agree].rename("msc").reset_index()
        parts.append(cons.assign(judge="Claude (consensus)"))
        parts.append(h.dropna().rename("msc").reset_index().assign(judge="Claude Haiku"))
        parts.append(s.dropna().rename("msc").reset_index().assign(judge="Claude Sonnet"))
    d = pd.concat(parts, ignore_index=True)
    d["proof_id"] = d.proof_id.astype(str)
    d["step"] = pd.to_numeric(d.step).astype(int)
    d = d[(d.step >= 0) & d.msc.notna()].drop_duplicates(["judge", "proof_id", "step"])
    d["project"] = d.proof_id.str.split(":", n=1).str[0]
    return d.sort_values(["judge", "proof_id", "step"]).reset_index(drop=True)


class Proofs:
    """Per-proof switch share ``r`` and shuffle expectation ``e`` for one judge and project (2+ labelled steps)."""

    def __init__(self, g: pd.DataFrame):
        pid, pidx = np.unique(g.proof_id.to_numpy(), return_inverse=True)
        y = np.unique(g.msc.astype(str).to_numpy(), return_inverse=True)[1]
        P, K = len(pid), y.max() + 1
        C = np.bincount(pidx * K + y, minlength=P * K).reshape(P, K).astype(float)
        L = C.sum(1)
        keep = L >= 2
        e = 1 - (C * (C - 1)).sum(1) / np.maximum(L * (L - 1), 1)
        same = pidx[1:] == pidx[:-1]
        s = np.bincount(pidx[1:][same], weights=(y[1:] != y[:-1])[same].astype(float), minlength=P)
        r = s / np.maximum(L - 1, 1)
        self.ids, self.L, self.r, self.e = pid[keep], L[keep], r[keep], e[keep]
        self.band = np.digitize(self.L, BANDS[1:-1])

    def ratio(self, w=None, band_w=None):
        """Mean share over mean expectation; ``w`` (resamples x proofs) for the bootstrap; ``band_w`` weights the
        length bands (length-adjusted)."""
        if w is None:
            w = np.ones((1, len(self.r)))
        if band_w is None:
            return (w @ self.r) / (w @ self.e)
        num = np.zeros(len(w))
        den = np.zeros(len(w))
        tot = 0.0
        for b, wb in enumerate(band_w):
            m = self.band == b
            if not m.any() or wb == 0:
                continue
            n = np.maximum(w[:, m].sum(1), 1e-12)
            num += wb * (w[:, m] @ self.r[m]) / n
            den += wb * (w[:, m] @ self.e[m]) / n
            tot += wb
        return num / den


def project_table(d: pd.DataFrame, *, n_boot: int, seed: int):
    rows, obj, W = [], {}, {}
    for (judge, proj), g in d.groupby(["judge", "project"]):
        pr = Proofs(g)
        if len(pr.r) < 30:
            continue
        # a stable per-(judge, project) offset: Python's hash() of strings changes with every process
        # (PYTHONHASHSEED), which made the bootstrap intervals differ from run to run
        rng = np.random.default_rng(seed + zlib.crc32(f"{judge}|{proj}".encode()) % 10_000)
        w = rng.multinomial(len(pr.r), np.full(len(pr.r), 1 / len(pr.r)), size=n_boot).astype(float)
        obj[(judge, proj)], W[(judge, proj)] = pr, w
        rows.append({"judge": judge, "project": proj, "group": "AI" if proj in AI else "mixed" if proj in MIXED else "human",
                     "proofs": len(pr.r), "labelled_steps": int(pr.L.sum()), "median_length": float(np.median(pr.L)),
                     "switch_share": float(pr.r.mean()), "ratio": float(pr.ratio()[0]), "ci": q(pr.ratio(w))})
    return pd.DataFrame(rows), obj, W


def group_gaps(obj, W) -> pd.DataFrame:
    rows = []
    for judge in sorted({j for j, _ in obj}):
        projs = {p: obj[(j, p)] for j, p in obj if j == judge}
        ai = [p for p in AI if p in projs]
        hu = [p for p in HUMAN if p in projs]
        if not ai or len(hu) < 2:   # GLM: one human project with labels
            continue
        band = np.bincount(np.concatenate([projs[p].band for p in ai + hu]), minlength=len(BAND_NAMES)).astype(float)
        band /= band.sum()
        for left_out in [None] + ai + hu:
            a = [p for p in ai if p != left_out]
            h = [p for p in hu if p != left_out]
            if not a or not h:
                continue
            for adj in (False, True):
                bw = band if adj else None
                est = (np.mean([obj[(judge, p)].ratio(None, bw)[0] for p in a])
                       - np.mean([obj[(judge, p)].ratio(None, bw)[0] for p in h]))
                bs = (np.mean([obj[(judge, p)].ratio(W[(judge, p)], bw) for p in a], 0)
                      - np.mean([obj[(judge, p)].ratio(W[(judge, p)], bw) for p in h], 0))
                rows.append({"judge": judge, "left_out": NAMES.get(left_out, "none") if left_out else "none",
                             "length_adjusted": adj, "ai_projects": len(a), "human_projects": len(h),
                             "gap_ai_minus_human": float(est), "ci": q(bs), "share_above_0": float((bs > 0).mean())})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- RH analysed vs missing


def rh_missing(root: Path, labels: pd.DataFrame, obj, W, *, n_steps=20000, seed=0) -> dict:
    from . import case_study as cs
    from . import judge as J
    from . import ollama_judge as oj
    st = pd.read_parquet(root / "data/cases/nim/mixed_steps.parquet")
    st["proof_id"] = st.proof_id.astype(str)
    if "state_before" in st.columns:
        st["state_before_chars"] = st["state_before"].fillna("").str.len()
    else:
        # the pruned copy in data/repro/case_labels keeps only the goal-state length; the sample does not
        # depend on the text, so empty text columns give the same proofs
        for c in ("state_before", "state_after", "theorem"):
            if c not in st.columns:
                st[c] = ""
    kept, _ = cs.skip_flagged(st, False)
    cfg = J.load_config(J.DEFAULT_CONFIG)
    sample = {p.proof_id for p in oj.plan_sample(kept, cfg, None, "source", n_steps, seed)}
    lab = set(labels.loc[(labels.judge == "Step") & (labels.project == "rh"), "proof_id"])
    g = st[st.proof_id.isin(sample)]
    per = g.groupby("proof_id").agg(tactics=("step", "size"), nested=("nested_parent", "mean"),
                                    state_chars=("state_before_chars", "mean"))
    per["kept_steps"] = kept[kept.proof_id.isin(sample)].groupby("proof_id").size().reindex(per.index).fillna(0)
    per["labelled"] = per.index.isin(lab)
    rows = []
    for c in ("tactics", "kept_steps", "state_chars", "nested"):
        a, b = per.loc[per.labelled, c], per.loc[~per.labelled, c]
        sd = np.sqrt((a.var() + b.var()) / 2)
        rows.append({"feature": c, "labelled_mean": float(a.mean()), "missing_mean": float(b.mean()),
                     "labelled_median": float(a.median()), "missing_median": float(b.median()),
                     "standardised_difference": float((a.mean() - b.mean()) / sd) if sd > 0 else 0.0})
    out = {"sample_proofs": len(sample), "labelled": int(per.labelled.sum()), "missing": int((~per.labelled).sum()),
           "table": rows}
    if ("Step", "rh") in obj:
        pr = obj[("Step", "rh")]
        L = per.kept_steps.clip(lower=2).to_numpy()
        band = np.bincount(np.digitize(L, BANDS[1:-1]), minlength=len(BAND_NAMES)).astype(float)
        band /= band.sum()
        lb = np.bincount(pr.band, minlength=len(BAND_NAMES)) / len(pr.band)
        out["band_share_sample"] = dict(zip(BAND_NAMES, band.round(4).tolist()))
        out["band_share_labelled"] = dict(zip(BAND_NAMES, lb.round(4).tolist()))
        out["ratio_labelled"] = {"ratio": float(pr.ratio()[0]), "ci": q(pr.ratio(W[("Step", "rh")]))}
        out["ratio_reweighted_to_sample"] = {"ratio": float(pr.ratio(None, band)[0]),
                                             "ci": q(pr.ratio(W[("Step", "rh")], band))}
    return out


# --------------------------------------------------------------------------- report


def f3(x):
    return "nan" if x is None or not np.isfinite(x) else f"{x:.3f}"


def iv(c):
    return f"[{f3(c[0])}, {f3(c[1])}]"


def markdown(S, tab: pd.DataFrame, gaps: pd.DataFrame) -> str:
    L = ["# Case-study checks on the case judge labels", "", S["inputs"], "",
         "## 1. Shuffle ratio per project and judge", "",
         "| judge | project | group | proofs | median labelled length | ratio [95% CI] |", "|---|---|---|---|---|---|"]
    order = {p: i for i, p in enumerate(AI + HUMAN + MIXED)}
    for _, r in tab.sort_values(["judge", "project"], key=lambda s: s.map(order) if s.name == "project" else s).iterrows():
        L.append(f"| {r.judge} | {NAMES.get(r.project, r.project)} | {r.group} | {r.proofs} | {r.median_length:.0f} "
                 f"| {f3(r.ratio)} {iv(r.ci)} |")
    L += ["", "## 2. AI minus human, and with each project left out", "",
          "Gap = mean of the AI projects' ratios minus mean of the human projects' (projects weighted equally); "
          "intervals resample proofs within projects. Positive means the AI-written projects switch area relatively "
          "more often (less coherent).", "",
          "| judge | left out | length-adjusted | AI / human projects | gap [95% CI] |", "|---|---|---|---|---|"]
    for _, r in gaps.iterrows():
        L.append(f"| {r.judge} | {r.left_out} | {'yes' if r.length_adjusted else 'no'} | {r.ai_projects} / "
                 f"{r.human_projects} | {r.gap_ai_minus_human:+.3f} {iv(r.ci)} |")
    R = S.get("rh_missing")
    if R:
        L += ["", "## 3. RH: proofs the Step judge labelled against sampled proofs it did not (F7)", "",
              f"The judge sample (rebuilt: nested parents skipped, 20,000 steps, seed 0) has {R['sample_proofs']:,} proofs; "
              f"the Step judge labelled {R['labelled']:,} and {R['missing']:,} are missing.", "",
              "| feature | labelled mean | missing mean | labelled median | missing median | standardised difference |",
              "|---|---|---|---|---|---|"]
        for r in R["table"]:
            L.append(f"| {r['feature']} | {r['labelled_mean']:.2f} | {r['missing_mean']:.2f} | {r['labelled_median']:.1f} "
                     f"| {r['missing_median']:.1f} | {r['standardised_difference']:+.2f} |")
        if "ratio_labelled" in R:
            L += ["", f"Step RH ratio on the labelled proofs {f3(R['ratio_labelled']['ratio'])} {iv(R['ratio_labelled']['ci'])}; "
                      f"reweighted to the whole sample's length mix {f3(R['ratio_reweighted_to_sample']['ratio'])} "
                      f"{iv(R['ratio_reweighted_to_sample']['ci'])}. Length bands of the labelled proofs "
                      f"{R['band_share_labelled']}, of the sample {R['band_share_sample']}."]
    L += ["", f"Total time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


def run(root, out, *, n_boot=2000, seed=0, log=print) -> dict:
    t0 = time.time()
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    labels = read_labels(root)
    log(f"{len(labels)} labelled steps; judges {sorted(labels.judge.unique())}")
    tab, obj, W = project_table(labels, n_boot=n_boot, seed=seed)
    tab.to_csv(out / "project_ratios.csv", index=False)
    gaps = group_gaps(obj, W)
    gaps.to_csv(out / "group_gap.csv", index=False)
    S = {"seed": seed, "n_boot": n_boot,
         "inputs": f"Labels from the `case-labels` data under `{root}`. Judges: Step, Nemotron, GLM (NVIDIA), Claude Haiku "
                   f"and Sonnet and their consensus. Projects with 30+ labelled proofs (2+ labelled steps). {n_boot} "
                   f"bootstrap resamples, seed {seed}. No API call.",
         "projects": tab.to_dict("records"), "gaps": gaps.to_dict("records")}
    log("RH analysed vs missing")
    S["rh_missing"] = rh_missing(root, labels, obj, W, seed=0)
    pd.DataFrame(S["rh_missing"]["table"]).to_csv(out / "rh_missing.csv", index=False)
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S, tab, gaps))
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--root", default="data/repro/case_labels", help="folder holding the case-labels data (data/cases/nim, results/ai_vs_human_nim, results/cases, results/pfr)")
    ap.add_argument("--out", default="results/case_checks")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.root, a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
