"""One goal per call: a free NVIDIA-hosted judge that never sees a step's neighbours.

    python -m markov_lean.one_goal estimate|label|export|status   (scripts/one_goal_judge.sh on the Mac)

The production judges read a whole proof in one request, so part of their area coherence could be the
judge reading neighbouring goals (mock reviews D4 and C8).  Here one model on NVIDIA's free API
(``nim_judge``) labels:

* **batched**: each sampled proof in one request, exactly as ``nim-judge label`` and the context
  controls send it (prompt v1, the Claude judges' prompt);
* **one_goal**: every shown step of the same proofs in a request of its own: the theorem name, its
  statement (the proof's initial goal), the step's tactic and the goal before it.  The goal after the step
  (which is the next step's goal) is not shown, and the step is numbered 1, so the request carries nothing
  about the step's neighbours or its position.  ``--view goal`` also hides the theorem name and statement;

both with the same model, prompt, decoding, answer budget and rate limiter, in the same hours.  The proofs
are the context controls' sample (``context_control.plan``, seed 0, 300 proofs), so the result sits next to
the shuffled-order controls.  The one-goal judge also labels every step of the expert sample
(``data/expert/items.json``), so its labels can be scored against the expert's.

``--view proof`` (``proof_view``) instead shows each sampled proof whole, theorem name hidden, and asks for ONE
target step per request, twice (repeats 0 and 1), under prompt ``pv1``, the production prompt without its bookkeeping
line; the answer echoes the step number it labelled, and ``echo.parquet`` holds asked and echoed steps.  No batched
request is sent in this view.  ``--view proof_bare`` is its leakage test (``proof_view.bare_target_view``): the same
requests with every tactic hidden ("(not shown)") and every name in the goals that could cite Mathlib replaced by a
placeholder, so the judge reads only the sequence of goals.  ``--repeats 1`` asks each step once (repeat 0 only).

Labels: judges ``nim/<model>#batched`` and ``nim/<model>#one_goal`` (``#one_goal_bare`` for ``--view
goal``, ``nim/<model>@pv1#proof_view_r0`` and ``#proof_view_r1`` for ``--view proof``, ``#proof_bare_r0`` and
``#proof_bare_r1`` for ``--view proof_bare``), true step numbers, in
``results/one_goal/<model>/``.  The analysis is ``calibration.py
one-goal``: ``rho_wp`` per condition on the same pairs and the calibrated ratio batched / one-goal.

The key is read from ``NVIDIA_API_KEY`` and never printed or written; ``estimate``, ``export`` and
``status`` make no request and need no key.  Only public Mathlib proofs are sent.  No Anthropic key is
read or used.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from concurrent.futures import FIRST_COMPLETED, Future, ThreadPoolExecutor, wait
from pathlib import Path
from typing import Callable

import pandas as pd

from . import context_control as cc
from . import judge as J
from . import nim_context_control as ncc
from . import nim_judge as nj
from . import ollama_judge as oj
from . import prompts as P
from . import proof_view as PV

DEFAULT_ROOT = Path("results") / "one_goal"
DEFAULT_ITEMS = Path("data") / "expert" / "items.json"
VIEWS = ("statement", "goal", "proof", "proof_bare")
# the views that show the whole proof and label one target step per request, and their condition names
PROOF_VIEWS = {"proof": PV.CONDITION, "proof_bare": PV.BARE_CONDITION}
HIDDEN = "(not shown)"
PROGRESS = "progress.jsonl"
SAMPLE = "sample.json"


def default_out(model: str, view: str = "statement") -> Path:
    return DEFAULT_ROOT / (nj.slug(model) + ("" if view == "statement" else "_" + view))


def cond_name(condition: str, view: str, repeat: int | None = None) -> str:
    if condition in PV.CONDITIONS:
        return f"{condition}_r{int(repeat or 0)}"
    return condition if condition == "batched" or view == "statement" else "one_goal_bare"


def judge_for(model: str, prompt: str, condition: str, view: str = "statement", repeat: int | None = None) -> str:
    return f"{nj.judge_name(model, prompt)}#{cond_name(condition, view, repeat)}"


def prompt_for(view: str, prompt: str) -> str:
    """The proof views have their own prompt (``pv1``), which no other view may use."""
    if view in PROOF_VIEWS:
        if prompt not in (P.DEFAULT_VERSION, P.PROOF_VIEW_VERSION):
            raise ValueError(f"--view {view} uses prompt {P.PROOF_VIEW_VERSION}, not {prompt}")
        return P.PROOF_VIEW_VERSION
    if prompt == P.PROOF_VIEW_VERSION:
        raise ValueError(f"prompt {P.PROOF_VIEW_VERSION} labels one target step; use it with --view proof or "
                         "--view proof_bare")
    return prompt


def data_paths(run: str, steps: str | None, labels: str | None) -> tuple[str, str]:
    """The Mac layout (``<run>/judge/``) when it exists, else the committed copy in ``data/repro`` (the same
    tables), else the older cloud copy in ``data/pilot3``."""
    s, lab = ncc.ccc.default_paths(run, steps, labels)
    for cand in ("data/repro/pilot_steps.parquet", "data/pilot3/sample_steps.parquet"):
        if steps is None and not Path(s).exists() and Path(cand).exists():
            s = cand
    for cand in ("data/repro/pilot_judge_labels.parquet", "data/pilot3/judge_labels.parquet"):
        if labels is None and not Path(lab).exists() and Path(cand).exists():
            lab = cand
    return s, lab


def run_file(labels_path: str | Path, name: str) -> Path:
    """A run folder's ``sample.json`` or ``summary.json`` for the labels at ``labels_path``: the file beside
    the labels when it exists (a run folder), else ``<stem>_sample.json`` / ``<stem>_summary.json`` with the
    ``_labels`` suffix dropped (the copies in ``data/repro/error_persistence``, e.g.
    ``step_one_goal_bare_labels.parquet`` -> ``step_one_goal_bare_sample.json``)."""
    labels_path = Path(labels_path)
    own = labels_path.parent / name
    if own.exists():
        return own
    stem = labels_path.stem[:-len("_labels")] if labels_path.stem.endswith("_labels") else labels_path.stem
    alt = labels_path.parent / f"{stem}_{name}"
    return alt if alt.exists() else own


# --------------------------------------------------------------------------- units


def goal_view(theorem: str, statement: str, step: J.Step, view: str = "statement") -> J.Proof:
    """A one-step proof holding only this goal: numbered 1, with the goal after it hidden."""
    if view not in VIEWS:
        raise ValueError(f"unknown view {view!r}")
    shown = J.Step(step=1, tactic=step.tactic, state_before=step.state_before, state_after=HIDDEN)
    if view == "goal":
        theorem, statement = HIDDEN, HIDDEN
    return J.Proof(proof_id="one-goal", theorem=theorem, statement=statement, steps=[shown], n_steps_total=1)


def expert_steps(steps: pd.DataFrame, items_path: str | Path, cfg: J.JudgeConfig) -> list[tuple[J.Proof, int]]:
    """(proof as the judges see it, true step) for each item of the expert sample, built from the steps
    table with the judges' truncation."""
    p = Path(items_path)
    if not p.exists():
        return []
    want = {(str(it["proof_id"]), int(it["step"])) for it in json.loads(p.read_text())["items"]}
    pids = {w[0] for w in want}
    sub = steps[steps["proof_id"].astype(str).isin(pids)]
    out = []
    for proof in J.proofs_from_steps(sub, max_steps=10 ** 6, max_state_chars=cfg.max_state_chars):
        for s in proof.steps:
            if (proof.proof_id, s.step) in want:
                out.append((proof, s.step))
    return out


