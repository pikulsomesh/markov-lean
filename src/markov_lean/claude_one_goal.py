"""One goal per call with the Claude judges (Message Batches, half price).

``python -m markov_lean.claude_one_goal plan|advance|export|status``

The Claude counterpart of ``markov_lean.one_goal`` (the free NVIDIA run): every step of the sampled Mathlib
proofs is labelled in a request of its own, holding only that step's tactic and goal (``one_goal.goal_view``),
with the production system prompt, user prompt, schema, effort and max_tokens of ``configs/judge.yaml``.

Design (``DEFAULT_DESIGN``, chosen by the author on Dec 15 2026):

* ``claude-haiku-5-5``: the 2,000-proof sample (``nim_context_control.sample_proofs``, seed 0) and the expert
  sample, each step twice in each of two views: ``statement`` (theorem name and statement shown) and ``goal``
  (both hidden); plus one whole-proof request per sampled proof with the production prompt minus its
  bookkeeping line (``prompts.BOOKKEEPING_LINE``).
* ``claude-sonnet-5-5``: the first 300 proofs of the same sample and the expert sample, each step once in each
  view.

Judge names in ``labels.parquet`` (true step numbers): ``<model>#one_goal`` (statement view),
``<model>#one_goal_bare`` (goal view), a ``_r2`` suffix for the second repeat, and
``<model>#no_bookkeeping`` (whole proof; its proof-level row keeps step -1). One-goal answers' proof-level
codes are dropped: the request shows one step, so they say nothing about the proof.

Spending is staged so a wrong estimate cannot run far: ``advance`` first submits a pilot of ``PILOT`` requests
per model (the requests are in a fixed shuffled order, so the pilot is a random slice). Only when the pilot
has ended does it project the whole run from the pilot's billed tokens; it submits the rest only if that projection
is within ``--max-usd`` (default $68, the amount approved; never above the $85 cap per submit of
``configs/judge.yaml``). The heuristic estimate of ``plan`` (3 characters per token, 400 thinking tokens per
request) errs high and is held to the $85 cap only.
Otherwise it stops and writes the projection to ``state.json``. A request is never submitted twice: every
submit is recorded in ``state.json`` and ``advance`` returns right after it so the caller can save the folder.

This module never reads, prints or writes the API key; the SDK reads ANTHROPIC_API_KEY.

A second design, ``CONTEXTS_DESIGN`` (``--design contexts``, approved Dec 15 2026, capped at $33), labels the
same 2,000 proofs with ``claude-haiku-5-5`` once in each of two more contexts, both with the theorem name and
statement hidden as in the goal view: ``neighbours`` (the judged step shown between the steps before and after
it in the proof, numbered 1 to 3, and only the middle label kept) and ``premises`` (the goal view with the
names of the lemmas the tactic cites, from ``data/repro/premise_labels.parquet``, added under the tactic).
Judge names: ``<model>#neighbours_bare`` and ``<model>#premises_bare``.

A third design, ``PROOF_VIEW_DESIGN`` (``--design proof_view``, capped at $16 and run only on the author's yes),
labels the same 2,000 proofs with ``claude-haiku-5-5`` once in the ``proof`` view of ``markov_lean.proof_view``:
each request shows the whole proof as the judges see it (theorem name hidden, statement kept) and asks for the
area of one target step, under prompt ``pv1``; the answer echoes the step number it labelled, and both numbers
are kept. Judge name: ``<model>#proof_view``. It is the Claude counterpart of the free StepFun proof-view run.

A fourth design, ``NO_PROOF_LABEL_DESIGN`` (``--design no_proof_label``, approved by the author on Dec 16 2026,
capped at $16), asks ``claude-haiku-5-5`` for every step's label of the 2,000 proofs in one whole-proof request,
twice, with the production prompt minus its bookkeeping line and minus its whole-proof line, and a schema with no
proof-level field. It differs from ``<model>#no_bookkeeping`` only in not asking for the proof's own area, so the
two show whether that request pulls the step labels together. Judge names: ``<model>#no_proof_label`` and
``<model>#no_proof_label_r2``.

A sixth design, ``PROOF_VIEW_WIDE_DESIGN`` (``--design proof_view_wide``, approved by the author on Dec 19 2026,
capped at $18), labels 2,000 proofs drawn uniformly at random (seed 0) from the Mathlib proofs outside the
2,114-proof context sample, once, in the ``proof`` view (whole proof shown, one target step per request), with
``claude-haiku-5-5``. Its judge name, ``<model>#proof_view``, matches the first proof-view run's, and the proof sets
are disjoint. These proofs also have whole-proof and goal-only Haiku labels, so the three readings compare on a
random sample.

A fifth design, ``ONE_GOAL_WIDE_DESIGN`` (``--design one_goal_wide``, approved by the author on Dec 17 2026,
capped at $18), labels every Mathlib proof the API judges labelled that is not already in
``data/repro/claude_one_goal/labels.parquet``, once, in the goal view (theorem name and statement hidden), with
``claude-haiku-5-5``. Its judge name, ``<model>#one_goal_bare``, matches the first run's, and the two proof sets
are disjoint, so together they cover every proof.

Exit codes of ``advance``: 0 all labels collected, 10 something was submitted (save the folder, then call
again), 3 waiting on batches, 2 stopped by the budget check.
"""
from __future__ import annotations

