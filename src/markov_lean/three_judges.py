"""Three-judge agreement for the paper: Haiku, Sonnet and one NVIDIA-hosted judge (`nim-judge`).

One command turns Thursday's NIM labels into the paper's agreement table and figure:

    python -m markov_lean.three_judges --run results/pilot3 --gold-labels results/gold/api/labels.parquet \\
        results/gold/nim

It reads

* the Claude judges' labels, ``<run>/judge/labels.parquet`` (``claude-haiku-*`` and ``claude-sonnet-*``);
* the NIM judge's labels, every ``labels.parquet`` under ``<run>/judge/nim/`` (``bench/`` is skipped; with
  several models, ``--nim-model`` picks one, else the one with the best gold accuracy, else the one with
  the most labelled proofs);
* optionally gold-set labels (``--gold-labels``: files or folders searched for ``labels.parquet``), scored
  with ``judge_accuracy`` exactly as ``markov-lean judge-accuracy`` scores them;

and writes, in ``--out`` (default ``results/three_judges``):

| file | what |
|---|---|
| ``three_judges.json`` | pairwise Cohen's kappa and Fleiss' kappa at step and proof level (``agreement``), gold accuracy per judge, the third-judge check |
| ``three_judges.md`` | the same as a report |

and in ``--paper`` (default ``paper/figures``): ``table_three_judges.tex`` (a tabular body for
``\\maybetable``) and ``three_judges.pdf`` / ``.png``.

All intervals are 95% percentile bootstraps over proofs (agreement) or problems (gold accuracy), from the
existing ``agreement`` and ``judge_accuracy`` code; nothing here is a new estimator.

**Third-judge check** (written down before the labels exist; ``configs/venue.yaml`` holds the numbers):
the NIM judge can stand as the paper's third judge when its strict gold accuracy is within
``max_gold_gap`` points of the best Claude judge and its step-level kappa with the Claude consensus is at
least ``min_kappa``. The check is reported, never enforced.

No API call and no refit. ``--synthetic`` writes the preview figure and table from synthetic labels.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import pandas as pd
import yaml

from . import agreement as A

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = Path("results/three_judges")
DEFAULT_PAPER = Path("paper/figures")
DEFAULT_VENUE = ROOT / "configs" / "venue.yaml"
CLAUDE_PREFIX = "claude-"
NIM_PREFIX = "nim/"


# --------------------------------------------------------------------------- inputs


def find_labels(paths: Sequence[str | Path]) -> list[Path]:
    """Files as given; folders searched recursively for ``labels.parquet`` (``bench`` folders skipped)."""
    out: list[Path] = []
    for p in paths:
        p = Path(p)
        if p.is_dir():
            out += sorted(q for q in p.rglob("labels.parquet") if "bench" not in q.relative_to(p).parts)
        elif p.exists():
            out.append(p)
    return list(dict.fromkeys(out))


def read_labels(paths: Sequence[str | Path]) -> pd.DataFrame:
    frames = []
    for p in paths:
        p = Path(p)
        df = pd.read_parquet(p) if p.suffix == ".parquet" else pd.read_csv(p, dtype={"msc": str})
        df = df[["proof_id", "step", "judge", "msc"]].copy()
        df["proof_id"] = df["proof_id"].astype(str)
        df["judge"] = df["judge"].astype(str)
        df["msc"] = df["msc"].astype(str)
        df["step"] = df["step"].astype("int64")
        frames.append(df)
    if not frames:
        return pd.DataFrame(columns=["proof_id", "step", "judge", "msc"])
    lab = pd.concat(frames, ignore_index=True)
    lab = lab[(lab["judge"] != A.CONSENSUS_JUDGE) & lab["msc"].notna() & ~lab["msc"].isin(["", "nan", "None"])]
    return lab.drop_duplicates(["proof_id", "step", "judge"])


def claude_judges(labels: pd.DataFrame) -> list[str]:
    js = sorted(j for j in labels["judge"].unique() if j.startswith(CLAUDE_PREFIX) and "#" not in j)
    # Haiku first, then Sonnet, then anything else, for a stable table order
    return sorted(js, key=lambda j: (0 if "haiku" in j else 1 if "sonnet" in j else 2, j))


def nim_judges(labels: pd.DataFrame) -> list[str]:
    """NIM judges; a ``#condition`` judge (``nim/<model>#shuffled`` of ``nim_context_control``) is a control
    condition, not a judge, and is skipped."""
    return sorted(j for j in labels["judge"].unique() if j.startswith(NIM_PREFIX) and "#" not in j)


def short_name(judge: str) -> str:
    """``claude-haiku-5-5`` -> ``Haiku``; ``nim/nvidia/nemotron-3.5-super`` -> ``nemotron-3.5-super``."""
    j = judge.split("@")[0]
    if j.startswith(CLAUDE_PREFIX):
        for fam in ("haiku", "sonnet", "opus"):
            if fam in j:
                return fam.capitalize()
        return j[len(CLAUDE_PREFIX):]
    if j.startswith(NIM_PREFIX):
        return j.split("/")[-1]
    return j


def pick_nim(nims: list[str], labels: pd.DataFrame, gold_rep: dict | None, requested: str | None) -> str | None:
    if not nims:
        return None
    if requested:
        hits = [j for j in nims if j == requested or j == NIM_PREFIX + requested or j.endswith("/" + requested)
                or requested in j]
        if not hits:
            raise SystemExit(f"--nim-model {requested!r} matches none of {nims}")
        return hits[0]
    if gold_rep:
        scored = [(gold_acc(gold_rep, j), j) for j in nims if j in gold_rep.get("judges", {})]
        scored = [s for s in scored if np.isfinite(s[0])]
        if scored:
            return max(scored)[1]
    counts = labels[labels["judge"].isin(nims)].groupby("judge")["proof_id"].nunique()
    return str(counts.idxmax())


def gold_acc(gold_rep: dict | None, judge: str, key: str = "accuracy") -> float:
    try:
        return float(gold_rep["judges"][judge]["strict"][key])
    except (KeyError, TypeError, ValueError):
        return float("nan")


def gold_ci(gold_rep: dict | None, judge: str, key: str = "accuracy") -> list[float]:
    try:
        return [float(x) for x in gold_rep["judges"][judge]["strict"][f"{key}_ci"]]
    except (KeyError, TypeError, ValueError):
        return [float("nan"), float("nan")]


def load_venue_config(path: str | Path | None = None) -> dict:
    p = Path(path) if path else DEFAULT_VENUE
    return yaml.safe_load(p.read_text()) if p.exists() else {}


# --------------------------------------------------------------------------- analysis


def consensus_kappa(labels: pd.DataFrame, claude: list[str], nim: str, n_boot: int, seed: int) -> dict:
    """Step-level kappa of the NIM judge against the Claude judges where they agree (their consensus)."""
    lab = labels[labels["step"] >= 0]
    w = A.wide_labels(lab, claude + [nim])
    if w.empty:
        return {"n": 0}
    agree = (w[claude].nunique(axis=1) == 1)
    w = w[agree]
    if w.empty:
        return {"n": 0}
    cons = w[claude[0]].rename("consensus")
    return A._pair_stats(cons, w[nim], w["proof_id"], n_boot, seed)


def third_judge_check(rep: dict, cfg: dict, matched: dict | None = None) -> dict:
    t = (cfg or {}).get("third_judge", {})
    max_gap = float(t.get("max_gold_gap", 0.05))
    min_kappa = float(t.get("min_kappa", 0.6))
    nim = rep.get("nim_judge")
    out: dict[str, Any] = {"max_gold_gap": max_gap, "min_kappa": min_kappa, "nim_judge": nim}
    if not nim:
        return {**out, "status": "pending", "reason": "no NIM labels"}
    g = rep.get("gold", {})
    best_claude = max((gold_acc(g, j) for j in rep["claude_judges"]), default=float("nan"))
    nim_acc = gold_acc(g, nim)
    if matched and np.isfinite(matched.get("best_claude", np.nan)) and np.isfinite(matched.get("nim", np.nan)):
        best_claude, nim_acc = matched["best_claude"], matched["nim"]
        out["gold_problems_matched"] = matched["problems"]
    k = rep.get("nim_vs_consensus", {}).get("kappa", float("nan"))
    out.update({"best_claude_gold_accuracy": best_claude, "nim_gold_accuracy": nim_acc,
                "gold_gap": best_claude - nim_acc if np.isfinite(best_claude) and np.isfinite(nim_acc) else None,
                "kappa_vs_consensus": k})
    checks = []
    if np.isfinite(best_claude) and np.isfinite(nim_acc):
        checks.append(best_claude - nim_acc <= max_gap)
    if np.isfinite(k):
        checks.append(k >= min_kappa)
    if not checks:
        out["status"] = "pending"
        out["reason"] = "no gold labels and no overlap with the Claude consensus"
    else:
        out["status"] = "pass" if all(checks) else "fail"
        out["complete"] = len(checks) == 2
        out["reason"] = ("gold accuracy and consensus kappa" if len(checks) == 2 else
                         "only one of gold accuracy / consensus kappa was available")
    return out


def matched_gold(gold_labels: pd.DataFrame | None, gold_table: pd.DataFrame | None, claude: list[str], nim: str,
                 n_boot: int, seed: int, eval_split: str = "all", cfg: dict | None = None) -> dict | None:
    """Gold accuracy of ``nim`` and of each Claude judge on the same problems (those ``nim`` labelled): the
    NIM runs label the balanced strict set only, the Claude judges every gold problem, so their accuracies
    over all their own problems are not comparable."""
    if gold_labels is None or gold_table is None or not len(gold_labels):
        return None
    if str(((cfg or {}).get("third_judge") or {}).get("gold_comparison", "matched")) != "matched":
        return None
    from . import judge_accuracy as JA

    claude = claude_judges(gold_labels) or claude
    ids = set(gold_labels.loc[gold_labels["judge"] == nim, "proof_id"].astype(str))
    if not ids:
        return None
    sub = gold_labels[gold_labels["proof_id"].astype(str).isin(ids)
                      & gold_labels["judge"].isin(claude + [nim])]
    try:
        r = JA.report(sub, gold_table, n_boot=n_boot, seed=seed, eval_split=eval_split)
    except ValueError:
        return None
    acc = {j: gold_acc(r, j) for j in r["judges"]}
    best = max((acc[j] for j in claude if j in acc and np.isfinite(acc[j])), default=float("nan"))
    return {"problems": len(ids), "accuracy": acc, "best_claude": best, "nim": acc.get(nim, float("nan"))}


def judge_checks(labels: pd.DataFrame, claude: list[str], rep: dict, cfg: dict, n_boot: int, seed: int,
                 gold_labels: pd.DataFrame | None = None, gold_table: pd.DataFrame | None = None,
                 eval_split: str = "all") -> dict:
    """The third-judge check for every NIM judge with pilot or gold labels, not only the one the tables
    use: the venue call (``markov_lean.venue``, most-judges rule of Dec 4) counts each NIM judge that passes
    it with both measures available. Gold accuracy is compared on the problems the NIM judge labelled."""
    gold_nims = [j for j in (rep.get("gold") or {}).get("judges", {}) if j.startswith(NIM_PREFIX) and "#" not in j]
    out = {}
    for i, nim in enumerate(sorted(set(nim_judges(labels)) | set(gold_nims))):
        sub: dict[str, Any] = {"claude_judges": claude, "nim_judge": nim, "gold": rep.get("gold", {})}
        if nim == rep.get("nim_judge") and "nim_vs_consensus" in rep:
            sub["nim_vs_consensus"] = rep["nim_vs_consensus"]
        elif len(claude) >= 2 and nim in set(labels["judge"]):
            sub["nim_vs_consensus"] = consensus_kappa(labels, claude, nim, n_boot, seed + 78 + i)
        m = matched_gold(gold_labels, gold_table, claude, nim, min(n_boot, 500), seed + 91 + i, eval_split, cfg)
        chk = third_judge_check(sub, cfg, matched=m)
        out[nim] = chk
    return out


def gold_gate(model: str, gold_paths: Sequence[str | Path], cfg: dict, n_boot: int = 300, seed: int = 0) -> int:
    """Quick gold-only check of one NIM model before its longer runs (scripts/nim_new_judges.sh): its strict
    gold accuracy against the best Claude judge on the same problems. Prints one line; exit code 0 when the
    gap is within ``third_judge.max_gold_gap``, 1 when not, 2 when there is nothing to score. The kappa half
    of the bar needs pilot labels and is checked later by the full ``three_judges`` run."""
    from . import gold as G

    lab = read_labels(find_labels(gold_paths))
    name = model if model.startswith(NIM_PREFIX) else NIM_PREFIX + model
    if not (lab["judge"] == name).any():
        print(f"gate {model}: no gold labels for {name}")
        return 2
    claude = claude_judges(lab)
    m = matched_gold(lab, G.read_gold(), claude, name, n_boot, seed,
                     cfg={**cfg, "third_judge": {**(cfg.get("third_judge") or {}), "gold_comparison": "matched"}})
    if not m or not np.isfinite(m["nim"]) or not np.isfinite(m["best_claude"]):
        print(f"gate {model}: could not score (Claude gold labels on its problems?)")
        return 2
    max_gap = float((cfg.get("third_judge") or {}).get("max_gold_gap", 0.05))
    gap = m["best_claude"] - m["nim"]
    ok = gap <= max_gap
    print(f"gate {model}: gold {100 * m['nim']:.1f}% vs best Claude {100 * m['best_claude']:.1f}% on the same "
          f"{m['problems']} problems, gap {100 * gap:.1f} points (max {100 * max_gap:.0f}): "
          f"{'passes' if ok else 'fails'}")
    return 0 if ok else 1


def analyse(labels: pd.DataFrame, gold_labels: pd.DataFrame | None = None, nim_model: str | None = None,
            n_boot: int = 1000, seed: int = 0, venue_cfg: dict | None = None,
            eval_split: str = "all") -> dict:
    claude = claude_judges(labels)
    gold_rep, gold_table = None, None
    if gold_labels is not None and len(gold_labels):
        from . import gold as G
        from . import judge_accuracy as JA

        gold_table = G.read_gold()
        try:
            gold_rep = JA.report(gold_labels, gold_table, n_boot=n_boot, seed=seed, eval_split=eval_split)
        except ValueError as exc:
            print(f"gold accuracy skipped: {exc}", file=sys.stderr)
    nim = pick_nim(nim_judges(labels), labels, gold_rep, nim_model)
    judges = claude + ([nim] if nim else [])
    rep: dict[str, Any] = {"claude_judges": claude, "nim_judge": nim, "judges": judges,
                           "nim_candidates": nim_judges(labels),
                           "settings": {"n_boot": n_boot, "seed": seed, "resampling_unit": "proof"}}
    if len(judges) >= 2:
        rep["agreement"] = A.judge_agreement(labels, judges, n_boot, seed)
    if nim and len(claude) >= 2:
        rep["nim_vs_consensus"] = consensus_kappa(labels, claude, nim, n_boot, seed + 77)
    if gold_rep is not None:
        rep["gold"] = {"settings": gold_rep["settings"], "judges": {
            j: {"coverage": r["coverage"], "n_labelled": r["n_labelled"],
                "strict": {k: v for k, v in r["strict"].items()
                           if k in ("n", "accuracy", "accuracy_ci", "macro_f1", "macro_f1_ci",
                                    "balanced_accuracy", "balanced_accuracy_ci", "majority_baseline_accuracy")},
                "family": {k: v for k, v in r.get("family", {}).items() if k in ("n", "accuracy", "accuracy_ci")}}
            for j, r in gold_rep["judges"].items()}}
    m = (matched_gold(gold_labels, gold_table, claude, nim, min(n_boot, 500), seed + 90, eval_split, venue_cfg)
         if nim else None)
    rep["third_judge"] = third_judge_check(rep, venue_cfg or {}, matched=m)
    rep["judge_checks"] = judge_checks(labels, claude, rep, venue_cfg or {}, n_boot, seed, gold_labels,
                                       gold_table, eval_split)
    return rep


# --------------------------------------------------------------------------- output


def _f(x, d=3):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "–"
    return f"{x:.{d}f}" if np.isfinite(x) else "–"


def _ci(ci, d=3):
    if not ci or len(ci) != 2:
        return ""
    return f"[{_f(ci[0], d)}, {_f(ci[1], d)}]"


def _pct(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "–"
    return f"{100 * x:.1f}" if np.isfinite(x) else "–"


def markdown(rep: dict) -> str:
    L = ["# Three-judge agreement", ""]
    if not rep.get("nim_judge"):
        L += ["No NIM labels found yet; the report covers the Claude judges only.", ""]
    L += [f"Judges: {', '.join(f'`{j}`' for j in rep['judges'])}.", ""]
    if rep.get("nim_candidates") and len(rep["nim_candidates"]) > 1:
        L += [f"NIM label sets found: {', '.join(rep['nim_candidates'])}; using `{rep['nim_judge']}`.", ""]
    if "agreement" in rep:
        L += [A.markdown({**rep["agreement"], "judges": rep["judges"]}).split("\n", 2)[2], ""]
    c = rep.get("nim_vs_consensus")
    if c and c.get("n"):
        L += [f"NIM judge against the Claude consensus (steps where Haiku and Sonnet agree): kappa "
              f"**{_f(c['kappa'])}** {_ci(c['kappa_ci95'])}, raw agreement {_f(c['raw_agreement'])}, "
              f"{c['n']} steps in {c['n_proofs']} proofs.", ""]
    g = rep.get("gold")
    if g:
        L += ["## Gold-set accuracy (strict problems)", "",
              "| judge | labelled | accuracy [95% CI] | macro-F1 | majority baseline |", "|---|---|---|---|---|"]
        for j, r in g["judges"].items():
            s = r["strict"]
            L.append(f"| {j} | {r['n_labelled']} | {_pct(s.get('accuracy'))}% {_ci([100 * x for x in s.get('accuracy_ci', [np.nan] * 2)], 1)} | "
                     f"{_f(s.get('macro_f1'))} | {_pct(s.get('majority_baseline_accuracy'))}% |")
        L.append("")
    t = rep["third_judge"]
    L += ["## Third-judge check", "",
          f"Status: **{t['status']}** ({t.get('reason', '')}). Rule: gold accuracy within "
          f"{100 * t['max_gold_gap']:.0f} points of the best Claude judge and step kappa with the Claude "
          f"consensus at least {t['min_kappa']}."]
    if t.get("nim_gold_accuracy") is not None:
        L.append(f"NIM gold accuracy {_pct(t.get('nim_gold_accuracy'))}%, best Claude "
                 f"{_pct(t.get('best_claude_gold_accuracy'))}%, kappa vs consensus {_f(t.get('kappa_vs_consensus'))}"
                 + (f" (gold on the same {t['gold_problems_matched']} problems)." if t.get("gold_problems_matched") else "."))
    L.append("")
    jc = rep.get("judge_checks") or {}
    if jc:
        L += ["## Every NIM judge (venue: most-judges rule)", "",
              "A NIM judge counts in the venue call when it passes both measures; the Claude consensus counts as one judge.", "",
              "| NIM judge | gold problems | gold accuracy | best Claude, same problems | gap | kappa vs consensus | counts |",
              "|---|---|---|---|---|---|---|"]
        for j, c in jc.items():
            counts = "yes" if c.get("status") == "pass" and c.get("complete") else f"no ({c.get('status')})"
            L.append(f"| {short_name(j)} | {c.get('gold_problems_matched', '–')} | {_pct(c.get('nim_gold_accuracy'))}% | "
                     f"{_pct(c.get('best_claude_gold_accuracy'))}% | {_f(c.get('gold_gap'))} | "
                     f"{_f(c.get('kappa_vs_consensus'))} | {counts} |")
        L.append("")
    return "\n".join(L)


def _tex(x, d=2):
    from .paper import tex_num

    return tex_num(x, d)


def _tex_ci(ci, d=2):
    if not ci or any(not np.isfinite(float(v)) for v in ci if v is not None) or None in ci:
        return ""
    return rf" {{\scriptsize[{_tex(ci[0], d)}, {_tex(ci[1], d)}]}}"


def _int(n) -> str:
    return f"{int(n):,}".replace(",", "{,}")


def _tex_name(j: str) -> str:
    from .paper import tex_escape

    return tex_escape(short_name(j))


def latex_table(rep: dict | None, preview: bool = False) -> str:
    """Tabular body: pairwise kappa at step and proof level, Fleiss' kappa, then gold accuracy per judge."""
    head = ["% Generated by `python -m markov_lean.three_judges`" + (" (preview: red dashes wait on a run)." if preview else "."),
            r"\begin{tabular}{lccc}", r"  \toprule",
            r"  & \multicolumn{2}{c}{Cohen's / Fleiss' $\kappa$} & Raw agreement \\",
            r"  \cmidrule(lr){2-3}",
            r"  Judges & Steps & Proofs & (steps) \\", r"  \midrule"]
    rows: list[str] = []
    if preview or rep is None or "agreement" not in rep:
        names = ["Haiku", "Sonnet", "NIM judge"]
        for a, b in [(0, 1), (0, 2), (1, 2)]:
            rows.append(rf"  {names[a]} vs {names[b]} & \tbd & \tbd & \tbd \\")
        rows.append(r"  All three (Fleiss) & \tbd & \tbd & \tbd \\")
        rows += [r"  \midrule", r"  & \multicolumn{3}{c}{Gold-set accuracy, strict problems (\%)} \\", r"  \midrule"]
        rows += [rf"  {n} & \multicolumn{{3}}{{c}}{{\tbd}} \\" for n in names]
    else:
        ag = rep["agreement"]
        step_pairs = {(p["a"], p["b"]): p for p in ag["step"]["common"].get("pairwise", [])}
        proof_pairs = {(p["a"], p["b"]): p for p in ag["proof"]["common"].get("pairwise", [])}
        for (a, b), p in step_pairs.items():
            q = proof_pairs.get((a, b), {})
            rows.append(rf"  {_tex_name(a)} vs {_tex_name(b)} & {_tex(p.get('kappa'))}{_tex_ci(p.get('kappa_ci95'))} & "
                        rf"{_tex(q.get('kappa'))}{_tex_ci(q.get('kappa_ci95'))} & {_tex(p.get('raw_agreement'))} \\")
        sc, pc = ag["step"]["common"], ag["proof"]["common"]
        if "fleiss_kappa" in sc:
            rows.append(rf"  All {len(rep['judges'])} (Fleiss) & {_tex(sc['fleiss_kappa'])}{_tex_ci(sc['fleiss_kappa_ci95'])} & "
                        rf"{_tex(pc.get('fleiss_kappa'))}{_tex_ci(pc.get('fleiss_kappa_ci95'))} & {_tex(sc.get('all_agree'))} \\")
        rows.append(rf"  \multicolumn{{4}}{{l}}{{\scriptsize Items labelled by every judge: {_int(sc['n'])} steps, "
                    rf"{_int(pc['n'])} proofs.}} \\")
        g = rep.get("gold")
        rows += [r"  \midrule", r"  & \multicolumn{3}{c}{Gold-set accuracy, strict problems (\%)} \\", r"  \midrule"]
        for j in rep["judges"]:
            acc, ci = gold_acc(g, j), gold_ci(g, j)
            cell = (rf"{_tex(100 * acc, 1)}{_tex_ci([100 * ci[0], 100 * ci[1]], 1)}" if np.isfinite(acc) else r"\tbd")
            rows.append(rf"  {_tex_name(j)} & \multicolumn{{3}}{{c}}{{{cell}}} \\")
    return "\n".join(head + rows + [r"  \bottomrule", r"\end{tabular}", ""])


