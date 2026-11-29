"""Judge-context control with the Claude API judges (Message Batches).

``python -m markov_lean.claude_context_control estimate|submit|collect|compare|status``

The same control as ``markov_lean.context_control`` (read its docstring and ``docs/context_control.md``),
with the production judges (``configs/judge.yaml``: Claude Haiku 5.5 and Claude Sonnet 5.5) in place of
the local Ollama judge. The same 300 proofs are drawn (``context_control.plan``, same seed), and each is
shown in the *shuffled* view of ``context_control.shuffled_view`` (same permutation and step ids as the
Qwen control), with the production system prompt, user prompt, schema, model, effort and max_tokens
(``judge.build_requests``). Answers are mapped back to the true step numbers, so the shuffled labels pair
step for step with the production ordered labels already in ``<run>/judge/labels.parquet``.

Two options:

* shuffled only (default): compared with the existing production labels (the ordered condition);
* ``--with-ordered``: also a fresh ordered rerun of the same proofs, so ordered and shuffled come from
  the same week and the production-vs-rerun agreement measures run-to-run noise.

Spending: ``estimate`` needs no key and no network. ``submit`` refuses unless ``--confirm-usd`` is given
and is at least the estimate; the config cap ($85 per submit) still applies, and a run folder that
already holds batch ids is never submitted again (``collect`` resumes it). This module never reads, prints
or writes the API key; the SDK reads ANTHROPIC_API_KEY.

``compare`` gives, per judge and for their consensus, the switch ratio rho (mean switch rate over the mean
exact within-proof shuffle expectation) for ordered and shuffled labels on the steps labelled in both,
with proof-bootstrap CIs, and the content-matched ratio of ``context_free.order_excess``:
(1 - adjacent agreement) / (1 - far agreement) after reweighting far pairs to the adjacent pairs'
content-distance cells (goal-state TF-IDF cosine, full state x target). A judge that smooths along the
order it reads has a lower matched ratio when ordered than when shuffled.

Output folder (default ``results/context_control/claude``): ``sample.json``, ``requests.jsonl``,
``manifest.json``, ``batches.json`` (from ``judge.submit``), ``labels.parquet`` (judges
``<model>#shuffled`` and, with ``--with-ordered``, ``<model>#ordered``; true step numbers), ``issues.json``,
and from ``compare`` ``comparison.json``, ``proofs.csv`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Callable

import numpy as np
import pandas as pd

from . import context_control as cc
from . import judge as J
from .switches import KEY, Sequences

DEFAULT_OUT = Path("results") / "context_control" / "claude"
SHUFFLED, ORDERED, PRODUCTION = "shuffled", "ordered", "production"
PREFIX = {ORDERED: "o", SHUFFLED: "s"}


class NotConfirmed(RuntimeError):
    pass


def cond_judge(model: str, condition: str) -> str:
    return f"{model}#{condition}"


def default_paths(run: str | Path, steps: str | None, labels: str | None) -> tuple[str, str]:
    """Steps table and production labels: explicit paths, else ``<run>/judge/{sample_steps,labels}.parquet``
    (the Mac layout; the cloud copy is ``data/pilot3/{sample_steps,judge_labels}.parquet``)."""
    run = Path(run)
    return (steps or str(run / "judge" / "sample_steps.parquet"),
            labels or str(run / "judge" / "labels.parquet"))


# --------------------------------------------------------------------------- requests


def sample_proofs(steps: pd.DataFrame, labels: pd.DataFrame | None, cfg: J.JudgeConfig,
                  n_proofs: int = cc.DEFAULT_PROOFS, seed: int = 0) -> list[J.Proof]:
    """The sample the Qwen control draws (same function, same seed)."""
    return cc.plan(steps.assign(proof_id=steps["proof_id"].astype(str)), cfg, labels, n_proofs, seed)


def build(proofs: list[J.Proof], cfg: J.JudgeConfig, conditions: tuple[str, ...] = (SHUFFLED,),
          seed: int = 0) -> tuple[list[dict], dict[str, dict]]:
    """Message Batches requests for each condition and judge model, built by ``judge.build_requests``.

    custom_ids get a condition prefix (``s-``/``o-``) so both conditions fit one run. Each manifest entry's
    ``judge`` is ``<model>#<condition>`` (so collected rows say which condition they came from), ``steps``
    holds the step numbers shown (random ids for the shuffled view) and ``back`` maps them to true steps.
    """
    requests: list[dict] = []
    manifest: dict[str, dict] = {}
    for cond in conditions:
        if cond == SHUFFLED:
            views = [cc.shuffled_view(p, seed) for p in proofs]
            shown = [v[0] for v in views]
            backs = [v[1] for v in views]
            orders = [v[2] for v in views]
        elif cond == ORDERED:
            shown = proofs
            backs = [{s.step: s.step for s in p.steps} for p in proofs]
            orders = [[s.step for s in p.steps] for p in proofs]
        else:
            raise ValueError(f"unknown condition {cond!r}")
        reqs, man = J.build_requests(shown, cfg)
        index = {p.proof_id: k for k, p in enumerate(shown)}
        for r in reqs:
            old = r["custom_id"]
            cid = f"{PREFIX[cond]}-{old}"
            entry = man[old]
            k = index[entry["proof_id"]]
            requests.append(dict(r, custom_id=cid))
            manifest[cid] = dict(entry, judge=cond_judge(entry["judge"], cond), model=entry["judge"],
                                 condition=cond, back={str(a): int(b) for a, b in backs[k].items()},
                                 shown_order=orders[k])
    return requests, manifest


# --------------------------------------------------------------------------- estimate


def _subset(requests: list[dict], manifest: dict[str, dict], cond: str):
    reqs = [r for r in requests if manifest[r["custom_id"]]["condition"] == cond]
    return reqs, {r["custom_id"]: manifest[r["custom_id"]] for r in reqs}


def estimate(proofs: list[J.Proof], cfg: J.JudgeConfig, seed: int = 0) -> dict:
    """Tokens and USD per model and condition (``judge.estimate_cost``), and the two options' totals."""
    reqs, man = build(proofs, cfg, (SHUFFLED, ORDERED), seed)
    per: dict[str, dict[str, dict]] = {}
    for cond in (SHUFFLED, ORDERED):
        est = J.estimate_cost(*_subset(reqs, man, cond), cfg)
        per[cond] = {m: {k: (round(v, 4) if k == "dollars" else int(v)) for k, v in d.items()}
                     for m, d in est.per_judge.items()}
    tot = {c: sum(d["dollars"] for d in per[c].values()) for c in per}
    return {"proofs": len(proofs), "shown_steps": int(sum(len(p.steps) for p in proofs)),
            "batch_discount": cfg.batch_discount, "per_condition": per,
            "options": {"shuffled_only": round(tot[SHUFFLED], 4),
                        "shuffled_plus_ordered": round(tot[SHUFFLED] + tot[ORDERED], 4)},
            "cap_dollars": cfg.max_dollars}