import argparse
import gzip
import json
import random
import sys
import time
from pathlib import Path
from typing import Any, Callable

import pandas as pd

from . import judge as J
from . import nim_context_control as ncc
from . import one_goal as og
from . import prompts as P
from . import proof_view as pv

DEFAULT_OUT = Path("results") / "claude_one_goal"
VIEWS = ("statement", "goal")
NO_BK = "no_bookkeeping"
NO_PL = "no_proof_label"
PILOT = 2000
ALL = 10**9  # "every proof" for a design whose sample is the whole set
CHUNK = 10000
DEFAULT_MAX_USD = 68.0  # the author's approved amount (Dec 15 2026); gates the projection from billed tokens
NEIGHBOURS = "neighbours"
PREMISES = "premises"
PROOF_VIEW = pv.CONDITION
DEFAULT_PREMISES = Path("data") / "repro" / "premise_labels.parquet"

DEFAULT_DESIGN = {
    "seed": 0,
    "proofs": 2000,
    "models": {
        "claude-haiku-5-5": {"proofs": 2000, "repeats": 2, "expert": True, "no_bookkeeping": True},
        "claude-sonnet-5-5": {"proofs": 300, "repeats": 1, "expert": True, "no_bookkeeping": False},
    },
}

CONTEXTS_DESIGN = {
    "seed": 0,
    "proofs": 2000,
    "views": (NEIGHBOURS, PREMISES),
    "max_usd": 33.0,
    "out": Path("results") / "claude_contexts",
    "models": {
        "claude-haiku-5-5": {"proofs": 2000, "repeats": 1, "expert": False, "no_bookkeeping": False},
    },
}
PROOF_VIEW_DESIGN = {
    "seed": 0,
    "proofs": 2000,
    "views": (PROOF_VIEW,),
    "max_usd": 16.0,
    "out": Path("results") / "claude_proof_view",
    "prefix": "pv",
    "models": {
        "claude-haiku-5-5": {"proofs": 2000, "repeats": 1, "expert": False, "no_bookkeeping": False},
    },
}
NO_PROOF_LABEL_DESIGN = {
    "seed": 0,
    "proofs": 2000,
    "views": (NO_PL,),
    "max_usd": 16.0,
    "out": Path("results") / "claude_no_proof_label",
    "prefix": "np",
    "whole_proof_views": (NO_PL,),
    "models": {
        "claude-haiku-5-5": {"proofs": 2000, "repeats": 2, "expert": False, "no_bookkeeping": False},
    },
}
ONE_GOAL_WIDE_DESIGN = {
    "seed": 0,
    "proofs": "rest",
    "exclude": Path("data") / "repro" / "claude_one_goal" / "labels.parquet",
    "views": ("goal",),
    "max_usd": 18.0,
    "out": Path("results") / "claude_one_goal_wide",
    "prefix": "ow",
    "heuristic_to_config_cap": True,  # the heuristic errs high ($19 here, ~$15 billed at the first run's rate)
    "models": {
        "claude-haiku-5-5": {"proofs": ALL, "repeats": 1, "expert": False, "no_bookkeeping": False},
    },
}
PROOF_VIEW_WIDE_DESIGN = {
    "seed": 0,
    "proofs": "rest_random",
    "n_rest": 2000,
    "exclude": Path("data") / "repro" / "claude_one_goal" / "labels.parquet",
    "views": (PROOF_VIEW,),
    "max_usd": 18.0,
    "out": Path("results") / "claude_proof_view_wide",
    "prefix": "pw",
    "heuristic_to_config_cap": True,
    "models": {
        "claude-haiku-5-5": {"proofs": ALL, "repeats": 1, "expert": False, "no_bookkeeping": False},
    },
}
DESIGNS = {"one_goal": DEFAULT_DESIGN, "proof_view_wide": PROOF_VIEW_WIDE_DESIGN, "one_goal_wide": ONE_GOAL_WIDE_DESIGN, "contexts": CONTEXTS_DESIGN, "proof_view": PROOF_VIEW_DESIGN,
           "no_proof_label": NO_PROOF_LABEL_DESIGN}

SYSTEM_NO_BOOKKEEPING = J.SYSTEM_PROMPT.replace(" " + P.BOOKKEEPING_LINE, "")
if SYSTEM_NO_BOOKKEEPING == J.SYSTEM_PROMPT:  # the production prompt changed; this copy must be redone by hand
    raise RuntimeError("production prompt no longer holds the bookkeeping line")
