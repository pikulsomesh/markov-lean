"""Judge-context control with an NVIDIA-hosted judge (``nim-judge``): free, on the same proofs.

``python -m markov_lean.nim_context_control estimate|label|export|compare|status``

The same control as ``markov_lean.context_control`` (Qwen on the Mac) and
``markov_lean.claude_context_control`` (Claude, paid): read their docstrings and ``docs/context_control.md``.
The judges see a whole proof in order, so their area coherence could be the judge copying its
neighbours. Here a large NIM judge (``nim_judge``: NVIDIA's hosted API, free, about 40 requests a
minute) labels the same proofs twice:

* **ordered**: the proof as the Claude judges see it;
* **shuffled**: the same steps in a random order with random step ids (``context_control.shuffled_view``:
  same permutation and ids as the Qwen and Claude controls); answers are mapped back to true steps.

Both conditions are run fresh (the API costs nothing), with the same model, prompt (v1, the Claude
judges' prompt), decoding and answer budget as ``nim-judge label``, through one ``NimClient`` whose
``RateLimiter`` is shared by every worker and both conditions. The sample is the Qwen and Claude
controls' sample (``context_control.plan``, same seed): 300 proofs by default, 600 requests.

Labels are written as judges ``nim/<model>#ordered`` and ``nim/<model>#shuffled`` (``@v2`` before the
``#`` for prompt v2), in ``results/context_control/nim/<model>`` by default. That folder is outside
``<run>/judge/nim/``, so ``three_judges`` (which reads every label set there) never mistakes a control
condition for a third judge; ``three_judges.nim_judges`` also skips any ``#condition`` judge.

``compare`` is the Claude control's comparison for one judge: rho (mean switch rate over the mean exact
within-proof shuffle rate) per condition on the steps labelled in both, with proof-bootstrap CIs and the
paired difference (``context_control.paired_switching``), and the content-matched ratio of
``context_free.order_excess`` (``claude_context_control.content_matched``). It adds the agreement of each
condition with the Claude judges' production labels, the Claude consensus's own rho on the same proofs,
and a table of every context control on disk (Qwen, Claude, NIM). The within-proof matched ratio
rho_wp (``confound.py``, PR 83) is not on main yet; ``RHO_WP_NOTE`` marks where it goes.

The key is read from ``NVIDIA_API_KEY`` and never printed or written. ``estimate``, ``export``,
``compare`` and ``status`` make no request and need no key. Only public Mathlib proofs are sent.

Output folder: ``sample.json``, ``progress.jsonl`` (one line per proof and condition; resumable),
``labels.parquet``, ``summary.json``, ``nim_stats.json``, and from ``compare`` ``comparison.json``,
``proofs.csv`` and ``REPORT.md``.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Callable

import pandas as pd

from . import claude_context_control as ccc
from . import context_control as cc
from . import judge as J
from . import nim_judge as nj
from . import ollama_judge as oj
from . import prompts as P

ROOT = Path("results") / "context_control"
DEFAULT_ROOT = ROOT / "nim"
CONDITIONS = cc.CONDITIONS  # ("ordered", "shuffled")
FREE_TIER_RPM = 40.0
STATS = nj.STATS
RHO_WP_NOTE = ("rho_wp (within-proof matched ratio, confound.py) is not on main yet (PR 83); once it is, "
               "add it per condition next to rho and the content-matched ratio in compare()")


def default_out(model: str, prompt: str = P.DEFAULT_VERSION) -> Path:
    return DEFAULT_ROOT / (nj.slug(model) + ("" if prompt == P.DEFAULT_VERSION else "_" + prompt))


def cond_judge(model: str, prompt: str, condition: str) -> str:
    return f"{nj.judge_name(model, prompt)}#{condition}"


def sample_proofs(steps: pd.DataFrame, labels: pd.DataFrame | None, cfg: J.JudgeConfig,
                  n_proofs: int = cc.DEFAULT_PROOFS, seed: int = 0) -> list[J.Proof]:
    """The Qwen and Claude controls' sample (same function, same seed)."""
    return ccc.sample_proofs(steps, labels, cfg, n_proofs, seed)


