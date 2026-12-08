"""Export the data the paper website reads (docs/data/*.json) from results on disk.

    python site_src/build_data.py                       # cloud: Mathlib judge labels + premise labels for cases
    python site_src/build_data.py --labels ~/site_labels # adds the case judge labels when that folder exists

Every number on the site comes from a file this script writes. Each project view records which labels
it uses (judge consensus, a named judge, or premise folders) so the pages can say so next to the chart.
Inputs it looks for (first that exists wins), relative to --root (the repo) or --files (the shared folder):

* Mathlib: data/pilot3/judge_labels.parquet + sample_steps.parquet (Haiku and Sonnet; a step counts where
  both give the same code).
* Cases with judge labels: <labels>/results/cases/<case>/api/labels.parquet (Claude case judges) or
  <labels>/results/ai_vs_human_nim/<judge>/{ai,human,mixed}/labels.parquet with steps from
  <labels>/data/cases/nim/*_steps.parquet.
* Cases without: results/cases/<case>/csv/free_labels.csv (premise_area) for RH, Navier-Stokes, Euler, and
  results/cases/source/<case>/labels.parquet (premise) for the human-written projects.
* Headline numbers: paper/figures/results_macros.tex (or --macros), results/review3/confound/summary.json,
  and site_src/quoted.yaml for numbers that live only on the Mac (each with its source).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "src"))
from markov_lean.msc import MSC2020_SHORT, MSC2020_TOP  # noqa: E402

FAMILIES = {
    "alg": ("Algebra and number theory", ["06", "08", "11", "12", "13", "14", "15", "16", "17", "18", "19", "20", "22"]),
    "ana": ("Analysis", ["26", "28", "30", "31", "32", "33", "34", "35", "37", "39", "40", "41", "42", "43", "44",
                         "45", "46", "47", "49", "58", "65"]),
    "geo": ("Geometry and topology", ["51", "52", "53", "54", "55", "57"]),
    "dis": ("Combinatorics, probability and logic", ["00", "03", "05", "60", "62", "68", "90", "94"]),
}
FAMILY_OF = {c: f for f, (_, codes) in FAMILIES.items() for c in codes}

PROJECTS = [
    # slug, name, field (plain words), authorship, repo, case dir names
    dict(slug="mathlib", name="Mathlib", authorship="human", field="The shared Lean library (LeanDojo traces)",
         repo="https://github.com/leanprover-community/mathlib4"),
    dict(slug="rh", name="Riemann hypothesis", authorship="mixed",
         field="Number theory, automorphic forms and arithmetic geometry",
         repo="https://github.com/leanprover-community/riemann-hypothesis"),
    dict(slug="navier_stokes", name="Navier–Stokes", authorship="ai", field="Partial differential equations (fluid blow-up)",
         repo="https://github.com/openai/NavierStokesAndEuler"),
    dict(slug="euler", name="Euler", authorship="ai", field="Partial differential equations (Euler equations)",
         repo="https://github.com/openai/NavierStokesAndEuler"),
    dict(slug="sphere_packing", name="Sphere packing", authorship="human",
         field="Modular forms and Fourier analysis for discrete geometry",
         repo="https://github.com/thefundamentaltheor3m/Sphere-Packing-Lean"),
    dict(slug="pnt", name="PNT+", authorship="human", field="Analytic number theory (prime number theorem)",
         repo="https://github.com/AlexKontorovich/PrimeNumberTheoremAnd"),
    dict(slug="carleson", name="Carleson", authorship="human", field="Harmonic analysis (one field, a control)",
         repo="https://github.com/fpvandoorn/carleson"),
    dict(slug="pfr", name="PFR", authorship="human", field="Additive combinatorics with entropy and probability",
         repo="https://github.com/teorth/pfr"),
]


def area_meta(code: str) -> dict:
    fam = FAMILY_OF.get(code, "dis")
    return {"code": code, "short": MSC2020_SHORT.get(code, code), "name": MSC2020_TOP.get(code, code), "family": fam}


def norm(x) -> str | None:
    if x is None or (isinstance(x, float) and x != x):
        return None
    s = str(x).strip()
    if not s or s.lower() in ("nan", "none"):
        return None
    m = re.match(r"^(\d{1,2})", s)
    return m.group(1).zfill(2) if m else None


# ---------------------------------------------------------------- statistics on labelled sequences

def sequences(lab: pd.DataFrame) -> dict[str, list[tuple[int, str]]]:
    lab = lab.dropna(subset=["area"]).sort_values(["proof_id", "step"])
    out: dict[str, list[tuple[int, str]]] = {}
    for pid, g in lab.groupby("proof_id", sort=False):
        if len(g) >= 2:
            out[pid] = list(zip(g["step"].astype(int), g["area"]))
    return out


def proof_stats(seq: list[str]) -> tuple[float, float]:
    L = len(seq)
    s = sum(a != b for a, b in zip(seq, seq[1:])) / (L - 1)
    _, n = np.unique(seq, return_counts=True)
    e = 1.0 - float((n * (n - 1)).sum()) / (L * (L - 1))
    return s, e


def summarize(seqs: dict[str, list[tuple[int, str]]], top: int = 8, seed: int = 0, n_boot: int = 1000) -> dict:
    areas_all = [a for v in seqs.values() for _, a in v]
    codes, counts = np.unique(areas_all, return_counts=True)
    order = np.argsort(-counts)
    occupancy = [{**area_meta(codes[i]), "steps": int(counts[i]), "share": float(counts[i] / counts.sum())}
                 for i in order]
    keep = [o["code"] for o in occupancy[:top]]
    has_other = len(occupancy) > top
    nodes = keep + (["other"] if has_other else [])
    idx = {c: i for i, c in enumerate(nodes)}
    k = len(nodes)
    T = np.zeros((k, k), dtype=int)
    full: dict[tuple[str, str], int] = {}
    paths: dict[str, int] = {}
    s_list, e_list, has = [], [], 0
    for v in seqs.values():
        seq = [a for _, a in v]
        s, e = proof_stats(seq)
        s_list.append(s); e_list.append(e)
        runs = [seq[0]] + [b for a, b in zip(seq, seq[1:]) if a != b]
        if len(runs) > 1:
            has += 1
            key = " > ".join(runs[:6]) + (" > …" if len(runs) > 6 else "")
            paths[key] = paths.get(key, 0) + 1
        for a, b in zip(seq, seq[1:]):
            T[idx.get(a, idx.get("other", 0)), idx.get(b, idx.get("other", 0))] += 1
            full[(a, b)] = full.get((a, b), 0) + 1
    s_arr, e_arr = np.array(s_list), np.array(e_list)
    ratio = float(s_arr.mean() / e_arr.mean()) if e_arr.mean() > 0 else float("nan")
    rng = np.random.default_rng(seed)
    boots = []
    n = len(s_arr)
    for _ in range(n_boot):
        ix = rng.integers(0, n, n)
        if e_arr[ix].mean() > 0:
            boots.append(s_arr[ix].mean() / e_arr[ix].mean())
    lo, hi = (float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))) if boots else (None, None)
    moves = int(T.sum())
    switches = int(T.sum() - np.trace(T))
    top_paths = sorted(paths.items(), key=lambda kv: -kv[1])[:12]
    flows = sorted(((a, b, c) for (a, b), c in full.items() if a != b), key=lambda t: -t[2])[:25]
    return {
        "n_proofs": n, "n_steps": int(len(areas_all)), "n_moves": moves, "n_switches": switches,
        "switch_rate": float(s_arr.mean()), "shuffle_rate": float(e_arr.mean()),
        "ratio": ratio, "ratio_lo": lo, "ratio_hi": hi,
        "share_with_switch": float(has / n) if n else None,
        "occupancy": occupancy,
        "nodes": [area_meta(c) if c != "other" else {"code": "other", "short": "Other areas", "name": "All other areas",
                                                     "family": "oth"} for c in nodes],
        "matrix": T.tolist(),
        "top_flows": [{"from": a, "to": b, "count": c, "share_of_switches": c / switches if switches else 0}
                      for a, b, c in flows],
        "top_paths": [{"path": p.split(" > "), "proofs": c} for p, c in top_paths],
    }


# ---------------------------------------------------------------- example proofs

def clip(s, n):
    if s is None or (isinstance(s, float) and s != s):
        return ""
    s = str(s)
    return s if len(s) <= n else s[: n - 1] + "…"


def examples(seqs, text: pd.DataFrame | None, n: int = 120, seed: int = 0) -> list[dict]:
    rng = np.random.default_rng(seed)
    cand = []
    for pid, v in seqs.items():
        seq = [a for _, a in v]
        sw = sum(a != b for a, b in zip(seq, seq[1:]))
        if 5 <= len(seq) <= 40 and sw >= 1:
            cand.append((pid, sw))
    if not cand:
        return []
    # prefer 1 to 4 switches (readable walks), then a few busier ones
    cand.sort(key=lambda t: (t[1] > 4, rng.random()))
    pick = [p for p, _ in cand[:n]]
    tx = None
    if text is not None:
        tx = text[text["proof_id"].isin(pick)].set_index(["proof_id", "step"])
    out = []
    for pid in pick:
        v = seqs[pid]
        steps = []
        for st, a in v:
            row = {"i": int(st), "area": a}
            if tx is not None and (pid, st) in tx.index:
                r = tx.loc[(pid, st)]
                if isinstance(r, pd.DataFrame):
                    r = r.iloc[0]
                row["tactic"] = clip(r.get("tactic"), 300)
                g = clip(r.get("state_before"), 600)
                if g:
                    row["goal"] = g
            steps.append(row)
        meta = {}
        if tx is not None:
            sub = text[text["proof_id"] == pid]
            if len(sub):
                meta = {"theorem": clip(sub["theorem"].iloc[0], 160), "file": clip(sub["file_path"].iloc[0], 160)}
        out.append({"id": pid.split(":", 1)[-1], **meta, "steps": steps})
    return out


# ---------------------------------------------------------------- loaders

def load_mathlib(files: Path):
    jl = pd.read_parquet(files / "data/pilot3/judge_labels.parquet")
    jl = jl[jl["step"] >= 0].copy()
    jl["msc"] = jl["msc"].map(norm)
    wide = jl.pivot_table(index=["proof_id", "step"], columns="judge", values="msc", aggfunc="first")
    a, b = wide.columns[:2]
    agree = wide[(wide[a] == wide[b]) & wide[a].notna()].reset_index()
    lab = agree[["proof_id", "step"]].assign(area=agree[a])
    text = pd.read_parquet(files / "data/pilot3/sample_steps.parquet",
                           columns=["proof_id", "step", "theorem", "file_path", "tactic", "state_before"])
    return lab, text, {"kind": "judge", "label": "Judge consensus (Claude Haiku and Sonnet agree)"}


def load_case_csv(root: Path, case: str):
    d = root / "results/cases" / case / "csv"
    fl = pd.read_csv(d / "free_labels.csv", dtype=str)
    lab = pd.DataFrame({"proof_id": fl["proof_id"], "step": fl["step"].astype(int), "area": fl["premise_area"].map(norm)})
    parts = sorted(d.glob("steps_full-*.csv"))
    text = pd.concat([pd.read_csv(p, usecols=["proof_id", "step", "theorem", "file_path", "tactic", "state_before"],
                                  dtype={"step": int}) for p in parts]) if parts else None
    return lab, text, {"kind": "premise", "label": "Premise folders (areas of the lemmas each step cites)"}


def load_case_source(files: Path, case: str):
    d = files / "results/cases/source" / case
    lb = pd.read_parquet(d / "labels.parquet", columns=["proof_id", "step", "premise"])
    lab = pd.DataFrame({"proof_id": lb["proof_id"], "step": lb["step"].astype(int), "area": lb["premise"].map(norm)})
    text = pd.read_parquet(d / "steps.parquet", columns=["proof_id", "step", "theorem", "file_path", "tactic"])
    return lab, text, {"kind": "premise", "label": "Premise folders (areas of the lemmas each step cites; source split)"}


STEP_DIR = "results/ai_vs_human_nim/stepfun-ai_step-5-preview/work_mixed"


def _text(paths, case):
    tt = [pd.read_parquet(s) for s in paths if Path(s).exists()]
    if not tt:
        return None
    cols = ("proof_id", "step", "theorem", "file_path", "tactic", "state_before")
    text = pd.concat([t[[c for c in cols if c in t]] for t in tt])
    text = text[text["proof_id"].astype(str).str.startswith(case + ":")].copy()
    text["step"] = text["step"].astype(int)
    return text.drop_duplicates(["proof_id", "step"])


def load_case_judge(labels_root: Path, case: str):
    """Judge labels from the Mac export (branch case-labels).

    Step 5 preview labelled every research project including the Riemann hypothesis one, on de-nested
    steps, so the case pages use it for all of them; the numbers match the paper's case table. PFR has
    no Step run, so it uses the two Claude judges where they agree.
    """
    nim = sorted((labels_root / "data/cases/nim").glob("*_steps.parquet"))
    step = labels_root / STEP_DIR / f"{case}~exact_denested/labels.parquet"
    if step.exists():
        jl = pd.read_parquet(step, columns=["proof_id", "step", "judge"])
        jl = jl[jl["judge"].fillna("") != ""].copy()
        jl["step"] = jl["step"].astype(int)
        lab = jl[["proof_id", "step"]].assign(area=jl["judge"].map(norm)).dropna()
        return lab, _text(nim, case), {"kind": "judge", "judge": "step",
                                       "label": "Step 5 judge, de-nested steps"}
    api = labels_root / ("results/pfr" if case == "pfr" else f"results/cases/{case}") / "api/labels.parquet"
    if api.exists():
        jl = pd.read_parquet(api)
        jl = jl[jl["proof_id"].astype(str).str.startswith(case + ":")].copy()
        jl["step"] = jl["step"].astype(int)
        jl = jl[jl["step"] >= 0]
        jl["msc"] = jl["msc"].map(norm)
        wide = jl.pivot_table(index=["proof_id", "step"], columns="judge", values="msc", aggfunc="first")
        a, b = wide.columns[:2]
        ag = wide[(wide[a] == wide[b]) & wide[a].notna()].reset_index()
        lab = ag[["proof_id", "step"]].assign(area=ag[a])
        d = api.parent.parent
        steps = [d / "pfr_steps.parquet", d / "steps.parquet", d / "judge_sample/steps.parquet"] + nim
        return lab, _text(steps, case), {"kind": "judge", "judge": "claude",
                                         "label": "Claude judges (Haiku and Sonnet agree)"}
    return None


# ---------------------------------------------------------------- numbers

def read_macros(path: Path | None) -> dict:
    if not path or not path.exists():
        return {}
    out = {}
    for m in re.finditer(r"\\newcommand\{\\(res\w+)\}\{([^}]*)\}", path.read_text()):
        v = m.group(2).replace("{,}", ",")
        if "tbd" not in v and v.strip():
            out[m.group(1)] = v
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, default=HERE.parent, help="repo checkout")
    ap.add_argument("--files", type=Path, default=None, help="folder holding data/pilot3 and results/cases/source")
    ap.add_argument("--labels", type=Path, default=None, help="Mac export with case judge labels")
    ap.add_argument("--macros", type=Path, default=None, help="results_macros.tex from markov-lean paper")
    ap.add_argument("--out", type=Path, default=HERE.parent / "docs/data")
    ap.add_argument("--examples", type=int, default=120)
    a = ap.parse_args(argv)
    files = a.files or a.root
    a.out.mkdir(parents=True, exist_ok=True)
    (a.out / "projects").mkdir(exist_ok=True)

    import yaml
    quoted = yaml.safe_load((HERE / "quoted.yaml").read_text())
    index = []
    for p in PROJECTS:
        slug = p["slug"]
        got = None
        if slug == "mathlib":
            if (files / "data/pilot3/judge_labels.parquet").exists():
                got = load_mathlib(files)
        else:
            if a.labels and a.labels.exists():
                got = load_case_judge(a.labels, slug)
            if got is None and (a.root / "results/cases" / slug / "csv/free_labels.csv").exists():
                got = load_case_csv(a.root, slug)
            if got is None and (files / "results/cases/source" / slug / "labels.parquet").exists():
                got = load_case_source(files, slug)
        if got is None:
            print(f"[site] {slug}: no labels on disk, skipped")
            continue
        lab, text, source = got
        seqs = sequences(lab)
        summ = summarize(seqs)
        ex = examples(seqs, text, n=a.examples)
        rec = {**p, "labels": source, **summ, "examples": ex,
               "reported": quoted.get("cases", {}).get(slug, {})}
        (a.out / "projects" / f"{slug}.json").write_text(json.dumps(rec, ensure_ascii=False, separators=(",", ":")))
        index.append({k: rec[k] for k in ("slug", "name", "authorship", "field", "repo", "labels", "n_proofs",
                                          "n_steps", "ratio", "ratio_lo", "ratio_hi", "share_with_switch")}
                     | {"reported": rec["reported"]})
        print(f"[site] {slug}: {summ['n_proofs']} proofs, {summ['n_steps']} labelled steps, "
              f"{source['kind']} labels, ratio {summ['ratio']:.3f}, {len(ex)} examples")

    macros_path = a.macros or next((q for q in [a.root / "paper/figures/results_macros.tex"] if q.exists()), None)
    macros = read_macros(macros_path)
    confound = {}
    cs = a.root / "results/review3/confound/summary.json"
    if cs.exists():
        confound = json.loads(cs.read_text())
    numbers = {"macros": macros, "quoted": quoted,
               "confound_verdict": confound.get("verdict"),
               "families": {k: v[0] for k, v in FAMILIES.items()},
               "areas": {c: {"short": MSC2020_SHORT.get(c, c), "name": n, "family": area_meta(c)["family"]} for c, n in MSC2020_TOP.items()}}
    (a.out / "numbers.json").write_text(json.dumps(numbers, ensure_ascii=False, indent=1, default=str))
    (a.out / "projects.json").write_text(json.dumps(index, ensure_ascii=False, indent=1))
    print(f"[site] wrote {a.out}")


if __name__ == "__main__":
    main()