SYSTEM_NO_PROOF_LABEL = SYSTEM_NO_BOOKKEEPING.replace("\n\n" + P.WHOLE_PROOF_LINE, "")
if SYSTEM_NO_PROOF_LABEL == SYSTEM_NO_BOOKKEEPING:  # the production prompt changed; this copy must be redone by hand
    raise RuntimeError("production prompt no longer holds the whole-proof line")


def output_schema_no_proof_label() -> dict:
    """``judge.output_schema`` without the proof-level code and confidence."""
    schema = J.output_schema()
    schema["properties"] = {"steps": schema["properties"]["steps"]}
    schema["required"] = ["steps"]
    return schema


def judge_name(model: str, condition: str, repeat: int = 1) -> str:
    if condition == NO_BK:
        return f"{model}#{NO_BK}"
    if condition == NO_PL:
        return f"{model}#{NO_PL}" if repeat == 1 else f"{model}#{NO_PL}_r{repeat}"
    if condition in (NEIGHBOURS, PREMISES):
        base = f"{model}#{condition}_bare"
        return base if repeat == 1 else f"{base}_r{repeat}"
    if condition == PROOF_VIEW:
        base = f"{model}#{PROOF_VIEW}"
        return base if repeat == 1 else f"{base}_r{repeat}"
    base = f"{model}#one_goal" if condition == "statement" else f"{model}#one_goal_bare"
    return base if repeat == 1 else f"{base}_r{repeat}"


# --------------------------------------------------------------------------- plan


def plan_units(proofs: list[J.Proof], expert: list[tuple[J.Proof, int]], design: dict = DEFAULT_DESIGN) -> list[list]:
    """Every request as [custom_id, model, set, condition, repeat, proof_id, true_step] in submit order.

    true_step is -1 for a whole-proof request. The order is shuffled once with the design's seed, per model,
    so any prefix (the pilot) is a random slice of that model's requests."""
    units: list[list] = []
    for mi, (model, m) in enumerate(design["models"].items()):
        mine: list[tuple] = []
        for view in design.get("views", VIEWS):
            for r in range(1, m["repeats"] + 1):
                for p in proofs[: m["proofs"]]:
                    if view in design.get("whole_proof_views", ()):  # one request per proof
                        mine.append((model, "proofs", view, r, p.proof_id, -1))
                        continue
                    for s in p.steps:
                        mine.append((model, "proofs", view, r, p.proof_id, s.step))
                if m["expert"]:
                    for p, step in expert:
                        mine.append((model, "expert", view, r, p.proof_id, step))
        if m["no_bookkeeping"]:
            for p in proofs[: m["proofs"]]:
                mine.append((model, "proofs", NO_BK, 1, p.proof_id, -1))
        random.Random(design["seed"] * 1000 + mi).shuffle(mine)
        tag = "h" if "haiku" in model else "s" if "sonnet" in model else f"m{mi}"
        prefix = design.get("prefix", "og" if "views" not in design else "cx")
        units += [[f"{prefix}-{tag}-{i:07d}", *u] for i, u in enumerate(mine)]
    return units


def proof_index(proofs: list[J.Proof], expert: list[tuple[J.Proof, int]]) -> dict[str, J.Proof]:
    by_id = {p.proof_id: p for p in proofs}
    for p, _ in expert:
        by_id.setdefault(p.proof_id, p)
    return by_id


def neighbour_view(proof: J.Proof, step: int) -> tuple[J.Proof, int]:
    """The judged step between its neighbours in the proof (as the judges see the proof), theorem and statement
    hidden, renumbered from 1; returns the proof and the judged step's shown number."""
    idx = next(i for i, x in enumerate(proof.steps) if x.step == step)
    lo = max(0, idx - 1)
    window = proof.steps[lo: idx + 2]
    shown = [J.Step(step=k + 1, tactic=x.tactic, state_before=x.state_before,
                    state_after=x.state_after if k < len(window) - 1 else og.HIDDEN) for k, x in enumerate(window)]
    return J.Proof(proof_id="neighbours", theorem=og.HIDDEN, statement=og.HIDDEN, steps=shown,
                   n_steps_total=len(shown)), idx - lo + 1


def premise_view(proof: J.Proof, step: int, premises: dict[tuple[str, int], str]) -> J.Proof:
    """The goal view (names hidden) with the names of the lemmas the tactic cites under the tactic."""
    st = next(x for x in proof.steps if x.step == step)
    cited = (premises.get((proof.proof_id, int(step))) or "").split()
    note = ", ".join(cited) if cited else "none recorded"
    st = J.Step(step=st.step, tactic=f"{st.tactic}\n(lemmas cited by this tactic: {note})",
                state_before=st.state_before, state_after=st.state_after)
    return og.goal_view(proof.theorem, proof.statement, st, "goal")