JUDGE_MARKERS = ("o", "s", "^", "D", "v")


def judge_style(judges: list[str]) -> dict[str, dict]:
    """Claude judges in the red family, the NIM judge in blue; each judge also keeps its own marker."""
    from . import style as S

    reds = [S.COLORS["red"], S.COLORS["red_light"], S.COLORS["red_dark"]]
    out, k = {}, 0
    for i, j in enumerate(judges):
        if j.startswith(NIM_PREFIX):
            col = S.COLORS["blue"]
        else:
            col, k = reds[k % len(reds)], k + 1
        out[j] = {"color": col, "marker": JUDGE_MARKERS[i % len(JUDGE_MARKERS)]}
    return out


def figure(rep: dict):
    """A: step-level Cohen's kappa per pair. B: kappa per pair at step and proof level with 95% CIs.
    C: gold-set accuracy per judge with 95% CIs and the majority-class baseline (or, without gold labels,
    the NIM judge against steps where both Claude judges agree)."""
    from . import style as S

    import matplotlib.pyplot as plt
    import seaborn as sns

    judges = rep["judges"]
    names = ["NIM" if j.startswith(NIM_PREFIX) else short_name(j) for j in judges]
    disp = dict(zip(judges, names))
    js = judge_style(judges)
    n = len(judges)
    ag = rep.get("agreement", {})
    step_pw = ag.get("step", {}).get("common", {}).get("pairwise", [])
    proof_pw = {(p["a"], p["b"]): p for p in ag.get("proof", {}).get("common", {}).get("pairwise", [])}
    K = np.full((n, n), np.nan)
    np.fill_diagonal(K, 1.0)
    for p in step_pw:
        i, j = judges.index(p["a"]), judges.index(p["b"])
        K[i, j] = K[j, i] = p["kappa"]
    g = rep.get("gold")
    with S.context():
        fig, axes = plt.subplots(1, 3, figsize=(S.TEXT_WIDTH, 2.6), layout="constrained",
                                 gridspec_kw={"width_ratios": [1.0, 1.1, 1.0]})
        ax = axes[0]
        sns.heatmap(K, ax=ax, annot=True, fmt=".2f", vmin=0, vmax=1, cmap=S.seq_cmap(), square=False, cbar=False,
                    xticklabels=names, yticklabels=names, annot_kws={"size": 9}, linewidths=0.5, linecolor="white")
        ax.tick_params(axis="both", rotation=0, length=0)
        fl = ag.get("step", {}).get("common", {}).get("fleiss_kappa")
        ax.set_title("Step-level $\\kappa$" + (f" (Fleiss {fl:.2f})" if fl is not None and np.isfinite(fl) else ""),
                     fontsize=9, loc="left")
        S.panel_labels([ax], "A", x=-0.36, y=1.04)

        ax = axes[1]
        labels = []
        for i, p in enumerate(step_pw):
            labels.append(f"{disp[p['a']]}–{disp[p['b']]}")
            nim_pair = p["a"].startswith(NIM_PREFIX) or p["b"].startswith(NIM_PREFIX)
            col = S.COLORS["blue"] if nim_pair else S.COLORS["red"]
            lo, hi = p["kappa_ci95"]
            ax.errorbar(p["kappa"], i - 0.12, xerr=[[p["kappa"] - lo], [hi - p["kappa"]]], fmt="o", color=col,
                        ms=4.5, capsize=2, elinewidth=1)
            q = proof_pw.get((p["a"], p["b"]))
            if q is not None and np.isfinite(q["kappa"]):
                lo, hi = q["kappa_ci95"]
                ax.errorbar(q["kappa"], i + 0.12, xerr=[[q["kappa"] - lo], [hi - q["kappa"]]], fmt="o", mfc="white",
                            color=col, ms=4.5, capsize=2, elinewidth=1, ls="none")
        ax.set_yticks(range(len(labels)), labels)
        ax.invert_yaxis()
        ax.set_xlim(0, 1)
        ax.set_xlabel("Cohen's $\\kappa$")
        ax.set_ylim(len(labels) - 0.5, -0.5)
        ax.axvline(0.6, **S.REFERENCE_LINE)
        ax.text(0.59, len(labels) - 0.55, "substantial ", fontsize=8, color=S.COLORS["gray"], ha="right", va="bottom")
        S.panel_labels([ax], "B", x=-0.52, y=1.04)

        ax = axes[2]
        if g:
            accs = [100 * gold_acc(g, j) for j in judges]
            cis = [gold_ci(g, j) for j in judges]
            for i, (j, a, c) in enumerate(zip(judges, accs, cis)):
                if not np.isfinite(a):
                    continue
                lo = a - 100 * c[0] if np.isfinite(c[0]) else 0
                hi = 100 * c[1] - a if np.isfinite(c[1]) else 0
                ax.errorbar(a, i, xerr=[[lo], [hi]], fmt=js[j]["marker"], color=js[j]["color"], ms=5.5,
                            capsize=2, elinewidth=1)
                ax.text(a, i - 0.18, f"{a:.1f}", ha="center", va="bottom", fontsize=8, color=S.COLORS["gray_dark"])
            base = [100 * float(g["judges"][j]["strict"].get("majority_baseline_accuracy", np.nan))
                    for j in judges if j in g["judges"]]
            if base and np.isfinite(base[0]):
                ax.axvline(base[0], **S.REFERENCE_LINE)
                ax.text(base[0], n - 0.45, " majority class", fontsize=8, color=S.COLORS["gray"], va="bottom")
            ax.set_yticks(range(n), names)
            ax.invert_yaxis()
            ax.set_ylim(n - 0.4, -0.75)
            ax.set_xlim(0, 100)
            ax.set_xlabel("Gold-set accuracy (%)")
        else:
            c = rep.get("nim_vs_consensus") or {}
            ax.axis("off")
            msg = ("No gold-set labels yet." if not c else
                   f"NIM vs Claude consensus\n$\\kappa$ = {c.get('kappa', float('nan')):.2f}\non {c.get('n', 0):,} steps")
            ax.text(0.5, 0.5, msg, ha="center", va="center", fontsize=9, color=S.COLORS["gray_dark"],
                    transform=ax.transAxes)
        S.panel_labels([ax], "C", x=-0.36, y=1.04)
        nim = [j for j in judges if j.startswith(NIM_PREFIX)]
        R = S.COLORS
        handles = [plt.Line2D([], [], color=R["gray_dark"], marker="o", ls="none", ms=4.5, label="step level"),
                   plt.Line2D([], [], color=R["gray_dark"], marker="o", mfc="white", ls="none", ms=4.5,
                              label="proof level"),
                   plt.Line2D([], [], color=R["red"], lw=4, label="Claude judges"),
                   plt.Line2D([], [], color=R["blue"], lw=4,
                              label="NIM judge" + (f" ({nim[0][len(NIM_PREFIX):]})" if nim else ""))]
        fig.legend(handles=handles, loc="outside lower center", ncols=4, frameon=False, handlelength=1.2,
                   columnspacing=1.2)
    return fig