def plan_units(proofs: list[J.Proof], expert: list[tuple[J.Proof, int]], view: str = "statement",
               repeats: tuple[int, ...] = PV.REPEATS) -> list[dict]:
    """Expert steps first (a few hundred requests), then each sampled proof: its batched request followed
    by one request per shown step, so a stopped run leaves whole proofs.  In the proof views: no batched
    request, and each step twice (every shown step at repeat 0, then every shown step at repeat 1), or once
    with ``repeats=(0,)``."""
    if view in PROOF_VIEWS:
        return plan_proof_view(proofs, expert, PROOF_VIEWS[view], repeats)
    units = []
    for proof, step in expert:
        units.append({"key": f"{proof.proof_id}|one_goal|{step}", "proof_id": proof.proof_id,
                      "condition": "one_goal", "step": step, "set": "expert"})
    for proof in proofs:
        units.append({"key": f"{proof.proof_id}|batched", "proof_id": proof.proof_id, "condition": "batched",
                      "step": None, "set": "proofs"})
        for s in proof.steps:
            units.append({"key": f"{proof.proof_id}|one_goal|{s.step}", "proof_id": proof.proof_id,
                          "condition": "one_goal", "step": s.step, "set": "proofs"})
    seen, out = set(), []
    for u in units:  # an expert step that is also a sampled proof's step is asked once
        if u["key"] not in seen:
            seen.add(u["key"])
            out.append(u)
    return out