def confirm_amount(dollars: float) -> float:
    """The estimate rounded up to the cent: the smallest ``--confirm-usd`` that is accepted."""
    return math.ceil(round(dollars * 100, 6)) / 100


def estimate_table(e: dict) -> str:
    lines = [f"Claude context control: {e['proofs']} proofs, {e['shown_steps']:,} shown steps; Message Batches "
             f"at {int((1 - e['batch_discount']) * 100)}% off (heuristic token counts, they err high).", "",
             "| condition | model | requests | input tokens | output tokens | USD |", "|---|---|---|---|---|---|"]
    for cond, d in e["per_condition"].items():
        for m, v in d.items():
            lines.append(f"| {cond} | {m} | {v['requests']} | {v['input_tokens']:,} | {v['output_tokens']:,} "
                         f"| ${v['dollars']:.2f} |")
    o = e["options"]
    lines += ["", f"Option A, shuffled only (ordered = existing production labels): ${o['shuffled_only']:.2f}"
                  f"  -> submit --confirm-usd {confirm_amount(o['shuffled_only']):.2f}",
              f"Option B, shuffled plus a fresh ordered rerun: ${o['shuffled_plus_ordered']:.2f}"
              f"  -> submit --with-ordered --confirm-usd {confirm_amount(o['shuffled_plus_ordered']):.2f}",
              f"(--confirm-usd is the estimate rounded up to the cent.) "
              f"Cap per submit (configs/judge.yaml): ${e['cap_dollars']:.2f}"]
    return "\n".join(lines)