def load_premises(path: str | Path | None) -> dict[tuple[str, int], str]:
    if not path or not Path(path).exists():
        return {}
    pl = pd.read_parquet(path, columns=["proof_id", "step", "cited"])
    return {(str(r.proof_id), int(r.step)): (r.cited or "") for r in pl.itertuples()}


def request_for(unit: list, by_id: dict[str, J.Proof], cfg: J.JudgeConfig,
                premises: dict[tuple[str, int], str] | None = None) -> dict:
    cid, model, _set, cond, _r, pid, step = unit
    judge = next(j for j in cfg.judges if j.model == model)
    proof = by_id[pid]
    if cond == PROOF_VIEW:
        return {"custom_id": cid, "params": {
            "model": model,
            "max_tokens": judge.max_tokens,  # thinking counts toward this
            "system": P.SYSTEM_PROMPT_PROOF_VIEW,
            "messages": [{"role": "user", "content": P.render_user_proof_view(pv.target_view(proof, step))}],
            "output_config": {"effort": judge.effort,
                              "format": {"type": "json_schema", "schema": P.output_schema_proof_view()}},
        }}
    if cond == NO_PL:
        return {"custom_id": cid, "params": {
            "model": model,
            "max_tokens": judge.max_tokens,  # thinking counts toward this
            "system": SYSTEM_NO_PROOF_LABEL,
            "messages": [{"role": "user", "content": J.render_user(proof)}],
            "output_config": {"effort": judge.effort,
                              "format": {"type": "json_schema", "schema": output_schema_no_proof_label()}},
        }}
    if cond == NO_BK:
        system, shown = SYSTEM_NO_BOOKKEEPING, proof
    elif cond == NEIGHBOURS:
        system, shown = J.SYSTEM_PROMPT, neighbour_view(proof, step)[0]
    elif cond == PREMISES:
        if premises is None:
            raise ValueError("the premises context needs the premise table")
        system, shown = J.SYSTEM_PROMPT, premise_view(proof, step, premises)
    else:
        st = next(x for x in proof.steps if x.step == step)
        system, shown = J.SYSTEM_PROMPT, og.goal_view(proof.theorem, proof.statement, st, cond)
    return {"custom_id": cid, "params": {
        "model": model,
        "max_tokens": judge.max_tokens,  # thinking counts toward this
        "system": system,
        "messages": [{"role": "user", "content": J.render_user(shown)}],
        "output_config": {"effort": judge.effort, "format": {"type": "json_schema", "schema": J.output_schema()}},
    }}


def estimate(units: list[list], by_id: dict[str, J.Proof], cfg: J.JudgeConfig,
             premises: dict[tuple[str, int], str] | None = None) -> dict:
    """Heuristic tokens and dollars per model at the batch price (3 characters per token: errs high)."""
    schema = json.dumps(J.output_schema())
    sys_tok = {s: J._tokens(s + schema, cfg.chars_per_token) for s in (J.SYSTEM_PROMPT, SYSTEM_NO_BOOKKEEPING)}
    pv_schema = json.dumps(P.output_schema_proof_view())
    sys_tok[P.SYSTEM_PROMPT_PROOF_VIEW] = J._tokens(P.SYSTEM_PROMPT_PROOF_VIEW + pv_schema, cfg.chars_per_token)
    sys_tok[SYSTEM_NO_PROOF_LABEL] = J._tokens(SYSTEM_NO_PROOF_LABEL + json.dumps(output_schema_no_proof_label()),
                                               cfg.chars_per_token)
    per: dict[str, dict] = {}
    for u in units:
        r = request_for(u, by_id, cfg, premises)["params"]
        n_steps = len(by_id[u[5]].steps) if u[3] in (NO_BK, NO_PL) else 3 if u[3] == NEIGHBOURS else 1
        inp = sys_tok[r["system"]] + J._tokens(r["messages"][0]["content"], cfg.chars_per_token)
        out = min(r["max_tokens"], cfg.thinking_tokens + cfg.output_tokens_fixed + cfg.output_tokens_per_step * n_steps)
        v = per.setdefault(u[1], {"requests": 0, "input_tokens": 0, "output_tokens": 0, "usd": 0.0})
        price = cfg.pricing[u[1]]
        v["requests"] += 1
        v["input_tokens"] += inp
        v["output_tokens"] += out
        v["usd"] += (inp * price.input + out * price.output) / 1e6 * cfg.batch_discount
    for v in per.values():
        v["usd"] = round(v["usd"], 2)
    return {"per_model": per, "usd": round(sum(v["usd"] for v in per.values()), 2),
            "requests": sum(v["requests"] for v in per.values())}