def _pv_unit(proof_id: str, step: int, repeat: int, set_: str, condition: str = PV.CONDITION) -> dict:
    return {"key": f"{proof_id}|{condition}|{step}|r{repeat}", "proof_id": proof_id, "condition": condition,
            "step": step, "repeat": repeat, "set": set_}


def plan_proof_view(proofs: list[J.Proof], expert: list[tuple[J.Proof, int]], condition: str = PV.CONDITION,
                    repeats: tuple[int, ...] = PV.REPEATS) -> list[dict]:
    if not repeats or not set(repeats) <= set(PV.REPEATS):
        raise ValueError(f"repeats must be a non-empty subset of {PV.REPEATS}")
    units = [_pv_unit(p.proof_id, st, r, "expert", condition) for p, st in expert for r in repeats]
    for proof in proofs:
        units += [_pv_unit(proof.proof_id, s.step, r, "proofs", condition) for r in repeats for s in proof.steps]
    seen, out = set(), []
    for u in units:
        if u["key"] not in seen:
            seen.add(u["key"])
            out.append(u)
    return out


def label_proof_view(client: nj.NimClient, unit: dict, proof: J.Proof, s: oj.LocalSettings,
                     sleep: Callable[[float], None] = time.sleep) -> dict:
    cond = unit["condition"]
    name = judge_for(s.model, s.prompt, cond, "proof", unit["repeat"])
    rs = PV.repeat_settings(s, unit["repeat"])
    res = PV.label_target(client, PV.view_for(cond)(proof, unit["step"]), rs, name, sleep=sleep)
    ans = res.to_json()
    if ans.get("issue"):
        ans["issue"] = dict(ans["issue"], judge=name, proof_id=proof.proof_id)
    return {"key": unit["key"], "proof_id": proof.proof_id, "condition": cond, "step": unit["step"],
            "repeat": unit["repeat"], "set": unit["set"], "answer": ans}


def label_unit(client: nj.NimClient, unit: dict, proof: J.Proof, s: oj.LocalSettings, view: str,
               sleep: Callable[[float], None] = time.sleep) -> dict:
    cond = unit["condition"]
    if cond in PV.CONDITIONS:
        return label_proof_view(client, unit, proof, s, sleep)
    name = judge_for(s.model, s.prompt, cond, view)
    if cond == "batched":
        shown, back = proof, None
    else:
        st = next(x for x in proof.steps if x.step == unit["step"])
        shown, back = goal_view(proof.theorem, proof.statement, st, view), {1: unit["step"]}
    try:
        res = nj.label_one(client, shown, s, sleep=sleep)
    except nj.RetryableError as e:
        res = oj.ProofResult(proof.proof_id, [], {"proof_id": proof.proof_id, "judge": name,
                                                  "issue": "server_error", "detail": str(e)[:300]}, 0, 0.0)
    ans = res.to_json()
    rows = []
    for r in res.rows:
        r = dict(r, judge=name, proof_id=proof.proof_id)
        if back is not None:
            if int(r["step"]) == J.PROOF_LEVEL_STEP:
                continue  # a one-goal request's "proof label" is about one goal; not kept
            r["step"] = back.get(int(r["step"]), r["step"])
        rows.append(r)
    ans["rows"] = rows
    if ans.get("issue"):
        ans["issue"] = dict(ans["issue"], judge=name, proof_id=proof.proof_id)
    return {"key": unit["key"], "proof_id": proof.proof_id, "condition": cond, "step": unit["step"],
            "set": unit["set"], "answer": ans}


def read_progress(path: str | Path) -> dict[str, dict]:
    done: dict[str, dict] = {}
    p = Path(path)
    if not p.exists():
        return done
    for line in p.read_text().splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue  # a line cut off by a stop
        done[rec["key"]] = rec
    return done


