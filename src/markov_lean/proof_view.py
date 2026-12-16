"""The ``proof`` view of ``markov_lean.one_goal``: the whole proof shown, one target step labelled per request.

Each request shows a sampled proof exactly as the judges see it (same truncation and 48-step cap), with the
theorem name replaced by "(not shown)" (the statement is kept), and asks for the area of ONE step, named by its
step number, under prompt ``pv1`` (``prompts.SYSTEM_PROMPT_PROOF_VIEW``: the production prompt without its
bookkeeping line). The answer echoes the step number it labelled, and both numbers are stored, so the rate at which
the judge labels a step other than the one asked (and whether its label then matches that other step's label) can
be measured. Every step is asked twice: repeat 0 with the one-goal runs' decoding (temperature 0), repeat 1 as an
independent draw (temperature ``REPEAT_TEMPERATURE``, another seed), so the two labels of a step can disagree for
reasons other than server nondeterminism and can be combined.

``--view proof_bare`` (``bare_target_view``) is the leakage test of the proof view: the same request, prompt,
decoding and repeats, with two things hidden and nothing else changed. (1) Every step's tactic is replaced by
"(not shown)", so the judge sees only the sequence of goals (the goal before each step, the statement and the state
after the last shown step) and the target step number. (2) The theorem name is "(not shown)" as in the proof view,
and every identifier in the goals that could cite a Mathlib lemma is replaced by ``NAME_PLACEHOLDER``: dotted names
with a snake_case part (Mathlib's naming rule for theorems, e.g. ``Nat.Prime.two_le``, ``Finset.sum_range_succ``),
the lemma part of a field access on a local (``hp.two_le`` -> ``hp.«name»``), any name a tactic of the proof cites
(``bridges.cited_names``) and the theorem's own name.  Local hypothesis and variable names (``h``, ``hx``,
``h_pos``, ``inst✝``, binder names; ``goal_constants.split_state`` and ``bridges.local_names``) are kept, and so are
definition and type names without a snake_case part (``Nat.Prime``, ``Finset.card``, ``Real.sqrt``), which are the
goal's own mathematics.  Judges: ``...@pv1#proof_bare_r0`` and ``#proof_bare_r1``.

This module holds the request, the answer parsing and the echo table; ``one_goal`` plans, runs and exports.
"""
from __future__ import annotations

import dataclasses
import re
import time
from typing import Callable

import pandas as pd

from . import judge as J
from . import msc
from . import nim_judge as nj
from . import ollama_judge as oj
from . import prompts as P

CONDITION = "proof_view"
BARE_CONDITION = "proof_bare"
CONDITIONS = (CONDITION, BARE_CONDITION)
REPEATS = (0, 1)
HIDDEN = "(not shown)"
NAME_PLACEHOLDER = "«name»"


def target_view(proof: J.Proof, step: int) -> P.TargetProof:
    """The proof as the judges see it, theorem name hidden, with ``step`` as the target."""
    if step not in {s.step for s in proof.steps}:
        raise ValueError(f"step {step} is not a shown step of {proof.proof_id}")
    return P.TargetProof(proof_id=proof.proof_id, theorem=HIDDEN, statement=proof.statement, steps=list(proof.steps),
                         n_steps_total=proof.n_steps_total, target=step)


# --------------------------------------------------------------------------- the bare view (leakage test)

# a snake_case part of a declaration name: Mathlib names theorems this way (``two_le``, ``sum_range_succ``,
# ``le_of_lt'``); definitions and types are lowerCamelCase or UpperCamelCase and have no underscore
_LEMMA_PART = re.compile(r"^_*[a-z][\w'!?]*?[a-z0-9'!?]_+[\w'!?]*$")


_FIELD_LABEL = re.compile(r"\s*:=")


def _lemma_like(part: str) -> bool:
    return bool(_LEMMA_PART.match(part))


def _states(proof: J.Proof) -> list[str]:
    out = [proof.statement] + [s.state_before for s in proof.steps]
    if proof.steps:
        out.append(proof.steps[-1].state_after)
    return [x for x in out if x]