def write(rep: dict, out: str | Path, paper: str | Path | None, figures: bool = True) -> list[Path]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    written = [out / "three_judges.json", out / "three_judges.md"]
    written[0].write_text(json.dumps(rep, indent=2, default=_jsonable) + "\n")
    written[1].write_text(markdown(rep))
    if paper is not None:
        paper = Path(paper)
        paper.mkdir(parents=True, exist_ok=True)
        t = paper / "table_three_judges.tex"
        t.write_text(latex_table(rep))
        written.append(t)
        if figures and len(rep["judges"]) >= 2:
            import matplotlib.pyplot as plt

            from . import style as S

            fig = figure(rep)
            with S.context():  # fonts resolve when the file is written, so save under the style too
                written += S.save(fig, paper / "three_judges", png=False)
                fig.savefig(out / "three_judges.png", dpi=300, bbox_inches="tight", pad_inches=0.02)
            written.append(out / "three_judges.png")
            plt.close(fig)
    return written


def _jsonable(o):
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return str(o)


# --------------------------------------------------------------------------- synthetic


def synthetic_labels(n_proofs: int = 120, steps: int = 6, accuracies=(0.9, 0.88, 0.8), seed: int = 0,
                     judges=("claude-haiku-5-5", "claude-sonnet-5-5", "nim/nvidia/nemotron-3.5-super"),
                     codes=("11", "26", "28", "54", "05", "15")) -> pd.DataFrame:
    """Labels from three judges who each copy a hidden true area with their own accuracy (else a random code)."""
    rng = np.random.default_rng(seed)
    rows = []
    for p in range(n_proofs):
        area = rng.choice(codes)
        for s in range(-1, steps):
            truth = area if rng.random() < 0.8 else rng.choice(codes)
            for j, acc in zip(judges, accuracies):
                lab = truth if rng.random() < acc else rng.choice(codes)
                rows.append((f"syn:{p}", s, j, str(lab)))
    return pd.DataFrame(rows, columns=["proof_id", "step", "judge", "msc"])