# HTTP 400 and 404 answers that say the hosted model itself was down, not that the request was wrong: NVIDIA marks a
# model "DEGRADED" for a while and then serves it again, so these are sent again on resume like server errors.
UNAVAILABLE = re.compile(r"DEGRADED|cannot be invoked|not served for chat", re.I)


def _model_unavailable(r: dict) -> bool:
    a = r.get("answer") or {}
    return a.get("status") == "bad_request" and bool(UNAVAILABLE.search(str((a.get("issue") or {}).get("detail", ""))))


def todo(units: list[dict], done: dict[str, dict], retry_failed: bool = False) -> list[dict]:
    out = []
    for u in units:
        r = done.get(u["key"])
        st = None if r is None else r["answer"]["status"]
        if st is None or st in oj.RETRY_ON_RESUME or (retry_failed and st != "ok") or _model_unavailable(r):
            out.append(u)
    return out


# --------------------------------------------------------------------------- estimate


def estimate(units: list[dict], by_id: dict[str, J.Proof], s: oj.LocalSettings, view: str,
             rpm: float = nj.DEFAULT_RPM, workers: int = nj.DEFAULT_WORKERS) -> dict:
    ptok = 0
    for u in units:
        proof = by_id[u["proof_id"]]
        if u["condition"] == "batched":
            ptok += oj.estimated_prompt_tokens(proof, s)
        elif u["condition"] in PV.CONDITIONS:
            ptok += oj.estimated_prompt_tokens(PV.view_for(u["condition"])(proof, u["step"]), s)
        else:
            st = next(x for x in proof.steps if x.step == u["step"])
            ptok += oj.estimated_prompt_tokens(goal_view(proof.theorem, proof.statement, st, view), s)
    n = len(units)
    kinds = pd.Series([f"{u['set']}:{u['condition']}" for u in units]).value_counts().to_dict()
    reps = len({u.get("repeat", 0) for u in units}) or len(PV.REPEATS)
    return {"model": s.model, "prompt": s.prompt, "view": view, "requests": n, "by_kind": kinds, "repeats": reps,
            "proofs": len({u["proof_id"] for u in units if u["set"] == "proofs"}),
            "prompt_tokens": int(ptok), "hours_at_rpm": round(n / rpm / 60, 2), "rpm": rpm,
            "hours_at_40_rpm": round(n / 40 / 60, 2), "workers": workers,
            "hours_if_answers_take_s": {str(t): round(n / min(rpm, workers * 60.0 / t) / 60, 2) for t in (10, 20, 40)},
            "cost_usd": 0.0}


def estimate_text(e: dict) -> str:
    k = e["by_kind"]
    lat = ", ".join(f"{t} s: {h:.1f} h" for t, h in e["hours_if_answers_take_s"].items())
    if e["view"] in PROOF_VIEWS:
        c = PROOF_VIEWS[e["view"]]
        what = ("the whole proof in every request" if e["view"] == "proof" else
                "the whole proof in every request, tactics and Mathlib names hidden")
        first = (f"Proof view, {e['model']} (prompt {e['prompt']}, view {e['view']}): {e['requests']:,} requests to "
                 f"send now: {k.get('expert:' + c, 0)} expert-sample step requests and "
                 f"{k.get('proofs:' + c, 0)} step requests of {e['proofs']:,} proofs (each step "
                 f"{'once' if e.get('repeats', 2) == 1 else 'twice'}, {what}).")
    else:
        first = (f"One-goal judge, {e['model']} (prompt {e['prompt']}, view {e['view']}): {e['requests']:,} requests "
                 f"to send now: {k.get('expert:one_goal', 0)} expert-sample steps, {k.get('proofs:batched', 0)} proofs "
                 f"batched, {k.get('proofs:one_goal', 0)} steps of those proofs one at a time.")
    return "\n".join([first,
        f"Prompt tokens about {e['prompt_tokens']:,} (3 chars/token, errs high). Cost: $0 (NVIDIA's free API).",
        f"Time: {e['hours_at_rpm']:.1f} h at --rpm {e['rpm']:g} ({e['hours_at_40_rpm']:.1f} h at 40/min); with "
        f"{e['workers']} workers, if each answer takes {lat}.",
    ])


# --------------------------------------------------------------------------- run