def load_inputs(steps_path: str, labels_path: str, items: str | None, cfg: J.JudgeConfig,
                design: dict = DEFAULT_DESIGN) -> tuple[list[J.Proof], list[tuple[J.Proof, int]]]:
    steps = J._read_table(steps_path).assign(proof_id=lambda d: d["proof_id"].astype(str))
    labels = J._read_table(labels_path) if Path(labels_path).exists() else None
    if design["proofs"] == "rest":
        proofs = ncc.sample_proofs(steps, labels, cfg, ALL, design["seed"])
        done = set(J._read_table(design["exclude"])["proof_id"].astype(str))
        proofs = [p for p in proofs if p.proof_id not in done]
    elif design["proofs"] == "rest_random":
        proofs = rest_random(ncc.sample_proofs(steps, labels, cfg, ALL, design["seed"]),
                             set(J._read_table(design["exclude"])["proof_id"].astype(str)),
                             design["n_rest"], design["seed"])
    else:
        proofs = ncc.sample_proofs(steps, labels, cfg, design["proofs"], design["seed"])
    expert = og.expert_steps(steps, items, cfg) if items else []
    return proofs, expert


def rest_random(proofs: list, done: set, n: int, seed: int) -> list:
    """``n`` proofs drawn uniformly at random (seeded) from those not in ``done``, in a fixed order."""
    rest = sorted((p for p in proofs if p.proof_id not in done), key=lambda p: p.proof_id)
    random.Random(seed).shuffle(rest)
    return rest[:n]


def write_plan(out: Path, units: list[list], est: dict) -> None:
    out.mkdir(parents=True, exist_ok=True)
    with gzip.open(out / "units.json.gz", "wt") as f:
        json.dump(units, f)
    (out / "estimate.json").write_text(json.dumps(est, indent=1))


def read_units(out: Path) -> list[list]:
    with gzip.open(out / "units.json.gz", "rt") as f:
        return json.load(f)


# --------------------------------------------------------------------------- state and spending


def read_state(out: Path) -> dict:
    p = out / "state.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"batches": [], "collected": {}, "halted": None}


def write_state(out: Path, state: dict) -> None:
    (out / "state.json").write_text(json.dumps(state, indent=1))


def usage_usd(model: str, inp: int, out_tok: int, cache_w: int, cache_r: int, cfg: J.JudgeConfig) -> float:
    """Billed dollars at the batch price; cache writes 1.25x and reads 0.1x input (Sonnet 5.5 reads 0.05x)."""
    p = cfg.pricing[model]
    read = 0.05 if "sonnet-5-5" in model else 0.1
    dollars = inp * p.input + cache_w * p.input * 1.25 + cache_r * p.input * read + out_tok * p.output
    return dollars / 1e6 * cfg.batch_discount


def spent(state: dict) -> dict[str, dict]:
    per: dict[str, dict] = {}
    for b in state["collected"].values():
        v = per.setdefault(b["model"], {"requests": 0, "usd": 0.0})
        v["requests"] += b["requests"]
        v["usd"] += b["usd"]
    return per


def projection(state: dict, units: list[list]) -> dict:
    """Pilot cost per request, per model, times that model's requests: the whole run's projected dollars."""
    per_spent = spent(state)
    totals: dict[str, int] = {}
    for u in units:
        totals[u[1]] = totals.get(u[1], 0) + 1
    proj = {}
    for model, n in totals.items():
        s = per_spent.get(model)
        if not s or not s["requests"]:
            return {}
        proj[model] = round(s["usd"] / s["requests"] * n, 2)
    return {"per_model": proj, "usd": round(sum(proj.values()), 2)}


def submitted_upto(state: dict) -> dict[str, int]:
    """Per model, how many of its requests (in submit order) are in a batch already."""
    done: dict[str, int] = {}
    for b in state["batches"]:
        done[b["model"]] = max(done.get(b["model"], 0), b["end"])
    return done


def _model_units(units: list[list]) -> dict[str, list[list]]:
    by: dict[str, list[list]] = {}
    for u in units:
        by.setdefault(u[1], []).append(u)
    return by


