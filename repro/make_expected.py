#!/usr/bin/env python3
"""Write repro/expected.json: the numbers the rebuild is checked against, read from results/.

    python repro/make_expected.py                    # reference = the committed results/
    python repro/make_expected.py --reference DIR    # another folder in the results/ layout

Each check names the paper's printed value and where it appears, the file and key that hold it, a
tolerance and whether a fast rebuild can check it.  Reference values are read from the reference
folder (the committed results that the paper was written from), never typed by hand, so changing a
result means rerunning this script and reviewing the diff of expected.json.  Point estimates get a
tight tolerance (they do not depend on resampling); interval ends, which move with the number of
bootstrap draws and the platform's random streams, get 0.01 and are checked only in full runs.
Entries marked ``optional`` belong to stages that need LeanDojo itself (``--leandojo``) and are
skipped when their key is absent.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from check_numbers import value_of  # noqa: E402

CF = "review3/confound/summary.json"
CC = "review2/coherence_checks/summary.json"
BL = "review2/bridge_lemmas/summary.json"
CFR = "review2/context_free/summary.json"
CAL = "review3/calibration/summary.json"
AVH = "review3/ai_vs_human/comparison.csv"
AIH = "ai_human_source/ai_human.json"
SE = "step-embed/metrics.json"
HC = "robustness/headline/summary.json"
POINT, CI = 1e-3, 1e-2
HEADLINE = {"name": "Consensus (headline)"}
LA = ["sources", "premise_proxy", "comparison", "length_adjusted"]


def j(cid, paper, where, file, path, tol=POINT, fast=True, optional=False):
    return {"id": cid, "paper": paper, "where": where, "file": file, "path": path, "tol": tol, "fast": fast,
            **({"optional": True} if optional else {})}


def c(cid, paper, where, file, row, column, tol=POINT, fast=True, known_drift=None):
    e = {"id": cid, "paper": paper, "where": where, "file": file, "csv": row, "column": column, "tol": tol,
         "fast": fast}
    if known_drift:
        e["known_drift"] = known_drift
    return e


# The committed review3/ai_vs_human rows were written on Dec 1, before the nested-parent heuristic moved
# into case_study.nested_parents (Dec 4-6).  The current code drops a slightly different set of steps, so
# the denested AI rows come out a little different (NS 0.92 vs 0.90, Euler 0.94 vs 0.95).
DENEST = ("committed row predates the Dec 4-6 change to the nested-parent heuristic; current code keeps "
          "fewer denested proofs. Rerun ai_vs_human and update the paper, then make_expected.py")


CHECKS = [
    # --- robustness: specification curve (robustness thread, results/robustness/headline) ---------------
    j("spec_curve_median", "0.849", "Sec. 4, App. review checks", HC, ["spec_summary", "median"]),
    j("spec_curve_share_below_1", "99.8%", "Sec. 4, App. review checks", HC, ["spec_summary", "share_below_1"]),
    j("headline_mh_odds_ratio", "0.789", "App. review checks", HC, ["checks", "headline", "mh_or"]),
    # --- headline coherence (confound) -------------------------------------------------------------
    j("coherence_rho_wp_all3", "0.90", "abstract, intro, Sec. 4, App. confound", CF,
      ["matched", "consensus@all3", "ratio_wp"]),
    j("coherence_rho_wp_all3_lo", "0.87", "abstract, Sec. 4", CF, ["matched", "consensus@all3", "ratio_wp_ci", 0],
      CI, fast=False),
    j("coherence_rho_wp_all3_hi", "0.92", "abstract, Sec. 4", CF, ["matched", "consensus@all3", "ratio_wp_ci", 1],
      CI, fast=False),
    j("coherence_rho_wp_cosine", "0.83", "Sec. 4, discussion", CF, ["matched", "consensus", "ratio_wp"]),
    j("coherence_pooled_cosine", "0.78", "App. confound", CF, ["matched", "consensus", "ratio_pooled"]),
    j("coherence_haiku_all3", "0.85", "Sec. 4", CF, ["matched", "haiku@all3", "ratio_wp"]),
    j("coherence_sonnet_all3", "0.87", "Sec. 4", CF, ["matched", "sonnet@all3", "ratio_wp"]),
    j("least_similar_bin", "0.94", "Sec. 4, App. confound", CF, ["bins", 0, "ratio_wp"]),
    j("naive_ratio_least_similar_bin", "1.07", "App. confound", CF, ["bins", 0, "naive_ratio"]),
    j("folders_holm_below_1", "14 of 18", "Sec. 4", CF, ["folder_summary", "holm_below_05"], 0),
    j("tactic_control_all3", "0.99", "Sec. 4", CF, ["matched", "control:tactic@all3", "ratio_wp"]),
    j("premise_pilot", "1.00", "App. confound", CF, ["matched", "premise_pilot", "ratio_wp"]),
    j("structural_moves", "0.885", "App. confound", CF, ["matched", "real_moves:structural", "ratio_wp"]),
    j("classifier_control_all3", "0.96", "Sec. 4", CF, ["matched", "control:classifier@all3", "ratio_wp"],
      fast=False),
    j("calibrated_all3", "0.94", "abstract, Sec. 4", CF, ["calibrated", "judge/classifier@all3", "ratio"],
      fast=False),
    j("regression_standardised", "0.830", "App. confound", CF, ["regression", "standardised_ratio_1_vs_5_10"],
      fast=False),
    j("premise_leandojo", "1.02", "Sec. 4, App. confound", CF, ["matched", "premise_leandojo@all3", "ratio_wp"],
      fast=False, optional=True),
    # --- coherence checks (review 2) -----------------------------------------------------------------
    j("shuffle_ratio_consensus", "0.71", "App. review checks, discussion (29%)", CC,
      ["variants", HEADLINE, "result", "ratio"]),
    j("has_switch_consensus", "35.9%", "intro, Sec. 4", CC, ["variants", HEADLINE, "result", "has_switch"]),
    j("judge_switch_rate", "0.115", "Sec. 4", CC, ["variants", HEADLINE, "result", "switch_rate"]),
    j("noise_rate_epsilon", "0.147", "App. formal", CC, ["reproduction", "noise_rate"]),
    # --- bridge lemmas -------------------------------------------------------------------------------
    j("strict_premise_judge_agreement", "78.4%", "App. review checks", BL,
      ["variants", "strict", "validation", "judge_vs_premise", "accuracy", "est"]),
    j("strict_premise_judge_kappa", "0.763", "App. review checks", BL,
      ["variants", "strict", "validation", "judge_vs_premise", "kappa", "est"]),
    j("coupling_odds_ratio", "7.34", "App. review checks", BL,
      ["variants", "strict", "coupling", "all_pairs", "odds_ratio", "est"], 1e-2),
    j("bridge_gini", "0.830", "App. review checks", BL, ["variants", "strict", "concentration", "cross", "gini"]),
    j("premise_loss_k0", "33.1%", "App. review checks, discussion", BL,
      ["variants", "strict", "retrieval", "goal", "k", "0", "share_steps_losing_premise", "est"]),
    # --- context-free controls -----------------------------------------------------------------------
    j("classifier_accuracy_full", "0.75", "App. review checks", CFR, ["classifier_scores", "judge_full", "accuracy"]),
    j("classifier_label_ratio", "0.69", "App. review checks", CFR, ["attenuation", "classifier_ratio"]),
    j("premise_judge_agreement", "60%", "Sec. 4, App. review checks", CFR, ["attenuation", "premise", "agreement"]),
    j("judge_through_premise_confusion", "0.99", "Sec. 4", CFR,
      ["attenuation", "premise", "judge_through_premise_confusion"]),
    j("pairs_auroc_within", "0.64", "App. review checks", CFR, ["pairs", "headline", "auroc_within"]),
    # --- AI-written vs human-written ------------------------------------------------------------------
    c("ns_denested_rho_wp", "0.90", "App. judges and AI vs human", AVH,
      {"case": "navier_stokes", "extraction": "exact_denested", "labels": "premise"}, "rho_wp_all3", known_drift=DENEST),
    c("euler_denested_rho_wp", "0.95", "App. judges and AI vs human", AVH,
      {"case": "euler", "extraction": "exact_denested", "labels": "premise"}, "rho_wp_all3", known_drift=DENEST),
    c("ns_denested_shuffle_ratio", "0.95", "App. judges and AI vs human", AVH,
      {"case": "navier_stokes", "extraction": "exact_denested", "labels": "premise"}, "switch_ratio_shuffle", known_drift=DENEST),
    c("euler_denested_shuffle_ratio", "0.95", "App. judges and AI vs human", AVH,
      {"case": "euler", "extraction": "exact_denested", "labels": "premise"}, "switch_ratio_shuffle", known_drift=DENEST),
    j("aih_ratio_ai", "0.96", "Sec. 4", AIH, LA + ["ai", "ratio"]),
    j("aih_ratio_human", "0.97", "Sec. 4", AIH, LA + ["human", "ratio"]),
    j("aih_difference", "-0.010", "Sec. 4", AIH, LA + ["ratio_difference"]),
    j("aih_difference_ci90_lo", "-0.030", "Sec. 4", AIH, LA + ["ratio_difference_ci90", 0], CI, fast=False),
    j("aih_difference_ci90_hi", "0.008", "Sec. 4", AIH, LA + ["ratio_difference_ci90", 1], CI, fast=False),
    # --- calibration (full run only, ~3 h) -----------------------------------------------------------
    j("calibration_classifier_control", "0.957", "Sec. 4, App. confound", CAL,
      ["classifier_control", "rho_wp_all3"], CI, fast=False),
    # --- step embedding (needs LeanDojo) -------------------------------------------------------------
    j("step_embed_goal_purity", "68%", "App. step embedding", SE, ["views", "goal_state", "purity"],
      CI, fast=False, optional=True),
    j("step_embed_kmeans_nmi", "0.51", "App. step embedding", SE, ["views", "goal_state", "kmeans100_nmi"],
      CI, fast=False, optional=True),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--reference", default=str(ROOT / "results"))
    ap.add_argument("--out", default=str(Path(__file__).with_name("expected.json")))
    a = ap.parse_args(argv)
    ref = Path(a.reference)
    out, missing = [], []
    for e in CHECKS:
        v, err = value_of(e, ref)
        if v is None:
            missing.append(f"{e['id']}: {e['file']} {err}")
            continue
        out.append({**e, "value": round(v, 6)})
    doc = {"note": "Written by repro/make_expected.py from the committed results/; do not edit by hand.",
           "checks": out}
    Path(a.out).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(f"{len(out)} checks written to {a.out}")
    for m in missing:
        print("  no reference value:", m)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