# --------------------------------------------------------------------------- submit and collect


def _write_sample(out: Path, proofs: list[J.Proof], conditions: tuple[str, ...], seed: int, n_proofs: int,
                  cfg: J.JudgeConfig, steps_path: str | None, labels_path: str | None) -> None:
    ids = [p.proof_id for p in proofs]
    sp = out / "sample.json"
    if sp.exists():
        old = json.loads(sp.read_text())
        if old.get("proof_ids") != ids or old.get("seed") != seed:
            raise NotConfirmed(f"{sp} holds another sample (seed {old.get('seed')}); use another --out")
    sp.write_text(json.dumps({"proof_ids": ids, "n_proofs": n_proofs, "seed": seed, "conditions": list(conditions),
                              "models": cfg.models, "steps": steps_path, "labels": labels_path}, indent=1))


def submit_run(proofs: list[J.Proof], cfg: J.JudgeConfig, out: str | Path, *, confirm_usd: float | None,
               with_ordered: bool = False, seed: int = 0, n_proofs: int = cc.DEFAULT_PROOFS,
               client: Any = None, dry_run: bool = False, steps_path: str | None = None,
               labels_path: str | None = None, echo: Callable[[str], None] = print) -> list[str]:
    """Check the confirmation and the cap, then ``judge.submit``. Raises ``NotConfirmed`` or
    ``judge.BudgetExceeded`` before any API call when either fails."""
    out = Path(out)
    if (out / "batches.json").exists():
        ids = json.loads((out / "batches.json").read_text())["batch_ids"]
        raise NotConfirmed(f"{out} was already submitted (batches {', '.join(ids)}); run collect, "
                           "or use another --out for a new run")
    conditions = (SHUFFLED, ORDERED) if with_ordered else (SHUFFLED,)
    reqs, man = build(proofs, cfg, conditions, seed)
    est = J.estimate_cost(reqs, man, cfg)
    need = confirm_amount(est.total)
    if est.total > cfg.max_dollars:
        raise J.BudgetExceeded(f"estimated ${est.total:.2f} is over the ${cfg.max_dollars:.2f} cap; nothing submitted")
    if not dry_run:
        if confirm_usd is None:
            raise NotConfirmed(f"{est.summary()}\nNot submitted: pass --confirm-usd {need:.2f} (or more) to spend it.")
        if confirm_usd + 1e-9 < est.total:
            raise NotConfirmed(f"{est.summary()}\nNot submitted: --confirm-usd {confirm_usd:.2f} is below the "
                               f"estimate; pass --confirm-usd {need:.2f} or more.")
    out.mkdir(parents=True, exist_ok=True)
    _write_sample(out, proofs, conditions, seed, n_proofs, cfg, steps_path, labels_path)
    # judge.submit re-checks: min(--confirm-usd, config cap) must cover the estimate
    return J.submit(reqs, man, cfg, out, client=client, max_dollars=None if dry_run else confirm_usd,
                    dry_run=dry_run, echo=echo)


def map_back(labels: pd.DataFrame, manifest: dict[str, dict]) -> pd.DataFrame:
    """Shown step ids to true step numbers, per (proof, judge#condition)."""
    back = {(e["proof_id"], e["judge"]): e["back"] for e in manifest.values()}
    steps = [s if s == J.PROOF_LEVEL_STEP else int(back[(p, j)][str(s)])
             for p, j, s in zip(labels["proof_id"], labels["judge"], labels["step"])]
    return labels.assign(step=np.asarray(steps, dtype="int64"))


def batch_states(client: Any, batch_ids: list[str]) -> dict[str, str]:
    return {b: client.messages.batches.retrieve(b).processing_status for b in batch_ids}


