"""Judge checks from the Mac results (no API call): every judge on the gold set, and the shuffled-order
control in the headline metric.

    python -m markov_lean.judge_checks --gold-labels results/gold --gold data/gold/msc_gold.csv \\
        --control results/context_control/claude/labels.parquet \\
        --labels data/pilot3/judge_labels.parquet --steps data/pilot3/sample_steps.parquet --out results/judge_checks

1. **Every judge before selection** (reviewer bank C3-C5): each judge that labelled the gold set (Claude Haiku
   and Sonnet, Qwen 2.5 7B with both prompts, MiniMax, Mistral Large, Nemotron, Step, GLM), scored by
   ``judge_accuracy.score_judge`` on its proof-level labels of strict problems: accuracy, balanced accuracy,
   per-class recall (one column per gold class), and Cohen's kappa with Haiku and with Sonnet on the problems
   both labelled. Reported on every problem the judge labelled and on the 176 problems every NIM judge saw.
   Intervals resample problems.
2. **Shuffled-order control** (D3): the 300-proof control in which Claude Haiku and Sonnet labelled each proof's
   steps in a shuffled order (``results/context_control/claude``). The within-proof matched ratio of the
   headline (all3 cells, adjacent = lag 1, far = lags 3-10, true step order) on the steps labelled in every
   condition compared, for production ordered labels, a fresh ordered run and the shuffled run; the paired
   difference (shuffled minus ordered) resamples the same proofs. If the judges' coherence came from smoothing
   along the order they read, the shuffled ratio would rise toward 1.

Outputs ``REPORT.md``, ``summary.json``, ``gold_judges.csv``, ``gold_per_class.csv``, ``shuffled_control.csv``.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import gold as G
from . import judge_accuracy as JA
from .headline_checks import KEY, PairSet, _jsonable, boot_weights, wp
from .bridges import read_table
from .confound import build_matrices

HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
SHORT = {HAIKU: "Claude Haiku 5.5", SONNET: "Claude Sonnet 5.5", "ollama/qwen2.5:7b-instruct": "Qwen 2.5 7B",
         "ollama/qwen2.5:7b-instruct@v2": "Qwen 2.5 7B (prompt v2)", "nim/minimaxai/minimax-m3.1-flash": "MiniMax M3.1 Flash",
         "nim/mistralai/mistral-large-4-1t-a52b": "Mistral Large 4", "nim/nvidia/nemotron-3.5-super-vl-120b-a12b": "Nemotron 3.5 Super",
         "nim/stepfun-ai/step-5-preview": "Step 5 (preview)", "nim/z-ai/glm-5.3-flash": "GLM 5.3 Flash"}


def q(b):
    b = np.asarray(b, float)
    b = b[np.isfinite(b)]
    return [float(np.quantile(b, 0.025)), float(np.quantile(b, 0.975))] if len(b) else [np.nan, np.nan]


def kappa(a, b, w=None):
    a, b = np.asarray(a, object), np.asarray(b, object)
    w = np.ones(len(a)) if w is None else w
    cats = sorted(set(a) | set(b))
    po = (w * (a == b)).sum() / w.sum()
    pe = sum(((w * (a == c)).sum() / w.sum()) * ((w * (b == c)).sum() / w.sum()) for c in cats)
    return float((po - pe) / (1 - pe)) if pe < 1 else np.nan


# --------------------------------------------------------------------------- 1. gold


def gold_judges(label_root: Path, gold_csv: Path, *, n_boot: int, seed: int):
    files = sorted(label_root.glob("**/labels.parquet"))
    labels = JA.clean_labels(pd.concat([pd.read_parquet(f) for f in files], ignore_index=True))
    labels = labels.drop_duplicates(["judge", "proof_id", "step"], keep="last")
    gold = G.select_split(G.read_gold(gold_csv), "all")
    pl = JA.problem_labels(labels)
    pl = pl[pl.proof_id.isin(set(gold.id))]
    strict = gold[gold.status == "strict"].set_index("id")
    nim_sets = [set(pl.proof_id[pl.judge == j]) for j in pl.judge.unique() if j.startswith("nim/")]
    common = set.intersection(*nim_sets) & set(strict.index) if nim_sets else set()
    rows, per_class = [], []
    rng = np.random.default_rng(seed)
    ref = {r: pl[pl.judge == r].set_index("proof_id").pred for r in (HAIKU, SONNET)}
    for i, j in enumerate(sorted(pl.judge.unique(), key=lambda x: (not x.startswith("claude"), x))):
        pj = pl[pl.judge == j]
        for scope, keep in (("all labelled", None), ("common NIM set", common)):
            sub = pj if keep is None else pj[pj.proof_id.isin(keep)]
            if not len(sub):
                continue
            sc = JA.score_judge(sub, gold, n_boot, seed + 7 * i)
            st = sc["strict"]
            row = {"judge": SHORT.get(j, j), "judge_id": j, "scope": scope, "strict_problems": st.get("n", 0),
                   "accuracy": st.get("accuracy"), "accuracy_ci": st.get("accuracy_ci"),
                   "balanced_accuracy": st.get("balanced_accuracy"), "balanced_ci": st.get("balanced_accuracy_ci"),
                   "macro_f1": st.get("macro_f1"), "coverage": sc["coverage"]}
            s = sub.set_index("proof_id").pred
            s = s[s.index.isin(strict.index)]
            for r, name in ((HAIKU, "kappa_haiku"), (SONNET, "kappa_sonnet")):
                if r == j:
                    continue
                both = s.index.intersection(ref[r].index)
                a, b = s.loc[both].fillna("").to_numpy(object), ref[r].loc[both].fillna("").to_numpy(object)
                if len(both) < 10:
                    continue
                W = rng.multinomial(len(both), np.full(len(both), 1 / len(both)), size=n_boot)
                row[name] = kappa(a, b)
                row[name + "_ci"] = q([kappa(a, b, w) for w in W])
                row[name.replace("kappa", "agree")] = float((a == b).mean())
            rows.append(row)
            for c, v in st.get("per_class", {}).items():
                per_class.append({"judge": SHORT.get(j, j), "scope": scope, "msc": c, "title": v["title"], "n": v["n"],
                                  "recall": v["recall"], "recall_ci": v["recall_ci"], "precision": v["precision"]})
    return pd.DataFrame(rows), pd.DataFrame(per_class), len(common)


# --------------------------------------------------------------------------- 2. shuffled control


def shuffled_control(control: Path, labels: Path, steps: Path, *, n_boot: int, seed: int, log=print) -> pd.DataFrame:
    st = read_table(steps)[["proof_id", "step", "file_path", "tactic", "state_before", "theorem"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    c = pd.read_parquet(control)
    prod = pd.read_parquet(labels)
    prod = prod[prod.proof_id.astype(str).isin(set(c.proof_id.astype(str)))].assign(
        judge=lambda d: d.judge.astype(str) + "#production")
    lab = pd.concat([c, prod], ignore_index=True)
    lab["proof_id"] = lab.proof_id.astype(str)
    lab = lab[lab.step >= 0]
    wide = lab.pivot_table(index=KEY, columns="judge", values="msc", aggfunc="first")
    wide = st[KEY].merge(wide.reset_index(), on=KEY, how="left")
    log("building matrices for the control")
    M = build_matrices(st, log)
    conds = {"production": "#production", "fresh ordered": "#ordered", "shuffled": "#shuffled"}
    def col(judge, cond):
        k = f"{judge}{conds[cond]}"
        return wide[k] if k in wide else pd.Series([None] * len(wide))
    rows = []
    for judge in ("consensus", HAIKU, SONNET):
        def lab_of(cond):
            if judge != "consensus":
                return col(judge, cond)
            h, s = col(HAIKU, cond), col(SONNET, cond)
            return h.where(h == s)
        L = {k: lab_of(k) for k in conds}
        both = np.logical_and.reduce([v.notna().to_numpy() for v in L.values()])
        sets = {k: PairSet(st, v.where(both), M, 10) for k, v in L.items()}
        P = sets["shuffled"].P
        W = boot_weights(P, n_boot, seed)
        res = {}
        for k, ps in sets.items():
            pr = ps.pr
            assert pr.P == P
            m = pr.lag <= 10
            res[k] = wp(pr.switch[m], pr.lag[m] == 1, pr.lag[m] >= 3, ps.cells("all3", m), pr.proof[m], P, W)
        for k in ("production", "fresh ordered"):
            A1, _, F1 = res["shuffled"]["_parts"]
            A0, _, F0 = res[k]["_parts"]
            b = (W @ A1) / (W @ F1) - (W @ A0) / (W @ F0)
            rows.append({"judge": "Claude consensus" if judge == "consensus" else SHORT[judge], "ordered_from": k,
                         "proofs": P, "steps": int(both.sum()),
                         "adjacent_matched": res[k]["n_adjacent_matched"],
                         "ordered": res[k]["ratio"], "ordered_ci": [res[k]["lo"], res[k]["hi"]],
                         "shuffled": res["shuffled"]["ratio"], "shuffled_ci": [res["shuffled"]["lo"], res["shuffled"]["hi"]],
                         "shuffled_minus_ordered": res["shuffled"]["ratio"] - res[k]["ratio"], "difference_ci": q(b)})
        log(f"  {judge}: ordered {res['production']['ratio']:.3f} shuffled {res['shuffled']['ratio']:.3f}")
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- report


def f3(x):
    return "" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:.3f}"


def iv(c):
    return "" if not isinstance(c, (list, tuple)) else f"[{f3(c[0])}, {f3(c[1])}]"


def markdown(S, g, pc, sc) -> str:
    L = ["# Judge checks: every judge on the gold set, and the shuffled-order control", "", S["inputs"], "",
         "## 1. Every judge before selection (C3-C5)", "",
         f"Proof-level labels on strict gold problems; 'common NIM set' is the {S['common']} strict problems every NIM judge "
         "labelled. Kappa is with each Claude judge on the strict problems both labelled.", "",
         "| judge | scope | problems | accuracy [95% CI] | balanced accuracy [95% CI] | macro-F1 | kappa with Haiku [95% CI] | kappa with Sonnet [95% CI] |",
         "|---|---|---|---|---|---|---|---|"]
    for _, r in g.iterrows():
        L.append(f"| {r.judge} | {r.scope} | {r.strict_problems} | {f3(r.accuracy)} {iv(r.accuracy_ci)} | "
                 f"{f3(r.balanced_accuracy)} {iv(r.balanced_ci)} | {f3(r.macro_f1)} | "
                 f"{f3(r.get('kappa_haiku'))} {iv(r.get('kappa_haiku_ci'))} | {f3(r.get('kappa_sonnet'))} {iv(r.get('kappa_sonnet_ci'))} |")
    t = pc[pc.scope == "common NIM set"]
    if len(t):
        piv = t.pivot_table(index="judge", columns="msc", values="recall")
        n = t.drop_duplicates("msc").set_index("msc").n
        L += ["", "Per-class recall on the common NIM set (columns: gold MSC class, problems):", "",
              "| judge | " + " | ".join(f"{c} ({int(n[c])})" for c in piv.columns) + " |",
              "|---|" + "---|" * len(piv.columns)]
        for j, r in piv.iterrows():
            L.append(f"| {j} | " + " | ".join("" if not np.isfinite(v) else f"{v:.2f}" for v in r) + " |")
    L += ["", "## 2. Shuffled-order control in the headline metric (D3)", "",
          "300 proofs; Haiku and Sonnet labelled each proof's steps in a shuffled order. Matched ratio rho_wp (all3 "
          "cells, lag 1 vs lags 3-10, true step order) on the steps labelled in all three conditions; the difference "
          "resamples the same proofs. Near-zero differences say the coherence is in the steps, not in the reading order.", "",
          "| judge | ordered labels | proofs | steps | adjacent pairs matched | rho_wp ordered [95% CI] | rho_wp shuffled [95% CI] | shuffled - ordered [95% CI] |",
          "|---|---|---|---|---|---|---|---|"]
    for _, r in sc.iterrows():
        L.append(f"| {r.judge} | {r.ordered_from} | {r.proofs} | {r.steps} | {r.adjacent_matched} | {f3(r.ordered)} "
                 f"{iv(r.ordered_ci)} | {f3(r.shuffled)} {iv(r.shuffled_ci)} | {r.shuffled_minus_ordered:+.3f} {iv(r.difference_ci)} |")
    L += ["", "The raw shuffle-ratio comparison of the same control is in `results/context_control/claude/REPORT.md`.",
          "", f"Total time {S['seconds']:.0f} s."]
    return "\n".join(L) + "\n"


def run(gold_labels, gold_csv, control, labels, steps, out, *, n_boot=2000, seed=0, log=print):
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    g, pc, n_common = gold_judges(Path(gold_labels), Path(gold_csv), n_boot=n_boot, seed=seed)
    g.to_csv(out / "gold_judges.csv", index=False)
    pc.to_csv(out / "gold_per_class.csv", index=False)
    log("gold done")
    sc = shuffled_control(Path(control), Path(labels), Path(steps), n_boot=n_boot, seed=seed, log=log)
    sc.to_csv(out / "shuffled_control.csv", index=False)
    S = {"seed": seed, "n_boot": n_boot, "common": n_common, "seconds": time.time() - t0,
         "inputs": f"Gold labels under `{gold_labels}` scored against `{gold_csv}`; control labels `{control}` with the "
                   f"production labels `{labels}` and steps `{steps}`. {n_boot} bootstrap resamples, seed {seed}. No API call.",
         "gold": g.to_dict("records"), "per_class": pc.to_dict("records"), "shuffled": sc.to_dict("records")}
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S, g, pc, sc))
    log(f"done in {S['seconds']:.0f}s")
    return S


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--gold-labels", default="data/repro/gold")
    ap.add_argument("--gold", default="data/gold/msc_gold.csv")
    ap.add_argument("--control", default="data/repro/context_control/claude_labels.parquet")
    ap.add_argument("--labels", default="data/repro/pilot_judge_labels.parquet")
    ap.add_argument("--steps", default="data/repro/pilot_steps.parquet")
    ap.add_argument("--out", default="results/judge_checks")
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.gold_labels, a.gold, a.control, a.labels, a.steps, a.out, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
