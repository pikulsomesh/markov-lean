"""The ``proof`` view of ``markov_lean.one_goal``: the whole proof shown, one target step labelled per request.

Each request shows a sampled proof exactly as the judges see it (same truncation and 48-step cap), with the
theorem name replaced by "(not shown)" (the statement is kept), and asks for the area of ONE step, named by its
step number, under prompt ``pv1`` (``prompts.SYSTEM_PROMPT_PROOF_VIEW``: the production prompt without its
bookkeeping line). The answer echoes the step number it labelled, and both numbers are stored, so the rate at which
the judge labels a step other than the one asked (and whether its label then matches that other step's label) can
be measured. Every step is asked twice: repeat 0 with the one-goal runs' decoding (temperature 0), repeat 1 as an
independent draw (temperature ``REPEAT_TEMPERATURE``, another seed), so the two labels of a step can disagree for
reasons other than server nondeterminism and can be combined.

This module holds the request, the answer parsing and the echo table; ``one_goal`` plans, runs and exports.
"""
from __future__ import annotations

import dataclasses
import time
from typing import Callable

import pandas as pd

from . import judge as J
from . import msc
from . import nim_judge as nj
from . import ollama_judge as oj
from . import prompts as P

CONDITION = "proof_view"
REPEATS = (0, 1)
HIDDEN = "(not shown)"


def target_view(proof: J.Proof, step: int) -> P.TargetProof:
    """The proof as the judges see it, theorem name hidden, with ``step`` as the target."""
    if step not in {s.step for s in proof.steps}:
        raise ValueError(f"step {step} is not a shown step of {proof.proof_id}")
    return P.TargetProof(proof_id=proof.proof_id, theorem=HIDDEN, statement=proof.statement, steps=list(proof.steps),
                         n_steps_total=proof.n_steps_total, target=step)


def parse_answer(data: dict | None, proof: P.TargetProof, name: str) -> tuple[list[dict], dict | None]:
    """(rows, issue) from one parsed answer: one row for the asked step, carrying the echoed step number and the
    shown offset between them (positions in the shown steps; None when the echo is not a shown step)."""
    base = {"proof_id": proof.proof_id, "judge": name}
    if not isinstance(data, dict):
        return [], {**base, "issue": "bad_json", "detail": "answer is not a JSON object"}
    code = msc.normalize(data.get("msc"))
    if code is None:
        return [], {**base, "issue": "partial", "detail": f"no valid code ({str(data.get('msc'))[:40]})"}
    echoed = J._as_int(data.get("step"))
    pos = {s.step: i for i, s in enumerate(proof.steps)}
    off = None if echoed is None or echoed not in pos else pos[echoed] - pos[proof.target]
    row = {"proof_id": proof.proof_id, "step": int(proof.target), "judge": name, "msc": code,
           "confidence": J._clip(data.get("confidence")), "asked_step": int(proof.target),
           "echoed_step": echoed, "shown_offset": off}
    if echoed is None:
        return [row], {**base, "issue": "partial", "detail": "no step number echoed"}
    return [row], None


REPEAT_TEMPERATURE = 0.7
REPEAT_SEED_OFFSET = 1000


def repeat_settings(s: oj.LocalSettings, repeat: int | None) -> oj.LocalSettings:
    """Decoding for one repeat: repeat 0 keeps ``s``; repeat 1 samples at ``REPEAT_TEMPERATURE`` with another seed."""
    if not repeat:
        return s
    return dataclasses.replace(s, temperature=max(s.temperature, REPEAT_TEMPERATURE),
                               seed=s.seed + REPEAT_SEED_OFFSET * int(repeat))