# --------------------------------------------------------------------------- main


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.three_judges", description=__doc__.split("\n\n")[0])
    ap.add_argument("--run", default="results/pilot3", help="pilot run folder (judge/labels.parquet, judge/nim/)")
    ap.add_argument("--labels", nargs="*", help="labels files or folders instead of <run>/judge/labels.parquet "
                                                "and <run>/judge/nim")
    ap.add_argument("--gold-labels", nargs="*", default=[], help="gold-set labels: files or folders")
    ap.add_argument("--nim-model", help="which NIM label set (default: best gold accuracy, else most proofs)")
    ap.add_argument("--eval-split", default="all", help="gold split to score (all, dev or test)")
    ap.add_argument("--venue-config", default=str(DEFAULT_VENUE))
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--paper", default=str(DEFAULT_PAPER), help="paper figures folder ('' to skip)")
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-figures", action="store_true")
    ap.add_argument("--synthetic", action="store_true", help="synthetic labels: write the preview table and figure")
    ap.add_argument("--gate", metavar="MODEL", help="only the quick gold check of one NIM model (exit 0 = within "
                                                    "the gap); reads --gold-labels, writes nothing")
    a = ap.parse_args(argv)
    cfg = load_venue_config(a.venue_config)
    if a.gate:
        return gold_gate(a.gate, a.gold_labels or ["results/gold/api/labels.parquet", "results/gold/nim"], cfg,
                         seed=a.seed)
    paper = Path(a.paper) if a.paper else None
    if a.synthetic:
        lab = synthetic_labels()
        rep = analyse(lab, n_boot=min(a.n_boot, 200), seed=a.seed, venue_cfg=cfg)
        if paper is not None:
            prev = paper / "preview"
            prev.mkdir(parents=True, exist_ok=True)
            (prev / "table_three_judges.tex").write_text(latex_table(None, preview=True))
            if not a.no_figures:
                import matplotlib.pyplot as plt

                from . import style as S

                fig = figure(rep)
                with S.context():
                    S.save(fig, prev / "three_judges", png=False)
                plt.close(fig)
        print(markdown(rep))
        return 0
    run = Path(a.run)
    paths = find_labels(a.labels) if a.labels else find_labels([run / "judge" / "labels.parquet", run / "judge" / "nim"])
    if not paths:
        print(f"no labels found under {run}/judge; nothing to do", file=sys.stderr)
        return 2
    labels = read_labels(paths)
    gold = read_labels(find_labels(a.gold_labels)) if a.gold_labels else None
    rep = analyse(labels, gold, a.nim_model, a.n_boot, a.seed, cfg, a.eval_split)
    rep["inputs"] = {"labels": [str(p) for p in paths], "gold_labels": [str(p) for p in find_labels(a.gold_labels)]}
    written = write(rep, a.out, paper, figures=not a.no_figures)
    print(markdown(rep))
    print("wrote " + ", ".join(str(w) for w in written))
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