def local_names(proof: J.Proof) -> set[str]:
    """Hypothesis, variable and binder names of every goal state shown (with and without a trailing ``✝``)."""
    from . import bridges as BR
    from . import goal_constants as GC

    local: set[str] = set()
    for st in _states(proof):
        local |= GC.split_state(st)[2] | BR.local_names(st)
    return local | {n.rstrip("✝") for n in local}


def names_to_hide(proof: J.Proof, local: set[str] | None = None) -> set[str]:
    """Names to hide wherever they stand: the lemmas the proof's tactics cite (cited names with a snake_case part)
    and the theorem's own name, its dotted suffixes and its last part when snake_case (local names excepted)."""
    from . import bridges as BR

    local = local_names(proof) if local is None else local
    hide: set[str] = set()
    for s in proof.steps:  # a definition a tactic unfolds (``simp [Function.Injective]``) is the goal's own content
        hide.update(n for n in BR.cited_names(s.tactic, s.state_before) if any(map(_lemma_like, n.split("."))))
    parts = [p for p in str(proof.theorem or "").split(".") if p]
    hide.update(".".join(parts[k:]) for k in range(len(parts) - 1))   # the full name and its dotted suffixes
    if parts and _lemma_like(parts[-1]):                               # its last part alone only when lemma-like
        hide.add(parts[-1])
    return {n for n in hide if n and n not in local and n.split(".")[0] not in local}


def mask_names(text: str, hide: set[str], local: set[str]) -> str:
    """``text`` with every name that could cite Mathlib replaced by ``NAME_PLACEHOLDER`` (see the module text)."""
    from . import bridges as BR

    def one(m: re.Match) -> str:
        tok = m.group(0)
        if _FIELD_LABEL.match(m.string, m.end()):
            return tok  # a field label of a structure instance (``{ map_add' := ⋯ }``): the goal's own text
        name = tok[len("_root_."):] if tok.startswith("_root_.") else tok
        parts = name.split(".")
        if parts[0] in local:
            rest = parts[1:]
            if any(_lemma_like(p) or p in hide for p in rest):
                return parts[0] + "." + NAME_PLACEHOLDER
            return tok
        if name in hide or (len(parts) > 1 and any(_lemma_like(p) for p in parts)):
            return NAME_PLACEHOLDER
        return tok

    # case tags (``case refine_2.intro``) name goals, not declarations: left as they are
    return "\n".join(line if line.startswith("case ") else BR._IDENT.sub(one, line)
                     for line in (text or "").split("\n"))


_BARE: dict[tuple, tuple[str, list[J.Step]]] = {}   # one masking per proof, shared by its steps' requests


def bare_proof(proof: J.Proof) -> tuple[str, list[J.Step]]:
    """The statement and the steps of ``proof`` with every tactic hidden and the names that could cite Mathlib
    replaced in every goal (cached: every target step of a proof shows the same text)."""
    key = (proof.proof_id, proof.theorem, proof.statement,
           tuple((s.step, s.tactic, s.state_before, s.state_after) for s in proof.steps))
    if key not in _BARE:
        local = local_names(proof)
        hide = names_to_hide(proof, local)
        steps = [J.Step(step=s.step, tactic=HIDDEN, state_before=mask_names(s.state_before, hide, local),
                        state_after=mask_names(s.state_after, hide, local)) for s in proof.steps]
        _BARE[key] = (mask_names(proof.statement, hide, local), steps)
    return _BARE[key]


def bare_target_view(proof: J.Proof, step: int) -> P.TargetProof:
    """``target_view`` with every tactic hidden and the names that could cite Mathlib replaced in every goal."""
    v = target_view(proof, step)
    statement, steps = bare_proof(proof)
    return dataclasses.replace(v, statement=statement, steps=list(steps))


def view_for(condition: str) -> Callable[[J.Proof, int], P.TargetProof]:
    """The request builder of a proof-view condition."""
    if condition == CONDITION:
        return target_view
    if condition == BARE_CONDITION:
        return bare_target_view
    raise ValueError(f"not a proof-view condition: {condition!r}")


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
        too_long = {**base, "issue": "too_long", "detail": f"~{est} prompt tokens > {s.num_ctx - num_predict}"}
        return oj.ProofResult(proof.proof_id, [], too_long, 0, 0.0)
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
        if rec.get("condition") not in CONDITIONS:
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