def collect_run(out: str | Path, cfg: J.JudgeConfig, client: Any = None, wait: bool = True,
                sleep: Callable[[float], None] | None = None, echo: Callable[[str], None] = print) -> int:
    """Wait for (or check) the run's batches, then write labels.parquet with true step numbers.
    0 when written, 1 when batches are still running (``wait=False``)."""
    out = Path(out)
    batch_ids = json.loads((out / "batches.json").read_text())["batch_ids"]
    manifest = json.loads((out / "manifest.json").read_text())
    client = client or J.make_client()
    if wait:
        kw = {"sleep": sleep} if sleep is not None else {}
        J.wait(client, batch_ids, cfg.poll_seconds, cfg.timeout_hours, echo=echo, **kw)
    else:
        st = batch_states(client, batch_ids)
        if any(v != "ended" for v in st.values()):
            echo("still running: " + ", ".join(f"{b} {v}" for b, v in st.items()) + "; run collect again later")
            return 1
    labels, issues = J.collect(client, batch_ids, manifest)
    labels = map_back(labels, manifest)
    labels.to_parquet(out / "labels.parquet", index=False)
    (out / "issues.json").write_text(json.dumps(issues, indent=1))
    counts: dict[str, int] = {}
    for i in issues:
        counts[i["issue"]] = counts.get(i["issue"], 0) + 1
    echo(f"{len(labels)} labels written to {out / 'labels.parquet'}; issues: {counts or 'none'}")
    return 0


def status(out: str | Path) -> str:
    """Local state of a run folder; needs no key and no network."""
    out = Path(out)
    if not (out / "sample.json").exists():
        return f"no Claude context-control run in {out} yet (estimate, then submit --confirm-usd ...)"
    s = json.loads((out / "sample.json").read_text())
    msg = f"Claude context control in {out}: {len(s['proof_ids'])} proofs, conditions {', '.join(s['conditions'])}"
    if (out / "batches.json").exists():
        b = json.loads((out / "batches.json").read_text())
        msg += f"; submitted, batches {', '.join(b['batch_ids'])} (estimated ${b['estimated_dollars']:.2f})"
    else:
        msg += "; not submitted (requests written by a dry run only)" if (out / "requests.jsonl").exists() else ""
    if (out / "labels.parquet").exists():
        msg += f"; {len(pd.read_parquet(out / 'labels.parquet'))} labels collected"
    elif (out / "batches.json").exists():
        msg += "; not collected yet (collect)"
    if (out / "comparison.json").exists():
        c = json.loads((out / "comparison.json").read_text())
        cons = c["judges"].get("consensus", {}).get(c["main_contrast"], {})
        if cons:
            msg += (f"; consensus rho ordered {cc._f(cons['conditions']['ordered']['ratio'], 2)}, "
                    f"shuffled {cc._f(cons['conditions']['shuffled']['ratio'], 2)}")
    return msg


# --------------------------------------------------------------------------- compare


def content_space(steps: pd.DataFrame) -> tuple[pd.DataFrame, Any, Any]:
    """Row index per (proof, step) and TF-IDF of every goal state (full state and target), as in
    ``context_free.run``: the distances behind the content cells of ``order_excess``."""
    from .context_free import count_matrix, full_tokens, target_tokens, tfidf_all

    st = steps[KEY + ["state_before"]].copy()
    st["proof_id"] = st["proof_id"].astype(str)
    st["step"] = pd.to_numeric(st["step"]).astype("int64")
    st = st.drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    texts = st["state_before"].fillna("").astype(str).tolist()
    Xf = tfidf_all(count_matrix(texts, full_tokens))
    Xt = tfidf_all(count_matrix(texts, target_tokens))
    return st[KEY].assign(row=np.arange(len(st))), Xf, Xt


