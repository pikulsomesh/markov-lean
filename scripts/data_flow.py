#!/usr/bin/env python3
"""Trace every Mathlib population count the paper prints back to the filter that makes it.

    python scripts/data_flow.py                       # reads data/repro/ and results/, writes results/data_flow/
    python scripts/data_flow.py --out /tmp/data_flow

Two kinds of rows:

* ``rebuilt``: the count is recomputed here from the saved inputs in ``data/repro/``
  (``pilot_steps.parquet``, ``pilot_judge_labels.parquet``, ``premise_labels.parquet``,
  ``mathlib_files.csv.gz``), with the filter written out in the ``filter`` column.
* ``traced``: the count comes from a committed result file (a JSON key or a CSV cell) whose
  producer needs inputs that are not in ``data/repro/`` (cosine cells, the retrieval cache,
  judge reruns); the row names the file and key, and checks the value printed in the paper
  against it.

Every row carries the expected value (the one the paper prints, as of main at the time of writing,
or the rebuilt value where the paper does not print it) and where the paper prints it, and ``match``
says whether the two agree. ``REPORT.md`` lists the rows that do not,
and the wording notes on rows that match a number but describe its population wrongly.

Needs pandas and a parquet reader (pyarrow, or duckdb as a fallback). No API calls.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"


def read_parquet(path: Path, columns: list[str]) -> pd.DataFrame:
    try:
        return pd.read_parquet(path, columns=columns)
    except ImportError:
        import duckdb

        cols = ", ".join(f'"{c}"' for c in columns)
        return duckdb.sql(f"select {cols} from read_parquet('{path}')").df()


def file_fold(path, folds: int = 5) -> int:
    """Same hashed-file folds as markov_lean.retrieval_check.file_fold."""
    return int(hashlib.md5(str(path).encode()).hexdigest()[:8], 16) % folds


def namespace_of(theorem: str) -> str:
    """Theorem name without its last component, as reviewer_checks.proof_clusters."""
    return theorem.rsplit(".", 1)[0]


def folder_of(path) -> str:
    try:
        from markov_lean.evaluate import folder_label  # the repo's own definition
        return folder_label(path) or "other"
    except Exception:
        parts = str(path).split("/")
        return parts[1] if len(parts) > 2 else "other"


def get_key(path: Path, keys: list):
    d = json.loads(path.read_text())
    for k in keys:
        d = d[k]
    return d


def get_csv(path: Path, where: dict, col: str):
    with path.open() as f:
        for r in csv.DictReader(f):
            if all(r.get(k) == v for k, v in where.items()):
                return float(r[col])
    raise KeyError(f"{path}: no row {where}")


def rebuild(repro: Path) -> dict:
    st = read_parquet(repro / "pilot_steps.parquet", ["proof_id", "step", "split", "theorem", "file_path"])
    jl = read_parquet(repro / "pilot_judge_labels.parquet", ["proof_id", "step", "judge", "msc", "confidence"])
    pl = read_parquet(repro / "premise_labels.parquet",
                      ["proof_id", "step", "split", "theorem", "file_path",
                       "premise", "premise_strict", "premise_glue", "premise_folder", "premise_carry"])
    meta = pd.read_csv(repro / "mathlib_files.csv.gz", usecols=["file_path"])
    meta_files = set(meta.file_path)
    N: dict = {}

    # ---- LeanDojo Benchmark 4 (every split; premise_labels holds one row per traced tactic step)
    plen = pl.groupby("proof_id").agg(n=("step", "size"), split=("split", "first"), file_path=("file_path", "first"),
                                      theorem=("theorem", "first"))
    N["ld_proofs"], N["ld_steps"] = len(plen), len(pl)
    for s in ("train", "val", "test"):
        p = plen[plen.split == s]
        N[f"ld_{s}_proofs"], N[f"ld_{s}_steps"] = len(p), int(p.n.sum())
        q = p[p.n >= 8]
        N[f"ld_{s}_ge8_proofs"], N[f"ld_{s}_ge8_steps"] = len(q), int(q.n.sum())
    lake = plen.file_path.str.startswith(".lake/")
    N["ld_lake_proofs"] = int(lake.sum())
    N["ld_theorems"] = plen.theorem.nunique()
    files_per_name = plen.groupby("theorem").file_path.nunique()
    N["ld_theorems_one_file"] = int((files_per_name == 1).sum())

    # ---- pilot: every train proof with 8+ tactic steps (no sampling)
    pp = st.groupby("proof_id").agg(n=("step", "size"), file_path=("file_path", "first"), theorem=("theorem", "first"))
    N["pilot_proofs"], N["pilot_steps"] = len(pp), len(st)
    train8 = set(plen[(plen.split == "train") & (plen.n >= 8)].index)
    N["pilot_equals_train_ge8"] = int(set(pp.index) == train8)
    N["pilot_gt48"] = int((pp.n > 48).sum())
    N["pilot_lake"] = int(pp.file_path.str.startswith(".lake/").sum())
    N["pilot_transitions"] = int((pp.n - 1).sum())

    # ---- judges: each judge's step labels (step -1 is the proof-level label)
    jl = jl[jl.step >= 0].copy()
    jl["area"] = jl.msc.astype(str).str.zfill(2)
    for name, j in (("haiku", HAIKU), ("sonnet", SONNET)):
        x = jl[jl.judge == j]
        N[f"{name}_proofs"], N[f"{name}_steps"] = x.proof_id.nunique(), len(x)
        N[f"{name}_ge2_proofs"] = int((x.groupby("proof_id").size() >= 2).sum())
    a = jl[jl.judge == HAIKU].set_index(["proof_id", "step"])
    b = jl[jl.judge == SONNET].set_index(["proof_id", "step"])
    both = a.join(b, how="inner", lsuffix="_h", rsuffix="_s")
    N["both_steps"] = len(both)
    cons = both[both.area_h == both.area_s].reset_index().rename(columns={"area_h": "area"})
    cons["conf_mean"] = (cons.confidence_h + cons.confidence_s) / 2
    cons["conf_min"] = cons[["confidence_h", "confidence_s"]].min(axis=1)
    N["cons_steps_all"], N["cons_proofs_all"] = len(cons), cons.proof_id.nunique()

    # ---- headline: proofs with 2+ consensus-labelled steps
    k = cons.groupby("proof_id").size()
    head_ids = k[k >= 2].index
    h = cons[cons.proof_id.isin(head_ids)].sort_values(["proof_id", "step"]).copy()
    N["head_proofs"], N["head_steps"] = len(head_ids), len(h)
    h["prev"] = h.groupby("proof_id").area.shift()
    h["pstep"] = h.groupby("proof_id").step.shift()
    mv = h[h.prev.notna()]
    sw = mv[mv.area != mv.prev]
    N["moves"], N["switches"], N["stays"] = len(mv), len(sw), len(mv) - len(sw)
    N["switch_proofs"] = sw.proof_id.nunique()
    N["moves_consecutive_tactics"] = int((mv.step - mv.pstep == 1).sum())
    hp = pp.loc[head_ids]
    N["head_gt48"] = int((hp.n > 48).sum())
    N["head_lake"] = int(hp.file_path.str.startswith(".lake/").sum())
    for t in (12, 16, 24, 32):
        N[f"head_len{t}"] = int((hp.n >= t).sum())
    for t in (0.5, 0.7, 0.8):
        ok = h[h.conf_min >= t].groupby("proof_id").size()
        N[f"head_bothconf{t}"] = int((ok >= 2).sum())
    ok = h[h.conf_mean >= 0.7].groupby("proof_id").size()
    N["head_meanconf0.7"] = int((ok >= 2).sum())
    N["head_files"] = hp.file_path.nunique()
    N["head_namespaces"] = hp.theorem.map(namespace_of).nunique()
    N["head_folders"] = hp.file_path.map(folder_of).nunique()
    N["head_in_meta"] = int(hp.file_path.isin(meta_files).sum())
    fold = hp.file_path.map(file_fold)
    held = set(hp.index[fold != 0])
    N["suggest_proofs"] = len(held)
    mh = mv[mv.proof_id.isin(held)]
    N["suggest_moves"], N["suggest_switches"] = len(mh), int((mh.area != mh.prev).sum())

    # ---- cited-lemma (premise) labels: the area of the lemmas a step cites, five variants
    for v in ("premise", "premise_strict", "premise_glue", "premise_folder", "premise_carry"):
        lab = pl[pl[v].fillna("") != ""]
        c = lab.groupby("proof_id").size()
        ids = c[c >= 2].index
        N[f"{v}_ld_ge2"] = len(ids)
        N[f"{v}_pilot_ge2"] = int(pd.Index(ids).isin(pp.index).sum())
        if v == "premise":
            N["premise_cov_ld"] = round(100 * len(lab) / len(pl), 1)
            N["premise_cov_pilot"] = round(100 * lab.proof_id.isin(pp.index).sum() / len(st), 1)
        if v == "premise_strict":
            N["premise_strict_ld_ge2_in_meta"] = int(plen.loc[ids].file_path.isin(meta_files).sum())
    lab = pl[pl.premise.fillna("") != ""][["proof_id", "step"]]
    both_lab = h.merge(lab, on=["proof_id", "step"]).groupby("proof_id").size()
    N["head_with_premise"] = int((both_lab >= 2).sum())
    return N


# (id, stage, filter, value key or source, paper value, where the paper prints it, note)
REBUILT = [
    ("ld_proofs", "LeanDojo Benchmark 4", "every traced proof, all splits", 61544, "not printed", ""),
    ("ld_steps", "LeanDojo Benchmark 4", "every traced tactic step, all splits", 259580, "not printed", ""),
    ("ld_train_proofs", "LeanDojo train split", "random split, train", 59557, "not printed", ""),
    ("ld_train_ge8_proofs", "pilot pool", "train proofs with 8+ tactic steps", 8423, "abstract.tex:10, experiments.tex:6 (\\resNumProofs)", "see note h"),
    ("ld_val_ge8_proofs", "val, 8+ steps", "not used", 145, "not printed", ""),
    ("ld_test_ge8_proofs", "test, 8+ steps", "not used", 135, "not printed", ""),
    ("ld_lake_proofs", "Batteries and Aesop", "LeanDojo proofs filed under .lake/packages", 1019, "not printed", "see note i"),
    ("ld_theorems", "traced lemmas", "distinct theorem names, all splits", 61542, "lemma_reuse_history.tex:33, retrieval_appendix.tex:9", "includes 1,019 Batteries/Aesop lemmas"),
    ("ld_theorems_one_file", "retrieval corpus", "theorem names filed in exactly one file", 61540, "lemma_reuse_history.tex:34, retrieval_appendix.tex:9", ""),
    ("pilot_proofs", "pilot", "= train proofs with 8+ tactic steps (all of them, no sampling)", 8423, "\\resNumProofs; appendix.tex:17 (Table 1)", "see note h"),
    ("pilot_steps", "pilot", "their tactic steps", 128559, "\\resNumSteps; goal_constants.tex:16, goal_focus.tex:32", ""),
    ("pilot_transitions", "pilot", "consecutive tactic pairs", 120136, "goal_focus.tex:28", ""),
    ("pilot_gt48", "pilot", "proofs longer than 48 tactics (judges see an even sample of 48)", 170, "not printed", ""),
    ("pilot_lake", "pilot", "pilot proofs from Batteries/Aesop, not Mathlib", 150, "not printed", "see note i"),
    ("haiku_proofs", "Haiku labels", "proofs with a Haiku step label", 8423, "appendix.tex:147", ""),
    ("haiku_steps", "Haiku labels", "Haiku step labels", 125469, "variants.csv", ""),
    ("sonnet_proofs", "Sonnet labels", "proofs with a Sonnet step label", 8423, "appendix.tex:148", ""),
    ("both_steps", "both judges", "steps both judges labelled", 125469, "not printed", ""),
    ("cons_steps_all", "consensus", "steps where both judges give the same 2-digit MSC", 91195, "docs/calibration.md", ""),
    ("cons_proofs_all", "consensus", "proofs with 1+ consensus step", 7926, "not printed", ""),
    ("head_proofs", "headline", "proofs with 2+ consensus steps", 7781, "\\resSwitchJudgeProofs; many places", "see notes a, b, j"),
    ("head_steps", "headline", "their consensus steps", 91050, "order_sim.tex:18; projects_compare", ""),
    ("moves", "headline", "moves between consecutive consensus steps", 83269, "dynamics_appendix.tex:9, ppi_exact.tex:16", ""),
    ("switches", "headline", "moves between different areas", 9069, "experiments.tex:148, expert_appendix.tex:10", ""),
    ("stays", "headline", "moves within one area", 74200, "expert_appendix.tex:10, ppi_exact.tex:16", ""),
    ("switch_proofs", "headline", "proofs with 1+ switch", 2791, "dynamics_appendix.tex:17 (35.9%)", ""),
    ("moves_consecutive_tactics", "headline", "moves between consecutive tactic steps", 72128, "goal_focus.tex:58", ""),
    ("head_gt48", "headline", "headline proofs longer than 48 tactics", 167, "method.tex:74", ""),
    ("head_lake", "headline", "headline proofs from Batteries, not Mathlib", 130, "not printed", "see note i"),
    ("head_len12", "length bands", "headline proofs with 12+ tactics", 4112, "appendix.tex:158", ""),
    ("head_len16", "length bands", "16+ tactics", 2451, "appendix.tex:159", ""),
    ("head_len24", "length bands", "24+ tactics", 1021, "appendix.tex:160", ""),
    ("head_len32", "length bands", "32+ tactics", 510, "appendix.tex:161", ""),
    ("head_bothconf0.5", "confidence", "2+ steps with both confidences >= 0.5", 7404, "variants.csv", ""),
    ("head_bothconf0.7", "confidence", "2+ steps with both confidences >= 0.7", 3437, "experiments.tex:53", ""),
    ("head_bothconf0.8", "confidence", "2+ steps with both confidences >= 0.8", 1873, "experiments.tex:53", ""),
    ("head_meanconf0.7", "confidence", "2+ steps with mean confidence >= 0.7", 4995, "dynamics_appendix.tex:45", ""),
    ("head_files", "clusters", "distinct files of the headline proofs", 2116, "review_checks.tex:104", ""),
    ("head_namespaces", "clusters", "distinct theorem namespaces (name minus last part)", 2387, "review_checks.tex:105", ""),
    ("head_folders", "clusters", "distinct top-level folders (.lake counts as one)", 30, "clustered.csv", ""),
    ("head_in_meta", "file metadata", "headline proofs whose file is in mathlib_files (4,447 files)", 7651, "lemma_reuse_history.tex:229", ""),
    ("suggest_proofs", "held-out folds", "headline proofs in hashed-file folds 1-4", 6227, "suggest_appendix.tex:22", ""),
    ("suggest_moves", "held-out folds", "their moves", 66366, "suggest_appendix.tex:22", ""),
    ("suggest_switches", "held-out folds", "their switches", 7278, "suggest_appendix.tex:23", ""),
    ("premise_ld_ge2", "cited-lemma, variant premise", "LeanDojo proofs (all splits) with 2+ labelled steps", 16298, "experiments.tex:138,197; confound.tex:95", "see note e"),
    ("premise_pilot_ge2", "cited-lemma, variant premise", "pilot proofs with 2+ labelled steps", 6662, "\\resSwitchPremiseProofs; experiments.tex:192", "see notes e, f"),
    ("premise_cov_ld", "cited-lemma, variant premise", "% of all LeanDojo steps with a label", 32.6, "\\resSwitchPremiseCoverage; experiments.tex:193", "see note f"),
    ("premise_cov_pilot", "cited-lemma, variant premise", "% of pilot steps with a label", 29.9, "not printed", "see note f"),
    ("premise_strict_ld_ge2", "cited-lemma, variant strict", "LeanDojo proofs with 2+ labelled steps", 10199, "lemma_reuse_history.tex:76,112", "see note d"),
    ("premise_strict_ld_ge2_in_meta", "cited-lemma, variant strict", "... whose file is in mathlib_files", 10198, "lemma_reuse_history.tex:191", "see note d"),
    ("premise_strict_pilot_ge2", "cited-lemma, variant strict", "pilot proofs with 2+ labelled steps", 4777, "not printed", ""),
    ("premise_glue_ld_ge2", "cited-lemma, variant glue", "LeanDojo proofs with 2+ labelled steps", 18717, "not printed", ""),
    ("premise_folder_ld_ge2", "cited-lemma, variant folder", "LeanDojo proofs with 2+ labelled steps", 15746, "not printed", ""),
    ("premise_carry_ld_ge2", "cited-lemma, variant carry", "LeanDojo proofs with 2+ labelled steps", 24240, "not printed", ""),
    ("head_with_premise", "consensus x cited-lemma", "headline proofs with 2+ steps that carry both a consensus and a cited-lemma label", 5664, "review_checks.tex:210", "see note e"),
]

R = "results/"
TRACED = [
    ("nested_kept", "projects comparison", "headline proofs still 8+ tactics once nested blocks count once",
     ("json", R + "robustness/projects_compare/summary.json", ["projects", "mathlib", "main", "proofs"]), 7578, "experiments.tex:236,270; projects_like_appendix.tex:18", ""),
    ("coarse6", "label variants", "proofs with 2+ consensus steps after merging into 6 coarse groups",
     ("csv", R + "review2/coherence_checks/variants.csv", ({"variant": "Coarse 6 groups"}, "n_proofs")), 8185, "appendix.tex:151", ""),
    ("merge10", "label variants", "same after merging the 10 most confused pairs",
     ("csv", R + "review2/coherence_checks/variants.csv", ({"variant": "Merge top-10 pairs"}, "n_proofs")), 8143, "appendix.tex:152", ""),
    ("retrieval_proofs", "retrieval eval", "proofs of folds 1-4 with a step citing a corpus lemma",
     ("json", R + "robustness/retrieval_check/summary.json", ["eval", "proofs"]), 4889, "retrieval_appendix.tex:13", ""),
    ("retrieval_steps", "retrieval eval", "their evaluation steps",
     ("json", R + "robustness/retrieval_check/summary.json", ["eval", "steps"]), 15322, "retrieval_appendix.tex:13,22", ""),
    ("embed_proofs", "step embedding", "random train proofs, 8+ tactics, file with an area (seed 0)",
     ("json", R + "step-embed/metrics.json", ["n_proofs"]), 4000, "step_embedding.tex:7", "see note k"),
    ("embed_steps", "step embedding", "their steps",
     ("json", R + "step-embed/metrics.json", ["n_steps"]), 60601, "step_embedding.tex:7", ""),
    ("far_pairs", "expert sample", "far pairs (lag 3-10) sharing a proof and content cell with an adjacent pair",
     ("json", "data/expert/population.json", ["n_far_pairs_matched"]), 160164, "expert_appendix.tex:10-11 (29,426 + 130,738)", ""),
    ("third_proofs", "third judge", "subsample a third judge labelled",
     ("json", R + "robustness/judge_switch/summary.json", ["third", "proofs"]), 125, "judge_switch_replication.tex:20", ""),
    ("third_switches", "third judge", "Claude switches on those proofs",
     ("json", R + "robustness/judge_switch/summary.json", ["third", "switches"]), 312, "experiments.tex:23", ""),
    ("glm_proofs", "third judge, GLM", "proofs all three judges labelled",
     ("json", R + "robustness/judge_switch/summary.json", ["third", "propensity", 2, "proofs"]), 96, "judges_ai_human.tex:30", ""),
    ("glm_steps", "third judge, GLM", "their steps",
     ("json", R + "robustness/judge_switch/summary.json", ["third", "propensity", 2, "steps"]), 1365, "judges_ai_human.tex:30", ""),
    ("ctl_every_run_proofs", "shuffled-order control", "sampled proofs with consensus steps in every run",
     ("json", R + "robustness/judge/summary.json", ["shuffled", 0, "proofs"]), 257, "experiments.tex:99, review_checks.tex:130,202", "see note g"),
    ("ctl_every_run_steps", "shuffled-order control", "their steps",
     ("json", R + "robustness/judge/summary.json", ["shuffled", 0, "steps"]), 2763, "not printed", "same number as the regression's 2,763 proofs, unrelated"),
    ("ctl_haiku_proofs", "shuffled-order control", "proofs Haiku labelled in every run",
     ("json", R + "robustness/judge/summary.json", ["shuffled", 2, "proofs"]), 280, "not printed", "see note g"),
    ("ctl_sample", "shuffled-order control", "sampled pilot proofs (Sonnet labelled all)",
     ("json", R + "robustness/judge/summary.json", ["shuffled", 4, "proofs"]), 300, "not printed", "see note g"),
    ("regression_proofs", "lag-band regression", "proofs with both switches and stays among lag-band pairs",
     ("json", R + "review3/confound/summary.json", ["regression", "n_proofs"]), 2763, "confound.tex:72", ""),
    ("hazard_d1", "return hazard", "steps at risk one step away from home (not proofs)",
     ("json", R + "robustness/area_dynamics/summary.json", ["return_hazard", "1", "n"]), 4220, "dynamics_appendix.tex:21", "see note c"),
    ("hazard_d4", "return hazard", "steps at risk four steps away",
     ("json", R + "robustness/area_dynamics/summary.json", ["return_hazard", "4", "n"]), 997, "dynamics_appendix.tex:21", "see note c"),
    ("hazard_d5plus", "return hazard", "steps at risk five or more steps away",
     ("json", R + "robustness/area_dynamics/summary.json", ["return_hazard", "5", "n"]), 3096, "not printed", "see note c"),
]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repro", default=str(ROOT / "data/repro"))
    ap.add_argument("--out", default=str(ROOT / "results/data_flow"))
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    N = rebuild(Path(args.repro))
    rows = []
    for key, stage, filt, paper, where, note in REBUILT:
        v = N[key]
        rows.append(dict(id=key, kind="rebuilt", stage=stage, filter=filt, value=v, expected=paper,
                         match=abs(float(v) - float(paper)) < 1e-9, paper_location=where, note=note,
                         source="data/repro"))
    for key, stage, filt, (kind, path, sel), paper, where, note in TRACED:
        p = ROOT / path
        v = None
        if p.exists():
            if kind == "csv":
                v = get_csv(p, *sel)
            elif sel:
                v = get_key(p, sel)
        rows.append(dict(id=key, kind="traced", stage=stage, filter=filt, value=v if v is not None else "",
                         expected=paper, match="" if v is None else abs(float(v) - float(paper)) < 1e-9,
                         paper_location=where, note=note, source=path))
    df = pd.DataFrame(rows)
    for c in ("value", "expected"):
        df[c] = pd.Series([int(x) if isinstance(x, (int, float)) and float(x).is_integer() else x for x in df[c]], dtype=object)
    df.to_csv(out / "counts.csv", index=False)
    (out / "rebuilt.json").write_text(json.dumps({k: (v if not hasattr(v, "item") else v.item()) for k, v in N.items()},
                                                 indent=1))
    bad = df[df.match.astype(str) == "False"]
    print(f"{len(df)} counts, {int((df.match.astype(str) == 'True').sum())} match, {len(bad)} differ")
    if len(bad):
        print(bad[["id", "value", "expected"]].to_string(index=False))


if __name__ == "__main__":
    main()