def view(proof: J.Proof, condition: str, seed: int = 0) -> tuple[J.Proof, dict[int, int] | None, list[int]]:
    """What the judge is shown in ``condition``, the map back to true steps (None: already true) and the
    shown order in true step numbers."""
    if condition == "shuffled":
        return cc.shuffled_view(proof, seed)
    if condition == "ordered":
        return proof, None, [s.step for s in proof.steps]
    raise ValueError(f"unknown condition {condition!r}")


# --------------------------------------------------------------------------- estimate (no key, no network)


def estimate(proofs: list[J.Proof], settings: oj.LocalSettings, rpm: float = nj.DEFAULT_RPM,
             workers: int = nj.DEFAULT_WORKERS, seed: int = 0) -> dict:
    """Requests, prompt tokens (3 characters per token, errs high) and hours at the free tier's 40/min
    and at ``rpm``. Hosted answers also take time: ``workers`` requests in flight cap the rate at
    ``workers * 60 / seconds_per_answer``, shown for a few answer times."""
    n_req, ptok, budget = 0, 0, 0
    for p in proofs:
        for c in CONDITIONS:
            v, _, _ = view(p, c, seed)
            n_req += 1
            ptok += oj.estimated_prompt_tokens(v, settings)
            budget += settings.num_predict(len(v.steps))

    def minutes(r: float) -> float:
        return n_req / r if r > 0 else float("nan")

    latency = {str(s): round(minutes(min(rpm, workers * 60.0 / s)) / 60, 2) for s in (10, 20, 40)}
    return {"model": settings.model, "prompt": settings.prompt,
            "judges": [cond_judge(settings.model, settings.prompt, c) for c in CONDITIONS],
            "proofs": len(proofs), "conditions": list(CONDITIONS),
            "shown_steps": int(sum(len(p.steps) for p in proofs)),
            "requests": n_req, "requests_worst_case": n_req * (settings.retries + 1),
            "prompt_tokens": int(ptok), "answer_budget_tokens": int(budget),
            "hours_at_40_rpm": round(minutes(FREE_TIER_RPM) / 60, 2), "rpm": rpm,
            "hours_at_rpm": round(minutes(rpm) / 60, 2),
            "hours_at_rpm_worst_case": round(minutes(rpm) * (settings.retries + 1) / 60, 2),
            "workers": workers, "hours_if_answers_take_s": latency, "cost_usd": 0.0}


def estimate_table(e: dict) -> str:
    lat = ", ".join(f"{s} s: {h:.2f} h" for s, h in e["hours_if_answers_take_s"].items())
    return "\n".join([
        f"NIM context control, {e['model']} (prompt {e['prompt']}): {e['proofs']} proofs x {len(e['conditions'])} "
        f"conditions ({', '.join(e['conditions'])}), {e['shown_steps']:,} shown steps per condition.",
        f"Requests: {e['requests']} (up to {e['requests_worst_case']} if every proof needed every retry).",
        f"Prompt tokens about {e['prompt_tokens']:,} (3 chars/token, errs high); answer budget "
        f"{e['answer_budget_tokens']:,} tokens at most.",
        f"Time: {e['hours_at_40_rpm']:.2f} h ({e['hours_at_40_rpm'] * 60:.0f} min) at the free tier's 40 requests/min; "
        f"{e['hours_at_rpm']:.2f} h ({e['hours_at_rpm'] * 60:.0f} min) at --rpm {e['rpm']:g} "
        f"({e['hours_at_rpm_worst_case']:.2f} h worst case with retries).",
        f"With {e['workers']} workers, if each answer takes {lat}.",
        "Cost: $0 (NVIDIA's free API). Labels: " + ", ".join(e["judges"]) + ".",
    ])


def example_request(proof: J.Proof, settings: oj.LocalSettings, seed: int = 0) -> dict:
    """The first request of the run (the shuffled view of ``proof``), exactly as ``NimClient`` would
    send it with schema mode ``json_schema``; built offline."""
    v, _, _ = view(proof, "shuffled", seed)
    client = nj.NimClient("https://offline.invalid/v1", None, limiter=None, structured="json_schema")
    return client.request_body(oj.chat_body(v, settings))