def export(out: str | Path, echo: Callable[[str], None] = print) -> dict:
    """labels.parquet and summary.json from the progress log (first ok answer per step and judge)."""
    out = Path(out)
    done = read_progress(out / PROGRESS)
    rows = [r for rec in done.values() for r in rec["answer"].get("rows", [])]
    lab = J.labels_frame(rows)
    if len(lab):
        lab = lab.drop_duplicates(["proof_id", "step", "judge"]).reset_index(drop=True)
    lab.to_parquet(out / "labels.parquet", index=False)
    st: dict[str, dict[str, int]] = {}
    for rec in done.values():
        k = f"{rec['set']}:{rec['condition']}"
        s = rec["answer"]["status"]
        st.setdefault(k, {})[s] = st.setdefault(k, {}).get(s, 0) + 1
    summ = {"status": st, "label_rows": int(len(lab)),
            "judges": sorted(lab["judge"].astype(str).unique().tolist()) if len(lab) else []}
    if any(rec.get("condition") in PV.CONDITIONS for rec in done.values()):
        echo_df = PV.echo_frame(done)
        echo_df.to_parquet(out / "echo.parquet", index=False)
        summ["echo"] = PV.echo_summary(echo_df)
    (out / "summary.json").write_text(json.dumps(summ, indent=1))
    echo(f"{len(lab):,} label rows -> {out / 'labels.parquet'}; " +
         "; ".join(f"{k}: " + ", ".join(f"{s} {n}" for s, n in v.items()) for k, v in sorted(st.items())))
    return summ


def status(out: str | Path) -> tuple[str, bool]:
    out = Path(out)
    if not (out / SAMPLE).exists():
        return f"no one-goal run in {out} yet", False
    sample = json.loads((out / SAMPLE).read_text())
    keys = sample["unit_keys"]
    done = read_progress(out / PROGRESS)
    answered = [k for k in keys if k in done and done[k]["answer"]["status"] not in oj.RETRY_ON_RESUME]
    ok = sum(1 for k in keys if k in done and done[k]["answer"]["status"] == "ok")
    complete = len(answered) == len(keys)
    return (f"one-goal judge {sample['model']} ({out}): {len(answered):,}/{len(keys):,} requests answered, "
            f"{ok:,} ok" + ("; complete" if complete else "; run submit again to resume")), complete


