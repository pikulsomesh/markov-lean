"""The Dec 8 venue call, from the results on disk: which of the three criteria pass.

Decision rule (agreed Nov 29): of three results, **case judges**, **AI-written vs human-written** and the
**classifier-prior search**, two that land mean an ICML 2027 main-track submission; otherwise an ICLR
workshop analysis paper. What "lands" means is written down in ``configs/venue.yaml`` *before* the
results exist (draft thresholds, for the author to approve or change), and this script only applies them:

    python -m markov_lean.venue                      # reads results/, prints the verdict
    python -m markov_lean.venue --out results/venue  # also writes venue.json and venue.md

Each criterion is ``pass``, ``fail`` or ``pending`` (its inputs are not on disk yet, or too few of them).
The verdict is ``ICML main`` once two pass, ``ICLR workshop`` once two can no longer pass, else ``pending``
with the outcomes still possible. A criterion decided on provisional inputs (AI vs human on premise labels
before the judge labels exist) is marked provisional. No API call, nothing is changed.

**Most judges (Dec 4).** The case-judge and AI-vs-human criteria are judged once per *qualifying judge*:
the Claude judges' labels (Haiku and Sonnet; their consensus) count as one judge, and every NIM judge that
passes the third-judge bar of ``three_judges`` (gold accuracy within ``max_gold_gap`` of the best Claude
judge on the same problems, step kappa with the Claude consensus at least ``min_kappa``) counts as one
more. A criterion passes when more than half of the judges taking part pass it (a tie fails), fails once
that can no longer happen, else stays pending. A NIM judge with no labels for a criterion sits it out;
the Claude judge always takes part (pending until its labels exist). Thresholds are unchanged. With no
``judges`` section in the config, only the Claude judge counts (the rule before Dec 4).

Inputs:

* NIM judges: ``three_judges.json`` (``judge_checks``, else its one ``third_judge``) for who qualifies, and
  ``<results>/<judges.nim_root>/<model slug>/`` from ``scripts/nim_cases.sh``: ``work/<case>/report.json``
  (judge source) for the cases, ``analysis/ai_cases.json`` (``group_test["exact:judge"]``) for AI vs human;
* case judges: ``<cases>/<name>/switches/switches.json`` (judge source) per configured case, from
  ``scripts/after_case_judges.sh``;
* AI vs human: ``results/ai_human/ai_human.json`` from ``python -m markov_lean.ai_human``;
* classifier search: ``<root>/<benchmark>/<condition>/seed*/summary.jsonl`` under the 64-expansion run,
  compared with the baseline by ``search_report.paired_compare`` (paired bootstrap, McNemar with Holm).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG = ROOT / "configs" / "venue.yaml"


def load_config(path: str | Path | None = None) -> dict:
    return yaml.safe_load(Path(path or DEFAULT_CONFIG).read_text())


def _num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return float("nan")


# --------------------------------------------------------------------------- judges


CLAUDE = "claude"


def _slug(model: str) -> str:
    from .nim_judge import slug

    return slug(model[len("nim/"):] if model.startswith("nim/") else model)


def judge_roster(cfg: dict, three_judges_json: Path | None) -> list[dict]:
    """Who votes: the Claude judge, then every NIM judge in ``three_judges.json`` with its check. Only
    NIM judges whose check passed with both measures available qualify; the rest are listed, not counted."""
    roster = [{"judge": CLAUDE, "qualifies": True, "reason": "Haiku and Sonnet (consensus), always counted"}]
    jc = cfg.get("judges") or {}
    if not jc or not three_judges_json or not Path(three_judges_json).exists():
        return roster
    rep = json.loads(Path(three_judges_json).read_text())
    checks = rep.get("judge_checks") or {}
    if not checks and (rep.get("third_judge") or {}).get("nim_judge"):
        checks = {rep["third_judge"]["nim_judge"]: rep["third_judge"]}
    for nim, ch in checks.items():
        if "#" in nim or "@" in nim:   # control conditions and other prompt versions are not judges
            continue
        complete = ch.get("complete")
        if complete is None:   # an older three_judges.json: both measures there?
            complete = ch.get("gold_gap") is not None and np.isfinite(_num(ch.get("kappa_vs_consensus")))
        ok = ch.get("status") == "pass" and bool(complete)
        why = (f"gold gap {_num(ch.get('gold_gap')):.3f} (max {ch.get('max_gold_gap')}), kappa vs consensus "
               f"{_num(ch.get('kappa_vs_consensus')):.3f} (min {ch.get('min_kappa')})")
        if ch.get("status") == "pass" and not complete:
            why += "; one measure missing"
        roster.append({"judge": nim, "slug": _slug(nim), "qualifies": ok, "check": ch.get("status"),
                       "reason": why})
    return roster


def most_judges(votes: list[dict]) -> str:
    """More than half pass -> pass; a tie or fewer, once the pending ones can no longer tip it -> fail."""
    n = len(votes)
    if not n:
        return "pending"
    n_pass = sum(v["status"] == "pass" for v in votes)
    n_pend = sum(v["status"] == "pending" for v in votes)
    if 2 * n_pass > n:
        return "pass"
    if 2 * (n_pass + n_pend) <= n:
        return "fail"
    return "pending"


def _nim_dir(cfg: dict, results: Path, slug: str) -> Path:
    return results / (cfg.get("judges") or {}).get("nim_root", "ai_vs_human_nim") / slug


def _rule_text(cfg: dict) -> str:
    jc = cfg.get("judges") or {}
    if not jc:
        return ""
    return (f"; judged once per qualifying judge, passing when more than half pass (tie fails), "
            f"rule of {jc.get('decided', 'Dec 4')}")


# --------------------------------------------------------------------------- criteria


def _all_stratum(strata: list[dict]) -> dict | None:
    return next((s for s in strata if s.get("kind") == "all" or s.get("stratum") == "all"),
                strata[0] if strata else None)


def _case_test(cfg: dict, path_of) -> dict:
    """One judge's case-judge test; ``path_of(case)`` gives the file whose ``sources.judge`` holds its
    switch test."""
    c = cfg["case_judges"]
    max_ratio, max_p, need = float(c["max_ratio"]), float(c["max_p"]), int(c["min_cases"])
    rows, n_pass, n_done = [], 0, 0
    for name in c["cases"]:
        p = path_of(name)
        row: dict[str, Any] = {"case": name, "file": str(p)}
        if not p.exists():
            rows.append({**row, "status": "pending"})
            continue
        rep = json.loads(p.read_text())
        src = rep.get("sources", {}).get("judge")
        if not src:
            rows.append({**row, "status": "pending", "note": f"no judge source in {p.name}"})
            continue
        allst = _all_stratum(src.get("strata", []))
        sr = (allst or {}).get("statistics", {}).get("switch_rate", {})
        obs = _num(sr.get("observed"))
        sh = sr.get("nulls", {}).get("shuffle", {})
        null, p_less = _num(sh.get("null_mean")), _num(sh.get("p_less"))
        ratio = obs / null if null > 0 else float("nan")
        ok = bool(ratio <= max_ratio and p_less < max_p)
        n_done += 1
        n_pass += ok
        rows.append({**row, "status": "pass" if ok else "fail", "proofs": allst.get("n_proofs") if allst else None,
                     "switch_rate": obs, "shuffle": null, "ratio": ratio, "p_less": p_less})
    remaining = len(c["cases"]) - n_done
    status = "pass" if n_pass >= need else ("fail" if n_pass + remaining < need else "pending")
    return {"status": status, "passing": n_pass, "decided": n_done, "cases": rows}


def case_judges(cfg: dict, cases_root: Path, results: Path | None = None, roster: list[dict] | None = None) -> dict:
    c = cfg["case_judges"]
    judges = []
    for j in roster or [{"judge": CLAUDE, "qualifies": True}]:
        if not j["qualifies"]:
            continue
        if j["judge"] == CLAUDE:
            r = _case_test(cfg, lambda n: cases_root / n / "switches" / "switches.json")
        else:
            d = _nim_dir(cfg, results or cases_root.parent, j["slug"]) / "work"
            r = _case_test(cfg, lambda n, d=d: d / n / "report.json")
            if r["decided"] == 0:   # no labels for these cases: sits this criterion out
                continue
        judges.append({"judge": j["judge"], **r})
    claude = judges[0]
    return {"criterion": "case_judges", "status": most_judges(judges), "provisional": False,
            "rule": f"at least {c['min_cases']} of {len(c['cases'])} cases with judge-label ratio <= {c['max_ratio']} "
                    f"and switch rate below its shuffle at one-sided p < {c['max_p']}" + _rule_text(cfg),
            "passing": claude["passing"], "decided": claude["decided"], "cases": claude["cases"],
            "judges": judges, "judges_passing": sum(j["status"] == "pass" for j in judges)}


def _ai_human_test(c: dict, comp: dict, margin) -> dict:
    diff_ok = bool(comp["ci95_excludes_zero"])
    eq_ok = bool(comp["equivalent_within_margin"]) and bool(c.get("equivalence_counts", True))
    return {"status": "pass" if (diff_ok or eq_ok) else "fail", "ratio_difference": comp["ratio_difference"],
            "ci95": comp["ratio_difference_ci95"], "ci90": comp["ratio_difference_ci90"],
            "difference_found": diff_ok, "equivalent": eq_ok, "margin": margin}


def _ai_human_nim(cfg: dict, d: Path) -> dict | None:
    """One NIM judge's AI - human test from ``analysis/ai_cases.json`` (same cases, same extractor on both
    sides); ``None`` when it has no judge-label group test (the judge sits the criterion out)."""
    p = d / "analysis" / "ai_cases.json"
    if not p.exists():
        return None
    rep = json.loads(p.read_text())
    key = f"{(cfg.get('judges') or {}).get('nim_extraction', 'exact')}:judge"
    g = (rep.get("group_test") or {}).get(key)
    if not g or "length_adjusted" not in g:
        return None
    r = _ai_human_test(cfg["ai_human"], g["length_adjusted"], g.get("equivalence_margin"))
    return {**r, "file": str(p), "source": "judge", "provisional": False,
            "ai_projects": g.get("ai_projects"), "human_projects": g.get("human_projects"),
            "project_permutation_p": (g.get("project_permutation") or {}).get("p_two_sided")}


def ai_human(cfg: dict, path: Path, results: Path | None = None, roster: list[dict] | None = None) -> dict:
    claude = _ai_human_claude(cfg, path)
    judges = [{"judge": CLAUDE, **{k: v for k, v in claude.items() if k not in ("criterion", "rule")}}]
    for j in roster or []:
        if j["judge"] == CLAUDE or not j["qualifies"]:
            continue
        r = _ai_human_nim(cfg, _nim_dir(cfg, results or path.parent.parent, j["slug"]))
        if r is not None:
            judges.append({"judge": j["judge"], **r})
    status = most_judges(judges)
    if len(judges) == 1:
        status = claude["status"]
    return {**claude, "status": status, "rule": claude["rule"] + _rule_text(cfg),
            "provisional": bool(claude.get("provisional")) and status == "pass",
            "judges": judges, "judges_passing": sum(j["status"] == "pass" for j in judges)}


def _ai_human_claude(cfg: dict, path: Path) -> dict:
    c = cfg["ai_human"]
    out: dict[str, Any] = {"criterion": "ai_human", "file": str(path),
                           "rule": ("length-adjusted AI − human ratio difference with a 95% two-level interval "
                                    "excluding 0" + (f", or a 90% interval inside ±margin (equivalence)"
                                                     if c.get("equivalence_counts", True) else ""))}
    if not path.exists():
        return {**out, "status": "pending", "provisional": False, "note": "run python -m markov_lean.ai_human"}
    rep = json.loads(path.read_text())
    src = rep.get("primary_source")
    if not src:
        return {**out, "status": "pending", "provisional": False, "note": "no AI and human project on one label source yet"}
    comp = rep["sources"][src]["comparison"]["length_adjusted"]
    diff_ok = bool(comp["ci95_excludes_zero"])
    eq_ok = bool(comp["equivalent_within_margin"]) and bool(c.get("equivalence_counts", True))
    final_src = c.get("final_source", "judge")
    provisional = src != final_src
    pairs = rep["sources"][src].get("pairs", [])
    status = "pass" if (diff_ok or eq_ok) else "fail"
    if provisional and c.get("pending_until_final_source", False):
        status = "pending"
    return {**out, "status": status, "provisional": provisional, "source": src,
            "ratio_difference": comp["ratio_difference"], "ci95": comp["ratio_difference_ci95"],
            "ci90": comp["ratio_difference_ci90"], "difference_found": diff_ok, "equivalent": eq_ok,
            "margin": rep["settings"]["equivalence_margin"],
            "project_permutation_p": rep["sources"][src]["comparison"]["project_permutation"]["p_two_sided"],
            "pairs": [{"human": p["human"], "ai": p["ai"], "excess_difference": p["excess"]["difference"],
                       "p": p["excess"]["p_two_sided"]} for p in pairs if "excess" in p]}


def classifier_search(cfg: dict, results_root: Path) -> dict:
    c = cfg["classifier_search"]
    root = results_root / c["root"] if not Path(c["root"]).is_absolute() else Path(c["root"])
    bench, cond, base = c["benchmark"], c["condition"], c["baseline"]
    out: dict[str, Any] = {"criterion": "classifier_search", "root": str(root), "provisional": False,
                           "rule": f"{cond} solves more {bench} problems than {base} at the same budget: "
                                   f"Holm-adjusted McNemar p < {c['max_p']} and a positive paired difference"}
    paths = sorted((root / bench / cond).glob("seed*/summary.jsonl"))
    if not paths:
        return {**out, "status": "pending", "note": f"no {cond} run under {root / bench}"}
    from . import search_report as S

    df = S.load_summaries(root / bench)
    n_cond = df[df["condition"] == cond]["proof_id"].nunique()
    need = int(c.get("expected_problems", 0))
    if need and n_cond < need:
        return {**out, "status": "pending", "note": f"{cond} has {n_cond} of {need} problems so far"}
    pc = S.paired_compare(df, baseline=base, n_boot=int(c.get("n_boot", 2000)))
    row = pc[pc["condition"] == cond]
    if row.empty:
        return {**out, "status": "pending", "note": f"no {base} baseline to compare with"}
    r = row.iloc[0]
    diff, p_holm = _num(r["diff"]), _num(r["p_holm"])
    ok = bool(diff > 0 and p_holm < float(c["max_p"]))
    others = {str(x["condition"]): {"diff": _num(x["diff"]), "p_holm": _num(x["p_holm"])} for _, x in pc.iterrows()}
    return {**out, "status": "pass" if ok else "fail", "problems": int(n_cond), "rate": _num(r["rate_cond"]),
            "rate_baseline": _num(r["rate_base"]), "difference": diff, "ci95": [_num(r["diff_lo"]), _num(r["diff_hi"])],
            "p_mcnemar": _num(r["p_mcnemar"]), "p_holm": p_holm, "all_conditions": others}


def third_judge(path: Path) -> dict | None:
    if not path.exists():
        return None
    return json.loads(path.read_text()).get("third_judge")


def verdict(crits: list[dict], cfg: dict) -> dict:
    need = int(cfg.get("needed", 2))
    n_pass = sum(c["status"] == "pass" for c in crits)
    n_pend = sum(c["status"] == "pending" for c in crits)
    prov = [c["criterion"] for c in crits if c["status"] == "pass" and c.get("provisional")]
    if n_pass >= need:
        v = cfg.get("venue_pass", "ICML 2027 main track")
    elif n_pass + n_pend < need:
        v = cfg.get("venue_fail", "ICLR 2027 workshop (analysis paper)")
    else:
        v = "pending"
    return {"verdict": v, "passing": n_pass, "pending": n_pend, "needed": need, "provisional_passes": prov,
            "still_possible": sorted({cfg.get("venue_pass", "ICML 2027 main track") if n_pass + n_pend >= need else None,
                                      cfg.get("venue_fail", "ICLR 2027 workshop (analysis paper)")
                                      if n_pass < need else None} - {None})}


def run(cfg: dict, results: Path, cases: Path, ai_human_json: Path, three_judges_json: Path) -> dict:
    roster = judge_roster(cfg, three_judges_json)
    crits = [case_judges(cfg, cases, results, roster), ai_human(cfg, ai_human_json, results, roster),
             classifier_search(cfg, results)]
    return {"config_status": cfg.get("status", "draft"), "criteria": crits, **verdict(crits, cfg),
            "judges": roster, "judge_rule": cfg.get("judges"), "third_judge": third_judge(three_judges_json)}


# --------------------------------------------------------------------------- output


def _jname(j: str) -> str:
    return "Claude (Haiku + Sonnet)" if j == CLAUDE else j.split("/", 1)[-1]


def _f(x, d=3):
    x = _num(x)
    return f"{x:.{d}f}" if np.isfinite(x) else "–"


def markdown(rep: dict) -> str:
    L = [f"# Venue call: **{rep['verdict']}**", "",
         f"{rep['passing']} of 3 criteria pass, {rep['pending']} pending, {rep['needed']} needed. "
         f"Thresholds: `configs/venue.yaml` ({rep['config_status']})."]
    if rep["verdict"] == "pending":
        L.append(f"Still possible: {' or '.join(rep['still_possible'])}.")
    if rep["provisional_passes"]:
        L.append(f"Provisional (decided before the final labels): {', '.join(rep['provisional_passes'])}.")
    L.append("")
    for c in rep["criteria"]:
        mark = {"pass": "PASS", "fail": "FAIL", "pending": "PENDING"}[c["status"]]
        L += [f"## {c['criterion'].replace('_', ' ')}: {mark}" + (" (provisional)" if c.get("provisional") else ""), "",
              f"Rule: {c['rule']}."]
        if c.get("note"):
            L.append(f"Note: {c['note']}.")
        if c["criterion"] == "case_judges":
            multi = len(c.get("judges", [])) > 1
            if multi:
                L.append(f"Judges passing: {c['judges_passing']} of {len(c['judges'])}.")
            for jd in c.get("judges") or [{"judge": CLAUDE, "status": c["status"], "cases": c["cases"]}]:
                ind = "  " if multi else ""
                if multi:
                    L.append(f"- {_jname(jd['judge'])}: {jd['status']}")
                for r in jd["cases"]:
                    if r["status"] == "pending":
                        L.append(f"{ind}- {r['case']}: pending ({r.get('note', 'no judge switch test yet')})")
                    else:
                        L.append(f"{ind}- {r['case']}: {r['status']}, ratio {_f(r['ratio'])} ({_f(r['switch_rate'])} vs "
                                 f"{_f(r['shuffle'])}), p = {_f(r['p_less'])}, {r.get('proofs')} proofs")
        elif c["criterion"] == "ai_human":
            multi = len(c.get("judges", [])) > 1
            if multi:
                L.append(f"Judges passing: {c['judges_passing']} of {len(c['judges'])}.")
            for jd in c.get("judges") or [c]:
                if "ratio_difference" not in jd:
                    if multi:
                        L.append(f"- {_jname(jd['judge'])}: {jd['status']} ({jd.get('note', 'no data')})")
                    continue
                who = f"{_jname(jd['judge'])}, " if multi else ""
                L.append(f"- {who}on {jd['source']} labels: {jd['status']}; AI − human ratio difference "
                         f"{_f(jd['ratio_difference'])} [{_f(jd['ci95'][0])}, {_f(jd['ci95'][1])}] "
                         f"(90%: [{_f(jd['ci90'][0])}, {_f(jd['ci90'][1])}]), margin ±{jd['margin']}; difference "
                         f"found: {jd['difference_found']}, equivalent: {jd['equivalent']}; project permutation "
                         f"p = {_f(jd.get('project_permutation_p'))}"
                         + (f"; AI {', '.join(jd['ai_projects'])} vs human {', '.join(jd['human_projects'])}"
                            if jd.get("ai_projects") else "") + ".")
            for p in c.get("pairs", []):
                L.append(f"- Pair {p['human']} vs {p['ai']}: excess difference {_f(p['excess_difference'])}, p = {_f(p['p'])}")
        elif c["criterion"] == "classifier_search" and "difference" in c:
            L.append(f"- {c['problems']} problems: {100 * c['rate']:.1f}% vs {100 * c['rate_baseline']:.1f}% solved, "
                     f"difference {100 * c['difference']:+.1f} points [{100 * c['ci95'][0]:+.1f}, {100 * c['ci95'][1]:+.1f}], "
                     f"McNemar p = {_f(c['p_mcnemar'])}, Holm p = {_f(c['p_holm'])}.")
        L.append("")
    ros = rep.get("judges") or []
    if len(ros) > 1:
        L += ["## Judges counted (most-judges rule)", ""]
        for j in ros:
            L.append(f"- {_jname(j['judge'])}: {'counts' if j['qualifies'] else 'not counted'} ({j['reason']})")
        jr = rep.get("judge_rule") or {}
        if jr.get("note"):
            L += ["", f"Rule note: {jr['note']}"]
        L.append("")
    t = rep.get("third_judge")
    if t and len(ros) <= 1:
        L += ["## Third judge (not a venue criterion)", "", f"NIM judge `{t.get('nim_judge')}`: {t['status']} "
              f"({t.get('reason', '')}).", ""]
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.venue", description=__doc__.split("\n\n")[0])
    ap.add_argument("--config", default=str(DEFAULT_CONFIG))
    ap.add_argument("--results", default="results")
    ap.add_argument("--cases", help="case folders (default <results>/cases)")
    ap.add_argument("--ai-human", help="ai_human.json (default <results>/ai_human/ai_human.json)")
    ap.add_argument("--three-judges", help="three_judges.json (default <results>/three_judges/three_judges.json)")
    ap.add_argument("--out", help="write venue.json and venue.md here")
    a = ap.parse_args(argv)
    res = Path(a.results)
    rep = run(load_config(a.config), res, Path(a.cases) if a.cases else res / "cases",
              Path(a.ai_human) if a.ai_human else res / "ai_human" / "ai_human.json",
              Path(a.three_judges) if a.three_judges else res / "three_judges" / "three_judges.json")
    md = markdown(rep)
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        (out / "venue.json").write_text(json.dumps(rep, indent=2, default=str) + "\n")
        (out / "venue.md").write_text(md)
    print(md)
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