def sending_banner(host: str, settings: oj.LocalSettings, n_proofs: int, n_requests: int, env_key: str) -> str:
    which = "the Claude judges' prompt" if settings.prompt == P.DEFAULT_VERSION else "opt-in"
    return (f"Sending to {host}: {n_requests} chat requests ({n_proofs} proofs, steps in order and shuffled), model "
            f"{settings.model}, prompt {settings.prompt} ({which}), "
            "temperature 0. Each request holds one public Mathlib proof: theorem name, statement, Lean tactics and "
            f"goal states, and nothing else. Key from ${env_key} (never printed or written). Cost: $0.")


# --------------------------------------------------------------------------- labelling


def label_unit(client: nj.NimClient, proof: J.Proof, condition: str, s: oj.LocalSettings, seed: int = 0,
               sleep: Callable[[float], None] = time.sleep) -> dict:
    """One proof in one condition, as a progress record ``{proof_id, <condition>: answer[, shown_order]}``
    whose rows carry the condition's judge name and the true step numbers."""
    v, back, order = view(proof, condition, seed)
    name = cond_judge(s.model, s.prompt, condition)
    try:
        res = nj.label_one(client, v, s, sleep=sleep)
    except nj.RetryableError as e:  # 429s or connection errors outlasted the retries
        res = oj.ProofResult(proof.proof_id, [], {"proof_id": proof.proof_id, "judge": name,
                                                  "issue": "server_error", "detail": str(e)[:300]}, 0, 0.0)
    ans = res.to_json()
    if ans.get("issue"):
        ans["issue"] = dict(ans["issue"], judge=name)
    ans["rows"] = cc._rename(res.rows, name, back)
    rec = {"proof_id": proof.proof_id, condition: ans}
    if condition == "shuffled":
        rec["shown_order"] = order
    return rec


def _write_sample(out: Path, settings: oj.LocalSettings, ids: list[str], n_proofs: int, seed: int,
                  host: str) -> None:
    sp = out / oj.SAMPLE
    if sp.exists():
        old = json.loads(sp.read_text())
        for key, new in (("model", settings.model), ("prompt", settings.prompt), ("seed", seed), ("proof_ids", ids)):
            if old.get(key) != new:
                raise nj.NimError(f"{out} holds another run ({key} differs: {str(old.get(key))[:60]}); "
                                  "use another --out")
    sp.write_text(json.dumps({"model": settings.model, "prompt": settings.prompt, "judge_prefix": nj.JUDGE_PREFIX,
                              "judges": {c: cond_judge(settings.model, settings.prompt, c) for c in CONDITIONS},
                              "n_proofs": n_proofs, "seed": seed, "proof_ids": ids, "endpoint": host,
                              "settings": dict(vars(settings))}, indent=1))