def submit_range(client: Any, model: str, mine: list[list], start: int, end: int, by_id: dict[str, J.Proof],
                 cfg: J.JudgeConfig, state: dict, out: Path, echo: Callable[[str], None],
                 premises: dict[tuple[str, int], str] | None = None) -> None:
    reqs = [request_for(u, by_id, cfg, premises) for u in mine[start:end]]
    batch = client.messages.batches.create(requests=reqs)
    state["batches"].append({"id": batch.id, "model": model, "start": start, "end": end,
                             "submitted_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    write_state(out, state)  # recorded before anything else can fail
    echo(f"Created batch {batch.id}: {model} requests {start:,} to {end:,}")


# --------------------------------------------------------------------------- collect


def proof_view_rows(result: Any, proof: P.TargetProof, name: str) -> tuple[list[dict], dict | None]:
    """One proof-view batch result as ``proof_view.parse_answer`` rows (asked and echoed step both kept)."""
    res = J._get(result, "result")
    base = {"proof_id": proof.proof_id, "judge": name}
    if J._get(res, "type") != "succeeded":
        return [], {**base, "issue": J._get(res, "type"), "detail": J._get(J._get(res, "error"), "type")}
    message = J._get(res, "message")
    stop = J._get(message, "stop_reason")
    if stop == "refusal":
        return [], {**base, "issue": "refusal", "detail": J._get(J._get(message, "stop_details"), "category")}
    if stop == "max_tokens":
        return [], {**base, "issue": "max_tokens", "detail": "raise max_tokens or lower effort"}
    text = next((J._get(b, "text") for b in J._get(message, "content", []) if J._get(b, "type") == "text"), None)
    try:
        data = json.loads(text)
    except (TypeError, json.JSONDecodeError):
        return [], {**base, "issue": "bad_json", "detail": (text or "")[:200]}
    return pv.parse_answer(data, proof, name)


def collect_batch(client: Any, b: dict, units_by_id: dict[str, list], cfg: J.JudgeConfig, out: Path,
                  shown_steps: dict[str, list[int]], by_id: dict[str, J.Proof] | None = None) -> dict:
    """Label rows (true steps) and billed usage of one ended batch; rows go to batches/<id>.parquet."""
    rows, issues = [], []
    tok = {"input": 0, "output": 0, "cache_write": 0, "cache_read": 0}
    n = 0
    for result in client.messages.batches.results(b["id"]):
        n += 1
        cid = J._get(result, "custom_id")
        u = units_by_id.get(cid)
        if u is None:
            issues.append({"custom_id": cid, "issue": "unknown_custom_id"})
            continue
        _cid, model, _set, cond, rep, pid, step = u
        msg = J._get(J._get(result, "result"), "message")
        usage = J._get(msg, "usage")
        if usage is not None:
            tok["input"] += J._get(usage, "input_tokens", 0) or 0
            tok["output"] += J._get(usage, "output_tokens", 0) or 0
            tok["cache_write"] += J._get(usage, "cache_creation_input_tokens", 0) or 0
            tok["cache_read"] += J._get(usage, "cache_read_input_tokens", 0) or 0
        name = judge_name(model, cond, rep)
        pos = 1
        if cond == PROOF_VIEW:
            if by_id is None:
                raise ValueError("the proof view needs the proofs to check the echoed step")
            r, issue = proof_view_rows(result, pv.target_view(by_id[pid], step), name)
            rows += r
            if issue:
                issues.append({**issue, "custom_id": cid, "true_step": step})
            continue
        if cond in (NO_BK, NO_PL):
            entry = {"proof_id": pid, "judge": name, "steps": shown_steps.get(pid, [])}
        elif cond == NEIGHBOURS:
            if by_id is None:
                raise ValueError("the neighbours context needs the proofs to map labels back")
            nv, pos = neighbour_view(by_id[pid], step)
            entry = {"proof_id": pid, "judge": name, "steps": [s.step for s in nv.steps]}
        else:
            entry = {"proof_id": pid, "judge": name, "steps": [1]}
        r, issue = J.parse_result(result, entry)
        if cond == NO_PL and issue and issue.get("issue") == "partial":
            # no proof-level code was asked for, so the one "invalid" item rule_from_output counts is expected
            detail = issue.get("detail", "")
            if detail.startswith("1 invalid, 0 steps missing"):
                issue = None
            elif detail.startswith("1 invalid"):
                issue = {**issue, "detail": "0" + detail[1:]}
        if cond not in (NO_BK, NO_PL):
            r = [{**x, "step": int(step)} for x in r if x["step"] == pos]
            if issue and issue.get("issue") == "partial" and r:
                issue = None  # the dropped proof-level code is expected
        rows += r
        if issue:
            issues.append({**issue, "custom_id": cid, "true_step": step})
    df = J.labels_frame(rows)
    if rows and "echoed_step" in rows[0]:  # proof view: keep the asked and echoed step numbers too
        extra = pd.DataFrame(rows, columns=["asked_step", "echoed_step", "shown_offset"]).astype("Int64")
        df = pd.concat([df, extra], axis=1)
    (out / "batches").mkdir(parents=True, exist_ok=True)
    df.to_parquet(out / "batches" / f"{b['id']}.parquet", index=False)
    if issues:
        (out / "batches" / f"{b['id']}.issues.json").write_text(json.dumps(issues))
    usd = usage_usd(b["model"], tok["input"], tok["output"], tok["cache_write"], tok["cache_read"], cfg)
    return {"model": b["model"], "requests": n, "labels": len(df), "issues": len(issues), "tokens": tok,
            "usd": round(usd, 4)}



# --------------------------------------------------------------------------- advance


def advance(out: Path, by_id: dict[str, J.Proof], cfg: J.JudgeConfig, client: Any, max_usd: float,
            echo: Callable[[str], None] = print, pilot: int = PILOT, chunk: int = CHUNK,
            premises: dict[tuple[str, int], str] | None = None) -> int:
    units = read_units(out)
    state = read_state(out)
    if state.get("halted"):
        echo(f"Stopped earlier: {state['halted']}")
        return 2
    shown_steps = {pid: [s.step for s in p.steps] for pid, p in by_id.items()}
    units_by_id = {u[0]: u for u in units}
    mine = _model_units(units)

    # 1. collect every ended batch not yet collected
    for b in state["batches"]:
        if b["id"] in state["collected"]:
            continue
        st = client.messages.batches.retrieve(b["id"])
        if st.processing_status != "ended":
            echo(J.batch_status_line(b["id"], st, 0))
            continue
        state["collected"][b["id"]] = collect_batch(client, b, units_by_id, cfg, out, shown_steps, by_id)
        write_state(out, state)
        c = state["collected"][b["id"]]
        echo(f"Collected {b['id']}: {c['labels']:,} labels, {c['issues']} issues, ${c['usd']:.2f}")

    upto = submitted_upto(state)
    cap = min(max_usd, cfg.max_dollars)
    # 2. pilot: the first `pilot` requests of each model
    if not state["batches"]:
        for model, mu in mine.items():
            submit_range(client, model, mu, 0, min(pilot, len(mu)), by_id, cfg, state, out, echo, premises)
        return 10
    pending = [b for b in state["batches"] if b["id"] not in state["collected"]]
    rest_left = any(upto.get(m, 0) < len(mu) for m, mu in mine.items())
    if rest_left:
        pilot_open = [b for b in pending if b["start"] == 0]
        if pilot_open:
            echo("Waiting on the pilot batches.")
            return 3
        proj = projection(state, units)
        state["projection"] = proj
        write_state(out, state)
        if not proj:
            state["halted"] = "the pilot billed nothing, so no projection; the rest was not submitted"
            write_state(out, state)
            echo(state["halted"])
            return 2
        echo(f"Projected from the pilot: ${proj['usd']:.2f} for the whole run (cap ${cap:.2f}); "
             + ", ".join(f"{m} ${v:.2f}" for m, v in proj["per_model"].items()))
        if proj["usd"] > cap:
            state["halted"] = f"projected ${proj['usd']:.2f} is over the ${cap:.2f} cap; the rest was not submitted"
            write_state(out, state)
            echo(state["halted"])
            return 2
        for model, mu in mine.items():  # one batch per call, so the caller saves the folder after each
            start = upto.get(model, 0)
            if start < len(mu):
                submit_range(client, model, mu, start, min(start + chunk, len(mu)), by_id, cfg, state, out, echo,
                             premises)
                return 10
    if pending:
        echo(f"Waiting on {len(pending)} batches.")
        return 3
    export(out, echo)
    return 0


def trim(out: Path, usd: float, seed: int = 0, echo: Callable[[str], None] = print) -> int:
    """Fit a halted run under ``usd`` by dropping whole proofs, at random, from the requests not yet submitted.

    The projection is the pilot's billed cost per request times the requests planned; the submitted prefix is kept,
    and the rest is kept for a seeded random subset of proofs, in its original order, while the projection stays
    within ``usd``. The dropped proofs are recorded in ``state.json``; nothing is submitted."""
    units, state = read_units(out), read_state(out)
    per = spent(state)
    if len(per) != 1 or not next(iter(per.values()))["requests"]:
        echo("trim needs one model with a collected pilot")
        return 1
    model, s = next(iter(per.items()))
    cost = s["usd"] / s["requests"]
    upto = submitted_upto(state).get(model, 0)
    head, tail = units[:upto], units[upto:]
    budget = int(usd / cost)
    if len(units) <= budget:
        echo(f"{len(units):,} requests already fit ${usd:.2f}; nothing trimmed")
        return 0
    by_proof: dict[str, int] = {}
    for u in tail:
        by_proof[u[5]] = by_proof.get(u[5], 0) + 1
    order = sorted(by_proof)
    random.Random(seed).shuffle(order)
    keep, n = set(), len(head)
    for pid in order:
        if n + by_proof[pid] <= budget:
            keep.add(pid)
            n += by_proof[pid]
    units = head + [u for u in tail if u[5] in keep]
    dropped = sorted(set(by_proof) - keep)
    proj = round(cost * len(units), 2)
    state["halted"] = None
    state["trimmed"] = {"usd_target": usd, "seed": seed, "requests": len(units), "projected_usd": proj,
                        "dropped_proofs": dropped}
    state["projection"] = {"per_model": {model: proj}, "usd": proj}
    with gzip.open(out / "units.json.gz", "wt") as f:
        json.dump(units, f)
    write_state(out, state)
    echo(f"Trimmed to {len(units):,} requests (projected ${proj:.2f}); {len(dropped):,} proofs dropped from the rest")
    return 0


# --------------------------------------------------------------------------- export and status


def export(out: Path, echo: Callable[[str], None] = print) -> pd.DataFrame:
    parts = [pd.read_parquet(p) for p in sorted((out / "batches").glob("*.parquet"))]
    df = pd.concat(parts, ignore_index=True) if parts else J.labels_frame([])
    df = df.drop_duplicates(["proof_id", "step", "judge"]).sort_values(["judge", "proof_id", "step"])
    df.to_parquet(out / "labels.parquet", index=False)
    df.to_csv(out / "labels.csv", index=False)
    state = read_state(out)
    summary = {"labels_by_judge": df["judge"].value_counts().sort_index().to_dict(),
               "spent": {m: {"requests": v["requests"], "usd": round(v["usd"], 2)} for m, v in spent(state).items()},
               "spent_usd": round(sum(v["usd"] for v in spent(state).values()), 2)}
    (out / "summary.json").write_text(json.dumps(summary, indent=1))
    echo(json.dumps(summary, indent=1))
    return df


def status(out: Path) -> str:
    if not (out / "units.json.gz").exists():
        return "not planned"
    units = read_units(out)
    state = read_state(out)
    sp = spent(state)
    total = len(units)
    sub = sum(b["end"] - b["start"] for b in state["batches"])
    got = sum(v["requests"] for v in sp.values())
    usd = sum(v["usd"] for v in sp.values())
    msg = (f"{total:,} requests planned; {sub:,} submitted in {len(state['batches'])} batches; {got:,} answered; "
           f"${usd:.2f} billed so far")
    if state.get("projection"):
        msg += f"; projected ${state['projection']['usd']:.2f}"
    if state.get("halted"):
        msg += f"; STOPPED: {state['halted']}"
    return msg


# --------------------------------------------------------------------------- cli


def main(argv: list[str] | None = None, client: Any = None, echo: Callable[[str], None] = print) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.claude_one_goal", description=__doc__.split("\n")[0])
    ap.add_argument("--config", default=str(J.DEFAULT_CONFIG))
    ap.add_argument("--out", default=None, help="output folder (default: the design's)")
    ap.add_argument("--design", choices=sorted(DESIGNS), default="one_goal")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("plan", "advance"):
        p = sub.add_parser(name)
        p.add_argument("--steps", required=True)
        p.add_argument("--labels", required=True)
        p.add_argument("--items", default=str(og.DEFAULT_ITEMS))
        p.add_argument("--max-usd", type=float, default=None, help="default: the design's approved amount")
        p.add_argument("--premises", default=str(DEFAULT_PREMISES))
    sub.add_parser("export")
    sub.add_parser("status")
    t = sub.add_parser("trim")
    t.add_argument("--usd", type=float, required=True)
    t.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    design = DESIGNS[a.design]
    out = Path(a.out) if a.out else Path(design.get("out", DEFAULT_OUT))
    if a.cmd == "status":
        echo(status(out))
        return 0
    if a.cmd == "export":
        export(out, echo)
        return 0
    if a.cmd == "trim":
        return trim(out, min(a.usd, design.get("max_usd", a.usd)), a.seed, echo)
    cfg = J.load_config(a.config)
    max_usd = a.max_usd if a.max_usd is not None else design.get("max_usd", DEFAULT_MAX_USD)
    max_usd = min(max_usd, design.get("max_usd", max_usd))  # never above what the author approved for the design
    proofs, expert = load_inputs(a.steps, a.labels, a.items or None, cfg, design)
    by_id = proof_index(proofs, expert)
    premises = load_premises(a.premises) if PREMISES in design.get("views", ()) else None
    if a.cmd == "plan" or not (out / "units.json.gz").exists():
        units = plan_units(proofs, expert, design)
        if (out / "units.json.gz").exists() and read_units(out) != units:
            echo("units.json.gz differs from the plan the inputs give now; refusing to continue")
            return 1
        est = estimate(units, by_id, cfg, premises)
        # the heuristic errs high, so it is held to the config cap (the contexts design: its approved amount);
        # --max-usd gates billed spend
        cap = cfg.max_dollars if "views" not in design or design.get("heuristic_to_config_cap") else max_usd
        echo(f"{est['requests']:,} requests; heuristic estimate ${est['usd']:.2f} at the batch price (cap ${cap:.2f}): "
             + ", ".join(f"{m} {v['requests']:,} requests ${v['usd']:.2f}" for m, v in est["per_model"].items()))
        if est["usd"] > cap:
            echo("The estimate is over the cap; nothing planned or submitted.")
            return 2
        if not (out / "units.json.gz").exists():
            write_plan(out, units, est)
        if a.cmd == "plan":
            return 0
    if client is None:
        client = J.make_client()
    return advance(out, by_id, cfg, client, max_usd, echo, premises=premises)


if __name__ == "__main__":
    sys.exit(main())