def content_matched(areas: dict[str, pd.DataFrame], space: tuple, n_boot: int = 1000, seed: int = 0) -> dict:
    """``context_free.order_excess`` for each condition on the same steps (so the same pairs and cells),
    with the content-matched ratio (1 - agree_adjacent_matched) / (1 - agree_far_matched), i.e. the
    inverse of its ``switch_factor``, and its CI (the inverted ``switch_factor_ci``)."""
    from .context_free import content_cells, lag_pairs, order_excess, row_cosine_distance

    rowmap, Xf, Xt = space
    seqs = {c: Sequences(a) for c, a in areas.items()}
    ref = next(iter(seqs.values()))
    if ref.N == 0:
        return {c: {"note": "no steps"} for c in seqs}
    for s in seqs.values():
        assert s.proofs == ref.proofs and np.array_equal(s.steps, ref.steps), "conditions must share steps"
    keys = pd.DataFrame({"proof_id": np.asarray(ref.proofs, dtype=object)[ref.pidx], "step": ref.steps})
    rows = keys.merge(rowmap, on=KEY, how="left")["row"]
    if rows.isna().any():
        raise ValueError(f"{int(rows.isna().sum())} labelled steps are not in the steps table")
    rows = rows.to_numpy("int64")
    I, Jx, LAG = lag_pairs(rows, ref.pidx, max_lag=10)
    if not (LAG >= 3).any():
        return {c: {"note": "no far pairs"} for c in seqs}
    dfull = row_cosine_distance(Xf, rows[I], rows[Jx])
    dtarg = row_cosine_distance(Xt, rows[I], rows[Jx])
    cell = content_cells(dfull, dtarg)
    out = {}
    for c, s in seqs.items():
        r = order_excess(s.y[I] == s.y[Jx], LAG, cell, ref.pidx[I], ref.P, n_boot=n_boot, seed=seed)
        pam, pfm = r["agree_adjacent_matched"], r["agree_far_matched"]
        r["matched_ratio"] = float((1 - pam) / (1 - pfm)) if pfm < 1 else float("nan")
        lo, hi = r["switch_factor_ci"]
        r["matched_ratio_ci"] = sorted(1 / v if v else float("nan") for v in (lo, hi))
        out[c] = r
    return out


def _areas(labels: pd.DataFrame, judge: str, proofs: set[str]) -> pd.DataFrame:
    a = cc._cond_areas(labels, judge)
    return a[a["proof_id"].isin(proofs)].reset_index(drop=True)


def _consensus(labels: pd.DataFrame, models: list[str], tag: Callable[[str], str]) -> pd.DataFrame:
    return J.consensus(labels, tag(models[0]), tag(models[1]))


def compare(out: str | Path, prod_labels: pd.DataFrame, steps: pd.DataFrame | None = None, n_boot: int = 2000,
            seed: int = 0, echo: Callable[[str], None] = print) -> dict:
    """Ordered vs shuffled switching per judge and for the consensus, with the content-matched ratio
    when ``steps`` (goal states) is given."""
    out = Path(out)
    sample = json.loads((out / "sample.json").read_text())
    models = list(sample["models"])
    proofs = set(map(str, sample["proof_ids"]))
    run = pd.read_parquet(out / "labels.parquet")
    run = run.assign(proof_id=run["proof_id"].astype(str))
    prod = prod_labels.assign(proof_id=prod_labels["proof_id"].astype(str))
    prod = prod[prod["proof_id"].isin(proofs) & prod["judge"].astype(str).isin(models)]
    fresh = bool(run["judge"].astype(str).isin([cond_judge(m, ORDERED) for m in models]).any())

    sources = {PRODUCTION: (prod, lambda m: m), SHUFFLED: (run, lambda m: cond_judge(m, SHUFFLED))}
    if fresh:
        sources[ORDERED] = (run, lambda m: cond_judge(m, ORDERED))
    contrasts = [(PRODUCTION, SHUFFLED)] + ([(ORDERED, SHUFFLED), (PRODUCTION, ORDERED)] if fresh else [])
    main = f"{ORDERED}_vs_{SHUFFLED}" if fresh else f"{PRODUCTION}_vs_{SHUFFLED}"
    space = content_space(steps) if steps is not None else None

    areas: dict[str, dict[str, pd.DataFrame]] = {}
    for name in models + ["consensus"]:
        areas[name] = {}
        for src, (lab, tag) in sources.items():
            if name == "consensus":
                cons = _consensus(lab, models, tag) if len(models) == 2 else J.labels_frame([])
                areas[name][src] = _areas(cons, J.CONSENSUS_JUDGE, proofs)
            else:
                areas[name][src] = _areas(lab, tag(name), proofs)

    res: dict = {"proofs_in_sample": len(proofs), "models": models, "fresh_ordered": fresh, "main_contrast": main,
                 "content_matched": space is not None, "judges": {}}
    per_proof = []
    for name, by_src in areas.items():
        res["judges"][name] = {}
        for a, b in contrasts:
            pair = cc.paired_switching(by_src[a], by_src[b], n_boot=n_boot, seed=seed)
            merged, common = pair.pop("_merged"), pair.pop("_areas")
            pair["labels"] = {"ordered": a, "shuffled": b}
            if space is not None and pair["steps_compared"]:
                pair["content_matched"] = content_matched(common, space, n_boot=min(n_boot, 1000), seed=seed)
            res["judges"][name][f"{a}_vs_{b}"] = pair
            per_proof.append(merged.assign(judge=name, contrast=f"{a}_vs_{b}"))
    if per_proof:
        pd.concat(per_proof, ignore_index=True).to_csv(out / "proofs.csv", index=False)
    (out / "comparison.json").write_text(json.dumps(res, indent=1, default=float))
    text = report(res)
    (out / "REPORT.md").write_text(text)
    echo(text)
    return res