def run_label(steps: pd.DataFrame, out: str | Path, settings: oj.LocalSettings, *, client: nj.NimClient,
              cfg: J.JudgeConfig, labels: pd.DataFrame | None = None, n_proofs: int = cc.DEFAULT_PROOFS,
              seed: int = 0, workers: int = nj.DEFAULT_WORKERS, retry_failed: bool = False,
              limit_proofs: int | None = None, check_model: bool = True, max_consecutive_failures: int = 10,
              env_key: str = nj.DEFAULT_ENV_KEY, echo: Callable[[str], None] = print,
              sleep: Callable[[float], None] = time.sleep) -> int:
    """Label the sample in both conditions with ``workers`` threads sharing ``client`` (and its rate
    limiter). 0 when every proof has an answer in both conditions, 1 otherwise (run again to resume)."""
    settings.judge_prefix = nj.JUDGE_PREFIX
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    steps = steps.assign(proof_id=steps["proof_id"].astype(str))
    proofs = sample_proofs(steps, labels, cfg, n_proofs, seed)
    by_id = {p.proof_id: p for p in proofs}
    ids = [p.proof_id for p in proofs]
    _write_sample(out, settings, ids, n_proofs, seed, client.host)  # refuses another run's folder

    done = cc.read_progress(out / oj.PROGRESS)
    pending = [(i, cc._todo(done.get(i), retry_failed)) for i in ids]
    pending = [(i, need) for i, need in pending if need]
    if limit_proofs is not None:
        pending = pending[:limit_proofs]
    units = [(i, c) for i, need in pending for c in need]  # both conditions of a proof back to back
    echo(sending_banner(client.host, settings, len(pending), len(units), env_key))
    if check_model:  # the first request: a model list, which carries only the key
        nj.require_served(client, settings.model)
    rpm = client.limiter.max_rpm if client.limiter else float("nan")
    echo(f"{len(ids)} proofs in the sample, {len(ids) - len(pending)} done in both conditions, {len(units)} "
         f"requests now; {workers} workers, {rpm:g} requests/min shared.")

    t0 = time.monotonic()
    finished = consecutive = 0
    stopped: str | None = None
    queue = iter(units)
    running: dict[Future, tuple[str, str]] = {}
    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        with open(out / oj.PROGRESS, "a") as log:
            def top_up() -> None:
                while len(running) < max(1, workers) * 2 and stopped is None:
                    u = next(queue, None)
                    if u is None:
                        return
                    running[pool.submit(label_unit, client, by_id[u[0]], u[1], settings, seed, sleep)] = u

            top_up()
            while running:
                fin, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for fut in fin:
                    pid, cond = running.pop(fut)
                    rec = fut.result()
                    log.write(json.dumps(rec) + "\n")
                    log.flush()
                    finished += 1
                    st = rec[cond]["status"]
                    consecutive = consecutive + 1 if st == "server_error" else 0
                    if consecutive >= max_consecutive_failures and stopped is None:
                        stopped = (f"{consecutive} requests in a row failed on the server side (last: "
                                   f"{(rec[cond].get('issue') or {}).get('detail', '')[:120]}). Stopping; run again "
                                   "to resume.")
                        echo(stopped)
                    if finished % 20 == 0 or finished == len(units) or st not in ("ok", "partial"):
                        el = time.monotonic() - t0
                        per_min = finished / el * 60 if el > 0 else float("nan")
                        left = (len(units) - finished) / per_min if per_min > 0 else float("nan")
                        echo(f"[{finished}/{len(units)}] {pid} {cond}: {st}; {per_min:.1f} requests/min, about "
                             f"{left:.0f} min left; 429s so far {client.http_429}")
                top_up()
    except KeyboardInterrupt:  # the memory guard stops jobs with SIGINT; progress is already on disk
        stopped = "Stopped. Run the same command again to resume."
        echo(stopped)
    finally:
        pool.shutdown(wait=stopped is None, cancel_futures=stopped is not None)

    el = time.monotonic() - t0
    (out / STATS).write_text(json.dumps({
        "judges": [cond_judge(settings.model, settings.prompt, c) for c in CONDITIONS], "endpoint": client.host,
        "workers": workers, "requests_this_session": finished, "seconds_this_session": round(el, 1),
        "http_requests": client.requests, "http_429": client.http_429, "server_errors": client.server_errors,
        "structured_mode": client.mode, "rpm_start": client.limiter.max_rpm if client.limiter else None,
        "rpm_end": round(client.limiter.rpm, 1) if client.limiter else None, "stopped": stopped}, indent=1))
    cc.export(out, echo=echo)
    return 0 if stopped is None and cc.complete(out) else 1


# --------------------------------------------------------------------------- compare


def _claude_reference(api: pd.DataFrame, proofs: set[str]) -> dict[str, pd.DataFrame]:
    """Areas frames of each Claude judge in the production labels and of their consensus, on ``proofs``."""
    api = api.assign(proof_id=api["proof_id"].astype(str), judge=api["judge"].astype(str))
    api = api[api["proof_id"].isin(proofs)]
    names = sorted({j for j in api["judge"] if j.startswith("claude-")},
                   key=lambda j: (0 if "haiku" in j else 1 if "sonnet" in j else 2, j))
    ref = {n: cc._cond_areas(api, n) for n in names}
    if len(names) >= 2:
        ref["consensus"] = cc._cond_areas(J.consensus(api, names[0], names[1]), J.CONSENSUS_JUDGE)
    elif J.CONSENSUS_JUDGE in set(api["judge"]):
        ref["consensus"] = cc._cond_areas(api, J.CONSENSUS_JUDGE)
    return {k: v for k, v in ref.items() if len(v)}