def run_label(steps: pd.DataFrame, out: str | Path, s: oj.LocalSettings, *, client: nj.NimClient,
              cfg: J.JudgeConfig, labels: pd.DataFrame | None, view: str = "statement",
              n_proofs: int = cc.DEFAULT_PROOFS, seed: int = 0, items: str | Path | None = DEFAULT_ITEMS,
              workers: int = nj.DEFAULT_WORKERS, retry_failed: bool = False, limit: int | None = None,
              check_model: bool = True, max_consecutive_failures: int = 10, echo: Callable[[str], None] = print,
              sleep: Callable[[float], None] = time.sleep, repeats: tuple[int, ...] = PV.REPEATS) -> int:
    s.judge_prefix = nj.JUDGE_PREFIX
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    steps = steps.assign(proof_id=steps["proof_id"].astype(str))
    proofs = ncc.sample_proofs(steps, labels, cfg, n_proofs, seed)
    expert = expert_steps(steps, items, cfg) if items else []
    by_id = {p.proof_id: p for p in proofs}
    for p, _ in expert:
        by_id.setdefault(p.proof_id, p)
    units = plan_units(proofs, expert, view, repeats)
    sp = out / SAMPLE
    meta = {"model": s.model, "prompt": s.prompt, "view": view, "seed": seed, "n_proofs": n_proofs,
            "proof_ids": [p.proof_id for p in proofs], "expert_items": str(items) if expert else None,
            "unit_keys": [u["key"] for u in units], "endpoint": client.host,
            "judges": ({f"{PROOF_VIEWS[view]}_r{r}": judge_for(s.model, s.prompt, PROOF_VIEWS[view], view, r)
                        for r in repeats}
                       if view in PROOF_VIEWS else
                       {c: judge_for(s.model, s.prompt, c, view) for c in ("batched", "one_goal")}),
            "temperature": s.temperature, "retry_temperature": max(s.temperature, 0.3), "decoding_seed": s.seed,
            "max_tokens": s.num_predict(1)}
    if sp.exists():
        old = json.loads(sp.read_text())
        for k in ("model", "prompt", "view", "seed", "proof_ids"):
            if old.get(k) != meta[k]:
                raise nj.NimError(f"{out} holds another run ({k} differs); use another --out")
    sp.write_text(json.dumps(meta, indent=1))
    pending = todo(units, read_progress(out / PROGRESS), retry_failed)
    if limit is not None:
        pending = pending[:limit]
    echo(f"Sending to {client.host}: {len(pending):,} chat requests, model {s.model}, prompt {s.prompt}, "
         f"temperature {s.temperature:g}, view {view}. Each request holds one public Mathlib proof or one goal of it. "
         f"Key from ${nj.DEFAULT_ENV_KEY} (never printed or written). Cost: $0.")
    if not pending:
        export(out, echo)
        return 0
    if check_model:
        nj.require_served(client, s.model)
    t0 = time.monotonic()
    finished = consecutive = 0
    stopped: str | None = None
    queue = iter(pending)
    running: dict[Future, dict] = {}
    pool = ThreadPoolExecutor(max_workers=max(1, workers))
    try:
        with open(out / PROGRESS, "a") as log:
            def top_up() -> None:
                while len(running) < max(1, workers) * 2 and stopped is None:
                    u = next(queue, None)
                    if u is None:
                        return
                    running[pool.submit(label_unit, client, u, by_id[u["proof_id"]], s, view, sleep)] = u

            top_up()
            while running:
                fin, _ = wait(list(running), return_when=FIRST_COMPLETED)
                for fut in fin:
                    u = running.pop(fut)
                    rec = fut.result()
                    log.write(json.dumps(rec) + "\n")
                    log.flush()
                    finished += 1
                    st = rec["answer"]["status"]
                    consecutive = consecutive + 1 if st == "server_error" else 0
                    if consecutive >= max_consecutive_failures and stopped is None:
                        stopped = (f"{consecutive} requests in a row failed on the server side. Stopping; run "
                                   "again to resume.")
                        echo(stopped)
                    if finished % 50 == 0 or finished == len(pending) or st not in ("ok", "partial"):
                        el = time.monotonic() - t0
                        per_min = finished / el * 60 if el > 0 else float("nan")
                        left = (len(pending) - finished) / per_min if per_min > 0 else float("nan")
                        echo(f"[{finished}/{len(pending)}] {u['key'][:70]}: {st}; {per_min:.1f}/min, about "
                             f"{left:.0f} min left; 429s {client.http_429}")
                top_up()
    except KeyboardInterrupt:
        stopped = "Stopped. Run the same command again to resume."
        echo(stopped)
    finally:
        pool.shutdown(wait=stopped is None, cancel_futures=stopped is not None)
    (out / nj.STATS).write_text(json.dumps({
        "requests_this_session": finished, "seconds_this_session": round(time.monotonic() - t0, 1),
        "http_requests": client.requests, "http_429": client.http_429, "server_errors": client.server_errors,
        "structured_mode": client.mode, "stopped": stopped}, indent=1))
    export(out, echo)
    return 0 if stopped is None and status(out)[1] else 1


# --------------------------------------------------------------------------- CLI