def report(res: dict) -> str:
    f = cc._f
    lines = ["# Judge-context control: Claude API judges", "",
             f"{res['proofs_in_sample']} proofs (the Qwen control's sample). Switching is measured in the true step "
             "order on the steps labelled in both conditions; rho is the mean switch rate over the mean exact "
             "within-proof shuffle rate, with 95% proof-bootstrap CIs. The matched ratio is "
             "(1 - adjacent agreement) / (1 - far agreement) after reweighting far pairs (3+ labelled positions "
             "apart) to the adjacent pairs' goal-state content distances (context_free.order_excess).",
             "",
             "Ordered labels: " + ("a fresh ordered rerun (main rows) and the production labels"
                                   if res["fresh_ordered"] else "the existing production labels") + ".", "",
             "| judge | ordered from | proofs | steps | rho ordered | rho shuffled | shuffled - ordered "
             "| matched ordered | matched shuffled | kappa |",
             "|---|---|---|---|---|---|---|---|---|---|"]

    def ci(x, lo_hi):
        return f"{f(x, 2)} [{f(lo_hi[0], 2)}, {f(lo_hi[1], 2)}]"

    for name, by in res["judges"].items():
        for key, p in by.items():
            if p["labels"]["shuffled"] != SHUFFLED:
                continue
            o, s = p["conditions"]["ordered"], p["conditions"]["shuffled"]
            cm = p.get("content_matched", {})
            mo, ms = cm.get("ordered", {}), cm.get("shuffled", {})
            d = ci(p["ratio_difference"], p["ratio_difference_ci"]) if "ratio_difference" in p else "n/a"
            lines.append(
                f"| {name} | {p['labels']['ordered']} | {p['proofs_compared']} | {p['steps_compared']} "
                f"| {ci(o['ratio'], o['ratio_ci'])} | {ci(s['ratio'], s['ratio_ci'])} | {d} "
                f"| {ci(mo['matched_ratio'], mo['matched_ratio_ci']) if 'matched_ratio' in mo else 'n/a'} "
                f"| {ci(ms['matched_ratio'], ms['matched_ratio_ci']) if 'matched_ratio' in ms else 'n/a'} "
                f"| {f(p['step_agreement_ordered_vs_shuffled']['kappa'], 2)} |")
    retest = [(n, by[f"{PRODUCTION}_vs_{ORDERED}"]) for n, by in res["judges"].items()
              if f"{PRODUCTION}_vs_{ORDERED}" in by]
    if retest:
        lines += ["", "Run-to-run check, production vs fresh ordered labels (both in order):", ""]
        for n, p in retest:
            k = p["step_agreement_ordered_vs_shuffled"]
            lines.append(f"- {n}: kappa {f(k['kappa'], 2)}, raw agreement {f(k['raw_agreement'], 2)} on {k['n']} "
                         f"steps; rho {f(p['conditions']['ordered']['ratio'], 2)} vs "
                         f"{f(p['conditions']['shuffled']['ratio'], 2)}")
    lines += ["", "Reading: if the judges' coherence came from smoothing along the order they read, shuffled rho "
                  "rises toward 1 and the shuffled matched ratio rises above the ordered one. Shuffled values near "
                  "the ordered ones say the coherence is in the steps.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None, client: Any = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.claude_context_control",
                                 description="Judge-context control with the Claude API judges (Message Batches).")
    ap.add_argument("--config", default=str(J.DEFAULT_CONFIG))
    sub = ap.add_subparsers(dest="cmd", required=True)

    def data(p: argparse.ArgumentParser) -> None:
        p.add_argument("--run", default=cc.DEFAULT_RUN, help=f"pilot run folder (default {cc.DEFAULT_RUN})")
        p.add_argument("--steps", help="steps table (default <run>/judge/sample_steps.parquet)")
        p.add_argument("--labels", help="production labels (default <run>/judge/labels.parquet)")

    def sample(p: argparse.ArgumentParser) -> None:
        data(p)
        p.add_argument("--proofs", type=int, default=cc.DEFAULT_PROOFS)
        p.add_argument("--seed", type=int, default=0)

    e = sub.add_parser("estimate", help="tokens and USD per model and condition; no key, no network")
    sample(e)
    e.add_argument("--json", action="store_true")
    s = sub.add_parser("submit", help="create the batches; refuses without --confirm-usd >= the estimate")
    sample(s)
    s.add_argument("--out", default=str(DEFAULT_OUT))
    s.add_argument("--confirm-usd", type=float, help="the amount you agree to spend; must be >= the estimate")
    s.add_argument("--with-ordered", action="store_true", help="also a fresh ordered rerun (about twice the cost)")
    s.add_argument("--dry-run", action="store_true", help="write the requests and stop before any API call")
    c = sub.add_parser("collect", help="wait for the batches (resumable) and write labels.parquet")
    c.add_argument("--out", default=str(DEFAULT_OUT))
    c.add_argument("--no-wait", action="store_true", help="check once; exit 1 if still running")
    cp = sub.add_parser("compare", help="rho and content-matched ratio, ordered vs shuffled")
    data(cp)
    cp.add_argument("--out", default=str(DEFAULT_OUT))
    cp.add_argument("--n-boot", type=int, default=2000)
    cp.add_argument("--no-content", action="store_true", help="rho only (skip the goal-state distances)")
    st = sub.add_parser("status", help="local state of the run folder; no key, no network")
    st.add_argument("--out", default=str(DEFAULT_OUT))
    args = ap.parse_args(argv)
    cfg = J.load_config(args.config)

    if args.cmd == "status":
        print(status(args.out))
        return 0
    if args.cmd == "collect":
        if not (Path(args.out) / "batches.json").exists():
            print(f"nothing submitted in {args.out}", file=sys.stderr)
            return 1
        return collect_run(args.out, cfg, client=client, wait=not args.no_wait)

    steps_path, labels_path = default_paths(args.run, args.steps, args.labels)
    for p in (steps_path, labels_path):
        if not Path(p).exists():
            ap.error(f"no table at {p}")
    labels = J._read_table(labels_path)
    steps = J._read_table(steps_path)
    if args.cmd == "compare":
        if not (Path(args.out) / "labels.parquet").exists():
            print(f"no collected labels in {args.out}; run collect first", file=sys.stderr)
            return 1
        compare(args.out, labels, None if args.no_content else steps, n_boot=args.n_boot)
        return 0

    proofs = sample_proofs(steps, labels, cfg, args.proofs, args.seed)
    if args.cmd == "estimate":
        est = estimate(proofs, cfg, args.seed)
        print(json.dumps(est, indent=1) if args.json else estimate_table(est))
        return 0
    try:
        submit_run(proofs, cfg, args.out, confirm_usd=args.confirm_usd, with_ordered=args.with_ordered,
                   seed=args.seed, n_proofs=args.proofs, client=client, dry_run=args.dry_run,
                   steps_path=steps_path, labels_path=labels_path)
    except (NotConfirmed, J.BudgetExceeded) as exc:
        print(exc, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