def compare(out: str | Path, steps: pd.DataFrame | None = None, api_labels: pd.DataFrame | None = None,
            n_boot: int = 2000, seed: int = 0, root: str | Path | None = ROOT,
            echo: Callable[[str], None] = print) -> dict:
    """Ordered vs shuffled switching for the NIM judge on the steps labelled in both conditions, with the
    content-matched ratio when ``steps`` (goal states) is given and the Claude labels when given."""
    out = Path(out)
    sample = json.loads((out / oj.SAMPLE).read_text())
    model, prompt = sample["model"], sample.get("prompt", P.DEFAULT_VERSION)
    labels = pd.read_parquet(out / "labels.parquet")
    done = cc.read_progress(out / oj.PROGRESS)
    ok = {p for p, rec in done.items() if all(rec.get(c, {}).get("status") == "ok" for c in CONDITIONS)}
    a = {c: cc._cond_areas(labels, cond_judge(model, prompt, c)) for c in CONDITIONS}
    a = {c: v[v["proof_id"].isin(ok)].reset_index(drop=True) for c, v in a.items()}
    pair = cc.paired_switching(a["ordered"], a["shuffled"], n_boot=n_boot, seed=seed)
    merged, common = pair.pop("_merged"), pair.pop("_areas")
    res: dict = {"judge": nj.judge_name(model, prompt), "condition_judges": sample.get("judges"),
                 "endpoint": sample.get("endpoint"),
                 "proofs_in_sample": len(sample.get("proof_ids", [])), "proofs_ok_in_both": len(ok), **pair,
                 "content_matched": None, "rho_wp": None, "rho_wp_note": RHO_WP_NOTE}
    po = labels[labels["step"] == J.PROOF_LEVEL_STEP]
    pa = {c: po[po["judge"].astype(str) == cond_judge(model, prompt, c)][["proof_id", "msc"]]
          .rename(columns={"msc": "area"}).assign(step=J.PROOF_LEVEL_STEP) for c in CONDITIONS}
    res["proof_agreement_ordered_vs_shuffled"] = cc._kappa(pa["ordered"], pa["shuffled"])
    if steps is not None and pair["steps_compared"]:
        res["content_matched"] = ccc.content_matched(common, ccc.content_space(steps), n_boot=min(n_boot, 1000),
                                                     seed=seed)
    if api_labels is not None and len(api_labels) and len(merged):
        ref = _claude_reference(api_labels, set(merged["proof_id"]))
        res["claude"] = {n: {"agreement_with_ordered": cc._kappa(common["ordered"], r),
                             "agreement_with_shuffled": cc._kappa(common["shuffled"], r),
                             "switching_same_proofs": cc._summ(cc.proof_stats(r))} for n, r in ref.items()}
    merged.to_csv(out / "proofs.csv", index=False)
    if root is not None:
        res["all_controls"] = across_controls(root, also={str(out / "comparison.json"): res})
    (out / "comparison.json").write_text(json.dumps(res, indent=1, default=float))
    text = report(res)
    (out / "REPORT.md").write_text(text)
    echo(text)
    return res


def _row(name: str, pair: dict, path: str) -> dict:
    o, s = pair["conditions"]["ordered"], pair["conditions"]["shuffled"]
    cm = pair.get("content_matched") or {}
    return {"judge": name, "file": path, "proofs": pair.get("proofs_compared"), "steps": pair.get("steps_compared"),
            "rho_ordered": o.get("ratio"), "rho_ordered_ci": o.get("ratio_ci"),
            "rho_shuffled": s.get("ratio"), "rho_shuffled_ci": s.get("ratio_ci"),
            "difference": pair.get("ratio_difference"), "difference_ci": pair.get("ratio_difference_ci"),
            "matched_ordered": (cm.get("ordered") or {}).get("matched_ratio"),
            "matched_shuffled": (cm.get("shuffled") or {}).get("matched_ratio"),
            "kappa": (pair.get("step_agreement_ordered_vs_shuffled") or {}).get("kappa")}