def label_target(client: nj.NimClient, proof: P.TargetProof, s: oj.LocalSettings, name: str,
                 sleep: Callable[[float], None] = time.sleep) -> oj.ProofResult:
    """One target step, with ``ollama_judge.label_proof``'s retries (server errors, unparseable or cut-off answers,
    answers without a code or an echo) and decoding (``chat_body``: temperature ``s.temperature`` on the first
    attempt). A request the endpoint refuses ends with issue ``bad_request``, as in ``nim_judge.label_one``."""
    base = {"proof_id": proof.proof_id, "judge": name}
    t0 = time.monotonic()
    num_predict = s.num_predict(1)
    est = oj.estimated_prompt_tokens(proof, s)
    if est > s.num_ctx - num_predict:
        return oj.ProofResult(proof.proof_id, [], {**base, "issue": "too_long",
                                                   "detail": f"~{est} prompt tokens > {s.num_ctx - num_predict}"}, 0, 0.0)
    best: tuple[list[dict], dict | None] | None = None
    last: dict | None = None
    tried: list[dict] = []
    ptok = otok = attempts = 0
    for attempt in range(s.retries + 1):
        attempts = attempt + 1
        try:
            resp = client.chat(oj.chat_body(proof, s, attempt, num_predict))
        except nj.RetryableError as e:
            last = {**base, "issue": "server_error", "detail": str(e)[:300]}
            tried.append({"attempt": attempts, "issue": "server_error", "detail": last["detail"][:160]})
            sleep(s.backoff_seconds * 2 ** attempt)
            continue
        except nj.NimError as e:
            return oj.ProofResult(proof.proof_id, [], {**base, "issue": "bad_request", "detail": str(e.args[0])[:300]},
                                  attempts, time.monotonic() - t0, ptok, otok, tried)
        ptok += int(resp.get("prompt_eval_count") or 0)
        otok += int(resp.get("eval_count") or 0)
        text = (resp.get("message") or {}).get("content")
        data = oj.parse_json(text)
        if data is None:
            cut = resp.get("done_reason") == "length"
            last = {**base, "issue": "max_tokens" if cut else "bad_json", "detail": (text or "")[:200]}
            tried.append({"attempt": attempts, "issue": last["issue"], "detail": last["detail"][:160]})
            if cut:
                num_predict = min(8192, num_predict * 2)
            continue
        rows, issue = parse_answer(data, proof, name)
        if issue is None:
            return oj.ProofResult(proof.proof_id, rows, None, attempts, time.monotonic() - t0, ptok, otok, tried)
        if best is None or len(rows) > len(best[0]):
            best = (rows, issue)
        last = issue
        tried.append({"attempt": attempts, "issue": issue["issue"], "detail": str(issue.get("detail", ""))[:160]})
    if best is not None:
        return oj.ProofResult(proof.proof_id, best[0], best[1], attempts, time.monotonic() - t0, ptok, otok, tried)
    return oj.ProofResult(proof.proof_id, [], last, attempts, time.monotonic() - t0, ptok, otok, tried)


# --------------------------------------------------------------------------- echo table


ECHO_COLUMNS = ["proof_id", "set", "repeat", "judge", "asked_step", "echoed_step", "shown_offset", "msc",
                "echoed_step_msc", "echo_differs", "matches_echoed_step_label"]


def echo_frame(done: dict[str, dict]) -> pd.DataFrame:
    """One row per answered proof-view request: asked and echoed step, and, when they differ, the label the same
    repeat gave the echoed step when that step was the one asked (``echoed_step_msc``), and whether it matches."""
    rows = []
    for rec in done.values():
        if rec.get("condition") != CONDITION:
            continue
        for r in rec["answer"].get("rows", []):
            rows.append({"proof_id": str(rec["proof_id"]), "set": rec.get("set"), "repeat": int(rec["repeat"]),
                         "judge": r["judge"], "asked_step": int(r["asked_step"]),
                         "echoed_step": r.get("echoed_step"), "shown_offset": r.get("shown_offset"),
                         "msc": str(r["msc"])})
    df = pd.DataFrame(rows, columns=ECHO_COLUMNS[:8])
    if df.empty:
        return pd.DataFrame(columns=ECHO_COLUMNS)
    df = df.drop_duplicates(["proof_id", "repeat", "asked_step"]).reset_index(drop=True)
    own = {(p, r, a): m for p, r, a, m in zip(df["proof_id"], df["repeat"], df["asked_step"], df["msc"])}
    df["echoed_step"] = pd.array(df["echoed_step"], dtype="Int64")
    df["shown_offset"] = pd.array(df["shown_offset"], dtype="Int64")
    df["echo_differs"] = df["echoed_step"].isna() | (df["echoed_step"] != df["asked_step"])
    df["echo_differs"] = df["echo_differs"].astype(bool)
    df["echoed_step_msc"] = [own.get((p, r, int(e))) if d and pd.notna(e) else None
                             for p, r, e, d in zip(df["proof_id"], df["repeat"], df["echoed_step"], df["echo_differs"])]
    df["matches_echoed_step_label"] = pd.array(
        [None if m2 is None else bool(m == m2) for m, m2 in zip(df["msc"], df["echoed_step_msc"])], dtype="boolean")
    return df[ECHO_COLUMNS]


def echo_summary(df: pd.DataFrame) -> dict:
    """Off-by-one and repeat-agreement numbers for summary.json."""
    if df.empty:
        return {"answers": 0}
    diff = df[df["echo_differs"]]
    known = diff["matches_echoed_step_label"].dropna()
    piv = df.pivot_table(index=["proof_id", "asked_step"], columns="repeat", values="msc", aggfunc="first")
    both = piv.dropna() if set(REPEATS) <= set(piv.columns) else piv.iloc[0:0]
    return {
        "answers": int(len(df)),
        "echo_missing": int(df["echoed_step"].isna().sum()),
        "echo_differs": int(len(diff)),
        "echo_differs_rate": round(len(diff) / len(df), 4),
        "echo_off_by_one_shown": int((diff["shown_offset"].abs() == 1).sum()),
        "differs_with_echoed_step_labelled": int(len(known)),
        "differs_and_matches_echoed_step_label": int(known.sum()) if len(known) else 0,
        "steps_with_both_repeats": int(len(both)),
        "repeat_agreement": round(float((both[0] == both[1]).mean()), 4) if len(both) else None,
    }