def main(argv: list[str] | None = None, client_factory: Callable[[], nj.NimClient] | None = None,
         sleep: Callable[[float], None] = time.sleep, echo: Callable[[str], None] = print) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.one_goal",
                                 description="One goal per call: a free NVIDIA-hosted judge without neighbours.")
    ap.add_argument("--config", default=str(J.DEFAULT_CONFIG))
    sub = ap.add_subparsers(dest="cmd", required=True)

    def opts(p: argparse.ArgumentParser, model_required: bool = True) -> None:
        p.add_argument("--run", default=cc.DEFAULT_RUN)
        p.add_argument("--steps")
        p.add_argument("--labels", help="Claude production labels, used only to draw the context controls' sample")
        p.add_argument("--items", default=str(DEFAULT_ITEMS), help="expert sample; '' to leave it out")
        p.add_argument("--model", required=model_required, default=None if model_required else "<model>")
        p.add_argument("--prompt", choices=list(P.PROMPTS), default=P.DEFAULT_VERSION)
        p.add_argument("--view", choices=VIEWS, default="statement")
        p.add_argument("--proofs", type=int, default=cc.DEFAULT_PROOFS)
        p.add_argument("--seed", type=int, default=0)
        p.add_argument("--rpm", type=float, default=nj.DEFAULT_RPM)
        p.add_argument("--workers", type=int, default=nj.DEFAULT_WORKERS)
        p.add_argument("--max-tokens", type=int, default=nj.DEFAULT_MIN_TOKENS)
        p.add_argument("--repeats", type=int, choices=(1, 2), default=2,
                       help="proof views: ask each step twice (repeats 0 and 1) or once (repeat 0)")
        p.add_argument("--retries", type=int, default=3)
        p.add_argument("--out")

    e = sub.add_parser("estimate", help="requests and hours; no key, no network")
    opts(e, model_required=False)
    e.add_argument("--example", action="store_true", help="print the first one-goal request body")
    lb = sub.add_parser("label", help="label (resumable)")
    opts(lb)
    lb.add_argument("--base-url", default=nj.DEFAULT_BASE_URL)
    lb.add_argument("--api-key-env", default=nj.DEFAULT_ENV_KEY)
    lb.add_argument("--timeout", type=float, default=300.0)
    lb.add_argument("--structured", choices=["auto", *nj.STRUCTURED_MODES], default="auto")
    lb.add_argument("--limit", type=int, help="send at most this many requests now")
    lb.add_argument("--retry-failed", action="store_true")
    ex = sub.add_parser("export", help="labels.parquet from the progress log; no network")
    ex.add_argument("--out", required=True)
    stt = sub.add_parser("status", help="local state; no network")
    stt.add_argument("--out", required=True)
    stt.add_argument("--check", action="store_true", help="exit 1 unless every request is answered")
    a = ap.parse_args(argv)

    if a.cmd == "export":
        export(a.out, echo)
        return 0
    if a.cmd == "status":
        msg, complete = status(a.out)
        echo(msg)
        return 0 if complete or not a.check else 1
    steps_path, labels_path = data_paths(a.run, a.steps, a.labels)
    if not Path(steps_path).exists():
        ap.error(f"no steps table at {steps_path}")
    labels = J._read_table(labels_path) if Path(labels_path).exists() else None
    cfg = J.load_config(a.config)
    try:
        prompt = prompt_for(a.view, a.prompt)
    except ValueError as exc:
        ap.error(str(exc))
    s = nj.settings_for(a.model, prompt, retries=a.retries, seed=a.seed, min_tokens=a.max_tokens)
    steps = J._read_table(steps_path).assign(proof_id=lambda d: d["proof_id"].astype(str))
    out = a.out or default_out(a.model, a.view)
    if a.cmd == "estimate":
        proofs = ncc.sample_proofs(steps, labels, cfg, a.proofs, a.seed)
        expert = expert_steps(steps, a.items, cfg) if a.items else []
        by_id = {p.proof_id: p for p in proofs}
        for p, _ in expert:
            by_id.setdefault(p.proof_id, p)
        units = plan_units(proofs, expert, a.view, PV.REPEATS[:a.repeats])
        if Path(out, PROGRESS).exists():
            units = todo(units, read_progress(Path(out) / PROGRESS))
        echo(estimate_text(estimate(units, by_id, s, a.view, a.rpm, a.workers)))
        if a.example and proofs:
            p = proofs[0]
            client = nj.NimClient("https://offline.invalid/v1", None, limiter=None, structured="json_schema")
            shown = (PV.view_for(PROOF_VIEWS[a.view])(p, p.steps[0].step) if a.view in PROOF_VIEWS
                     else goal_view(p.theorem, p.statement, p.steps[0], a.view))
            body = client.request_body(oj.chat_body(shown, s, num_predict=s.num_predict(1)))
            echo(f"First request of the proof sample ({p.proof_id}, step {p.steps[0].step}):")
            echo(json.dumps(body, indent=1, ensure_ascii=False))
        return 0

    def factory() -> nj.NimClient:
        if client_factory is not None:
            return client_factory()
        return nj.make_client(a.base_url, a.api_key_env, a.rpm, a.timeout, a.structured)

    try:
        return run_label(steps, out, s, client=factory(), cfg=cfg, labels=labels, view=a.view, n_proofs=a.proofs,
                         seed=a.seed, items=a.items or None, workers=a.workers, retry_failed=a.retry_failed,
                         limit=a.limit, echo=echo, sleep=sleep, repeats=PV.REPEATS[:a.repeats])
    except nj.NimError as exc:
        print(exc.args[0], file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