def across_controls(root: str | Path, also: dict[str, dict] | None = None) -> list[dict]:
    """One row per judge from every context control's ``comparison.json`` under ``root``: the Qwen control
    (one judge), the Claude control (each judge and the consensus, main contrast) and NIM controls."""
    found: dict[str, dict] = {}
    root = Path(root)
    if root.exists():
        for p in sorted(root.rglob("comparison.json")):
            try:
                found[str(p.resolve())] = json.loads(p.read_text())
            except (OSError, json.JSONDecodeError):
                continue
    found.update({str(Path(k).resolve()): v for k, v in (also or {}).items()})
    rows = []
    for path, d in found.items():
        try:
            if isinstance(d.get("judges"), dict) and "main_contrast" in d:  # the Claude control
                for name, by in d["judges"].items():
                    if d["main_contrast"] in by and by[d["main_contrast"]].get("steps_compared"):
                        rows.append(_row(name, by[d["main_contrast"]], path))
            elif "conditions" in d and d.get("steps_compared"):
                rows.append(_row(d.get("judge", Path(path).parent.name), d, path))
        except (KeyError, TypeError, AttributeError):
            continue
    return rows


def report(res: dict) -> str:
    f = cc._f

    def ci(x, lo_hi) -> str:
        lo_hi = lo_hi or [None, None]
        return f"{f(x, 2)} [{f(lo_hi[0], 2)}, {f(lo_hi[1], 2)}]"

    o, s = res["conditions"]["ordered"], res["conditions"]["shuffled"]
    lines = [f"# Judge-context control: {res['judge']} (NVIDIA-hosted)", "",
             f"{res['proofs_compared']} proofs and {res['steps_compared']} steps labelled in both conditions "
             f"({res['proofs_ok_in_both']} of {res['proofs_in_sample']} proofs answered cleanly in both; the Qwen and "
             "Claude controls' sample). Switching is measured in the true step order; rho is the mean switch rate "
             "over the mean exact within-proof shuffle rate, with 95% proof-bootstrap CIs.", "",
             "| condition | switches per move | shuffle | rho [95% CI] | matched ratio [95% CI] "
             "| proofs with a switch |",
             "|---|---|---|---|---|---|"]
    cm = res.get("content_matched") or {}
    for name, c, key in (("steps in order", o, "ordered"), ("steps shuffled", s, "shuffled")):
        m = cm.get(key) or {}
        mr = ci(m["matched_ratio"], m.get("matched_ratio_ci")) if "matched_ratio" in m else "n/a"
        lines.append(f"| {name} | {f(c['switch_rate'])} | {f(c['shuffle_rate'])} | {ci(c['ratio'], c['ratio_ci'])} "
                     f"| {mr} | {f(c['has_switch'])} |")
    for n, d in (res.get("claude") or {}).items():
        sw = d["switching_same_proofs"]
        lines.append(f"| Claude {n} (production, in order), same proofs | {f(sw['switch_rate'])} | "
                     f"{f(sw['shuffle_rate'])} | {f(sw['ratio'], 2)} | | {f(sw['has_switch'])} |")
    if "ratio_difference" in res:
        lines += ["", f"Shuffled minus ordered rho: {ci(res['ratio_difference'], res['ratio_difference_ci'])} "
                      "(paired bootstrap over proofs)."]
    k, kp = res["step_agreement_ordered_vs_shuffled"], res["proof_agreement_ordered_vs_shuffled"]
    lines += ["", f"Step labels, ordered vs shuffled: kappa {f(k['kappa'], 2)}, "
                  f"raw agreement {f(k['raw_agreement'], 2)} "
                  f"on {k['n']} steps. Proof labels: kappa {f(kp['kappa'], 2)} on {kp['n']} proofs."]
    if res.get("claude"):
        lines += ["", "Agreement with the Claude judges' production step labels (Cohen's kappa, steps):", ""]
        for n, d in res["claude"].items():
            ao, as_ = d["agreement_with_ordered"], d["agreement_with_shuffled"]
            lines.append(f"- {n}: ordered {f(ao['kappa'], 2)} ({ao['n']}), shuffled {f(as_['kappa'], 2)} ({as_['n']})")
    rows = res.get("all_controls") or []
    if rows:
        lines += ["", "## Every judge-context control on disk", "",
                  "| judge | proofs | steps | rho ordered | rho shuffled | shuffled - ordered | matched ordered "
                  "| matched shuffled | kappa |", "|---|---|---|---|---|---|---|---|---|"]
        for r in rows:
            lines.append(f"| {r['judge']} | {r['proofs']} | {r['steps']} | {ci(r['rho_ordered'], r['rho_ordered_ci'])} "
                         f"| {ci(r['rho_shuffled'], r['rho_shuffled_ci'])} | {ci(r['difference'], r['difference_ci'])} "
                         f"| {f(r['matched_ordered'], 2)} | {f(r['matched_shuffled'], 2)} | {f(r['kappa'], 2)} |")
    lines += ["", "Reading: if the judge's coherence came from smoothing along the order it reads, shuffled rho rises "
                  "toward 1 and the shuffled matched ratio rises above the ordered one. Shuffled values near the "
                  "ordered ones say the coherence is in the steps, for this judge; its agreement with the Claude "
                  "labels says how far that carries over to them.", "", f"Not yet here: {RHO_WP_NOTE}.", ""]
    return "\n".join(lines)


# --------------------------------------------------------------------------- status and CLI


def status(out: str | Path) -> str:
    out = Path(out)
    if not (out / oj.SAMPLE).exists():
        return f"no NIM context-control run in {out} yet (estimate, then label)"
    sample = json.loads((out / oj.SAMPLE).read_text())
    ids = sample.get("proof_ids", [])
    done = cc.read_progress(out / oj.PROGRESS)
    finished = sum(1 for i in ids if not cc._todo(done.get(i), False))
    ok = sum(1 for i in ids if all((done.get(i) or {}).get(c, {}).get("status") == "ok" for c in CONDITIONS))
    msg = (f"NIM context control, {sample.get('model')} ({out}): {finished}/{len(ids)} proofs answered in both "
           f"conditions, {ok} ok in both")
    if (out / "comparison.json").exists():
        c = json.loads((out / "comparison.json").read_text())["conditions"]
        msg += f"; rho ordered {cc._f(c['ordered']['ratio'], 2)}, shuffled {cc._f(c['shuffled']['ratio'], 2)}"
    elif cc.complete(out):
        msg += "; ready to compare"
    return msg


def main(argv: list[str] | None = None, client_factory: Callable[[], nj.NimClient] | None = None,
         sleep: Callable[[float], None] = time.sleep, echo: Callable[[str], None] = print) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.nim_context_control",
                                 description="Judge-context control with an NVIDIA-hosted judge (free).")
    ap.add_argument("--config", default=str(J.DEFAULT_CONFIG), help="judge config (prompt limits)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def data(p: argparse.ArgumentParser) -> None:
        p.add_argument("--run", default=cc.DEFAULT_RUN, help=f"pilot run folder (default {cc.DEFAULT_RUN})")
        p.add_argument("--steps", help="steps table (default <run>/judge/sample_steps.parquet)")
        p.add_argument("--labels", help="Claude production labels (default <run>/judge/labels.parquet)")

    def run_opts(p: argparse.ArgumentParser, model_required: bool = True) -> None:
        data(p)
        p.add_argument("--model", required=model_required, default=None if model_required else "<model>",
                       help="model id from `markov-lean nim-judge models`")
        p.add_argument("--prompt", choices=list(P.PROMPTS), default=P.DEFAULT_VERSION)
        p.add_argument("--proofs", type=int, default=cc.DEFAULT_PROOFS)
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--rpm", type=float, default=nj.DEFAULT_RPM,
                       help=f"requests per minute (default {nj.DEFAULT_RPM:g})")
        p.add_argument("--workers", type=int, default=nj.DEFAULT_WORKERS)
        p.add_argument("--max-tokens", type=int, default=nj.DEFAULT_MIN_TOKENS, help="answer budget floor")
        p.add_argument("--retries", type=int, default=3)

    e = sub.add_parser("estimate", help="requests, tokens and hours at 40 requests/min; no key, no network")
    run_opts(e, model_required=False)
    e.add_argument("--json", action="store_true")
    e.add_argument("--example", action="store_true", help="also print the first request body as it would be sent")
    lb = sub.add_parser("label", help="label the sample, steps in order and shuffled (resumable)")
    run_opts(lb)
    lb.add_argument("--out", help="output folder (default results/context_control/nim/<model>)")
    lb.add_argument("--base-url", default=nj.DEFAULT_BASE_URL)
    lb.add_argument("--api-key-env", default=nj.DEFAULT_ENV_KEY)
    lb.add_argument("--timeout", type=float, default=300.0)
    lb.add_argument("--structured", choices=["auto", *nj.STRUCTURED_MODES], default="auto")
    lb.add_argument("--thinking", action="store_true", help="let reasoning models think (off, as in nim-judge)")
    lb.add_argument("--limit-proofs", type=int)
    lb.add_argument("--retry-failed", action="store_true")
    ex = sub.add_parser("export", help="rewrite labels.parquet and summary.json from the progress log; no network")
    ex.add_argument("--out", required=True)
    cp = sub.add_parser("compare", help="rho and content-matched ratio, ordered vs shuffled; no network")
    data(cp)
    cp.add_argument("--out", required=True)
    cp.add_argument("--n-boot", type=int, default=2000)
    cp.add_argument("--no-content", action="store_true", help="rho only (skip the goal-state distances)")
    cp.add_argument("--partial", action="store_true", help="compare before every proof is answered")
    cp.add_argument("--controls-root", default=str(ROOT), help="where to look for the other controls' results")
    st = sub.add_parser("status", help="local state of the run folder; no network")
    st.add_argument("--out", required=True)
    st.add_argument("--check", action="store_true", help="exit 1 unless both conditions are answered for every proof")
    args = ap.parse_args(argv)

    if args.cmd == "status":
        echo(status(args.out))
        return 0 if not args.check or cc.complete(args.out) else 1
    if args.cmd == "export":
        cc.export(args.out, echo=echo)
        return 0

    steps_path, labels_path = ccc.default_paths(args.run, args.steps, args.labels)
    if not Path(steps_path).exists():
        ap.error(f"no steps table at {steps_path}")
    labels = J._read_table(labels_path) if Path(labels_path).exists() else None
    if args.cmd == "compare":
        if not (Path(args.out) / "labels.parquet").exists():
            print(f"no labels in {args.out}; run label first", file=sys.stderr)
            return 1
        if not args.partial and not cc.complete(args.out):
            print(f"labelling in {args.out} is not finished; resume it, or pass --partial", file=sys.stderr)
            return 1
        compare(args.out, None if args.no_content else J._read_table(steps_path), labels, n_boot=args.n_boot,
                root=args.controls_root, echo=echo)
        return 0

    cfg = J.load_config(args.config)
    s = nj.settings_for(args.model, args.prompt, retries=args.retries, seed=args.seed, min_tokens=args.max_tokens)
    steps = J._read_table(steps_path)
    if args.cmd == "estimate":
        steps = steps.assign(proof_id=steps["proof_id"].astype(str))
        proofs = sample_proofs(steps, labels, cfg, args.proofs, args.seed)
        est = estimate(proofs, s, args.rpm, args.workers, args.seed)
        echo(json.dumps(est, indent=1) if args.json else estimate_table(est))
        if args.example and proofs:
            echo(f"First request (proof {proofs[0].proof_id}, shuffled), as it would be sent:")
            echo(json.dumps(example_request(proofs[0], s, args.seed), indent=1, ensure_ascii=False))
        return 0

    def factory() -> nj.NimClient:
        if client_factory is not None:
            return client_factory()
        return nj.make_client(args.base_url, args.api_key_env, args.rpm, args.timeout, args.structured,
                              thinking=args.thinking)

    try:
        return run_label(steps, args.out or default_out(args.model, args.prompt), s, client=factory(), cfg=cfg,
                         labels=labels, n_proofs=args.proofs, seed=args.seed, workers=args.workers,
                         retry_failed=args.retry_failed, limit_proofs=args.limit_proofs, env_key=args.api_key_env,
                         echo=echo, sleep=sleep)
    except nj.NimError as exc:
        print(exc.args[0], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
