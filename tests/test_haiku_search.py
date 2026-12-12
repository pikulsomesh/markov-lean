"""The Haiku tactic proposer, the project goal loader and the two-arm runner, with no network and no Lean."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from markov_lean.search.best_first import SearchConfig
from markov_lean.search.haiku_prover import (BudgetExceeded, CostMeter, HaikuProposer, as_one_tactic, clean_tactic,
                                             parse_tactics, rank_logprobs)
from markov_lean.search.haiku_search import report, run
from markov_lean.search.lean_env import TacticResult, TheoremState
from markov_lean.search.project_goals import (context_lines, demodule, extract_decl, import_modules,
                                              locate_first_tactic, pick_goals, read_goals, split_imports)

FILE = """module

public import Mathlib.Data.Nat.Basic
public import Foo.Bar

@[expose] public section

open Nat Real

namespace Foo

theorem easy (n : ℕ) : n + 0 = n := by
  simp

/-- A docstring. -/
@[simp, blueprint "x"
  (title := "hard")]
theorem hard (n : ℕ) :
    n * 1 = n := by
  rw [Nat.mul_one]
  done

include n in
lemma other : True := by
  trivial

end Foo
"""


def answer(tactics, usage=None):
    return {"content": [{"type": "text", "text": json.dumps({"tactics": tactics})}],
            "stop_reason": "end_turn", "usage": usage or {"input_tokens": 1000, "output_tokens": 100}}


def test_rank_logprobs_and_clean():
    lp = rank_logprobs(4)
    assert len(lp) == 4 and lp == sorted(lp, reverse=True)
    assert abs(sum(pow(2.718281828, x) for x in lp) - 1) < 1e-6
    assert clean_tactic("```lean\nsimp\n```") == "simp"
    assert clean_tactic("-- comment\n  rw [h]") == "rw [h]"


def test_parse_tactics_dedupes_and_caps():
    assert parse_tactics(answer(["simp", "simp", "ring", "omega"]), 2) == ["simp", "ring"]
    assert parse_tactics({"content": [], "stop_reason": "refusal"}, 3) == []
    assert parse_tactics({"content": [{"type": "text", "text": 'x {"tactics": ["linarith"]} y'}]}, 3) == ["linarith"]


def test_meter_stops_and_persists(tmp_path):
    m = CostMeter("claude-haiku-5-5", 0.0002, tmp_path / "cost.json")
    m.check()
    m.add({"input_tokens": 1000, "output_tokens": 200, "cache_creation_input_tokens": 0})
    assert m.usd == pytest.approx((1000 * 0.10 + 200 * 0.50) / 1e6)
    with pytest.raises(BudgetExceeded):
        m.check()
    again = CostMeter("claude-haiku-5-5", 1.0, tmp_path / "cost.json")
    assert again.requests == 1 and again.usd == pytest.approx(m.usd)


def test_proposer_caches_and_sends_no_sampling_params(tmp_path):
    bodies = []

    def post(body):
        bodies.append(body)
        return answer(["simp", "ring"])

    p = HaikuProposer(post=post, out_dir=tmp_path, max_usd=1.0)
    c1 = p.propose("theorem t : True := by", [], "⊢ True", n=2)
    c2 = p.propose("theorem t : True := by", [], "⊢  True", n=2)  # same state up to spacing
    assert [c.tactic for c in c1] == ["simp", "ring"] == [c.tactic for c in c2]
    assert c1[0].logprob > c1[1].logprob
    assert len(bodies) == 1 and p.cache_hits == 1
    b = bodies[0]
    for k in ("temperature", "top_p", "top_k"):
        assert k not in b
    assert b["thinking"] == {"type": "disabled"}
    assert b["output_config"]["format"]["type"] == "json_schema"
    # a fresh proposer reads the cache from disk
    p2 = HaikuProposer(post=lambda b: pytest.fail("should be cached"), out_dir=tmp_path, max_usd=1.0)
    assert [c.tactic for c in p2.propose("theorem t : True := by", [], "⊢ True", n=2)] == ["simp", "ring"]


def test_extract_decl_cuts_docstring_attributes_and_in_lines():
    line = FILE.splitlines().index("  rw [Nat.mul_one]") + 1
    decl_line, pre, stmt = extract_decl(FILE, "Foo.hard", line)
    assert stmt.startswith("theorem hard") and stmt.endswith(":= by")
    assert "easy" in pre and "docstring" not in pre and "blueprint" not in pre
    line = FILE.splitlines().index("  trivial") + 1
    _, pre, stmt = extract_decl(FILE, "Foo.other", line)
    assert stmt.startswith("include n in\nlemma other")
    assert not pre.rstrip().endswith(" in")
    assert extract_decl(FILE, "Foo.nothere", line) is None
    imports, rest = split_imports(pre)
    assert imports[0] == "module" and import_modules(imports) == ["Mathlib.Data.Nat.Basic", "Foo.Bar"]
    assert "open Nat Real" in context_lines(rest) and "namespace Foo" in context_lines(rest)


def test_demodule():
    d = demodule(FILE)
    assert "module\n" not in d and "import Foo.Bar" in d and "public" not in d
    assert "\nsection\n" in d


def _case(tmp_path: Path) -> tuple[Path, Path]:
    data, src = tmp_path / "data", tmp_path / "src"
    (src / "Foo").mkdir(parents=True)
    (src / "Foo" / "A.lean").write_text(FILE)
    (data / "switches").mkdir(parents=True)
    (data / "raw").mkdir()
    lines = FILE.splitlines()
    pd.DataFrame({"proof_id": ["x:Foo.hard", "x:Foo.easy"], "length": [2, 1], "has_switch": [1, 1],
                  "source": ["judge", "judge"]}).to_csv(data / "switches" / "proofs.csv", index=False)
    pd.DataFrame({"proof_id": ["x:Foo.hard", "x:Foo.hard"], "step": [0, 1], "theorem": ["Foo.hard"] * 2,
                  "file_path": ["Foo/A.lean"] * 2, "tactic": ["rw [Nat.mul_one]", "done"]}
                 ).to_parquet(data / "steps.parquet")
    (data / "raw" / "Foo.A.jsonl").write_text(json.dumps(
        {"file_path": "Foo/A.lean", "theorem": "Foo.hard", "line": lines.index("  rw [Nat.mul_one]") + 1}) + "\n")
    return data, src


def test_pick_goals(tmp_path):
    data, src = _case(tmp_path)
    goals = pick_goals("x", data, src, n=5, log=lambda *_: None)
    assert len(goals) == 1   # easy has length 1
    g = goals[0]
    assert g.module == "Foo.A" and g.ref_length == 2 and g.ref_tactics[0] == "rw [Nat.mul_one]"
    (tmp_path / "g.jsonl").write_text(g.to_json() + "\n")
    assert read_goals(tmp_path / "g.jsonl")[0] == g


class FakeEnv:
    """Solves a goal when the tactics so far plus this one contain ``rw [Nat.mul_one]``."""

    def __init__(self):
        self.generation = 0
        self.files = []
        self.states: dict[int, list[str]] = {}

    def set_file(self, header, preamble):
        self.files.append(header)

    def close(self):
        pass

    def init_theorem(self, statement):
        self.states[0] = []
        return TheoremState(statement, 0, ["n : ℕ\n⊢ n * 1 = n"], 0)

    def run_tactic(self, ps, tactic):
        if tactic == "rw [Nat.mul_one]":
            return TacticResult(ok=True, proof_state=99, goals=[], generation=0)
        if tactic == "skip":
            nid = len(self.states) + 1
            self.states[nid] = self.states.get(ps, []) + [tactic]
            return TacticResult(ok=True, proof_state=nid, goals=[f"n : ℕ\n⊢ n * 1 = n -- {nid}"], generation=0)
        return TacticResult(ok=False, error="nope", generation=0)

    def replay(self, statement, tactics):
        raise AssertionError("no restarts in the fake")


def test_run_two_arms_shares_cache_and_reports(tmp_path, monkeypatch):
    data, src = _case(tmp_path)
    goals = pick_goals("x", data, src, n=5, log=lambda *_: None)
    gpath = tmp_path / "goals.jsonl"
    gpath.write_text("".join(g.to_json() + "\n" for g in goals))
    calls = []

    def post(body):
        calls.append(body)
        return answer(["skip", "rw [Nat.mul_one]"])

    import markov_lean.search.haiku_search as hs
    monkeypatch.setitem(hs.ARMS, "lm2", {"factory": "lm", "kwargs": {"temperature": 2.0}})
    out = tmp_path / "out"
    prover = HaikuProposer(post=post, out_dir=out, max_usd=1.0)
    stats = run(gpath, out, src, tmp_path, ["lm", "lm2"], 1.0, SearchConfig(max_expansions=4, n_candidates=2),
                env=FakeEnv(), prover=prover)
    assert stats == {"searched": 2, "solved": 2, "stopped": "finished"}
    assert len(calls) == 1   # the second arm reuses the root's proposals
    r = report(out)
    assert r["paired_goals"] == 1 and r["arms"]["lm"]["solved"] == 1 and r["arms"]["lm2"]["minus_lm"] == 0
    # resume does nothing more
    stats = run(gpath, out, src, tmp_path, ["lm", "lm2"], 1.0, SearchConfig(max_expansions=4, n_candidates=2),
                env=FakeEnv(), prover=prover)
    assert stats["searched"] == 0


def test_run_stops_at_cap(tmp_path):
    data, src = _case(tmp_path)
    goals = pick_goals("x", data, src, n=5, log=lambda *_: None)
    gpath = tmp_path / "goals.jsonl"
    gpath.write_text("".join(g.to_json() + "\n" for g in goals))
    out = tmp_path / "out"
    prover = HaikuProposer(post=lambda b: answer(["skip"], {"input_tokens": 10**6, "output_tokens": 0}),
                           out_dir=out, max_usd=0.05)
    stats = run(gpath, out, src, tmp_path, ["lm"], 0.05, SearchConfig(max_expansions=10, n_candidates=1),
                env=FakeEnv(), prover=prover)
    assert stats["stopped"] == "budget" and prover.meter.requests == 1
    assert not (out / "summary.jsonl").exists()


def test_goals_without_source_lines(tmp_path):
    """Cases whose tables carry no source lines (csv/steps_compact.csv) are located by name."""
    data, src = _case(tmp_path)
    assert locate_first_tactic(FILE, "Foo.hard") == FILE.splitlines().index("  rw [Nat.mul_one]") + 1
    assert locate_first_tactic(FILE, "Foo.missing") is None
    pd.read_parquet(data / "steps.parquet").to_csv(tmp_path / "s.csv", index=False)
    (data / "steps.parquet").unlink()
    (data / "raw" / "Foo.A.jsonl").unlink()
    (data / "csv").mkdir()
    (tmp_path / "s.csv").rename(data / "csv" / "steps_compact.csv")
    goals = pick_goals("x", data, src, n=5, log=lambda *_: None)
    assert [g.theorem for g in goals] == ["Foo.hard"]
    assert pick_goals("x", data, src, n=5, require_switch=False, log=lambda *_: None)[0].ref_length == 2


def test_sequences_become_one_tactic():
    assert as_one_tactic("simp") == "simp"
    assert as_one_tactic("cases h <;> simp") == "cases h <;> simp"
    assert as_one_tactic("simp [a; b]") == "simp [a; b]"
    assert as_one_tactic("have h : p := by\n  simp\nexact h") == "(\n  have h : p := by\n    simp\n  exact h)"
    assert as_one_tactic("have h : p := by\n  simp") == "have h : p := by\n  simp"
    assert as_one_tactic("unfold f; exact h") == "(\n  unfold f; exact h)"
    # a sequence written with its later lines indented under a line that opens no block
    assert as_one_tactic("rw [h]\n  exact foo") == "(\n  rw [h]\n  exact foo)"
    assert as_one_tactic("refine ⟨?_, ?_⟩\n  · simp\n  · simp") == "(\n  refine ⟨?_, ?_⟩\n  · simp\n  · simp)"
    assert as_one_tactic("calc a ≤ b := by simp\n  _ ≤ c := by simp") == "calc a ≤ b := by simp\n  _ ≤ c := by simp"
    assert as_one_tactic("rcases h with h | h\n  | inl => x") == "rcases h with h | h\n  | inl => x"
    assert parse_tactics(answer(["rw [h]; simp"]), 3) == ["(\n  rw [h]; simp)"]


def _row(pid, arm, solved, stop, exp):
    return {"proof_id": pid, "arm": arm, "solved": solved, "stop_reason": stop, "expansions": exp}


def test_pool_counts_forced_agreement_and_mcnemar(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    rows_a = [_row("x:1", "lm", True, "solved", 1), _row("x:1", "classifier_l0.3", True, "solved", 1),
              _row("x:2", "lm", False, "exhausted", 1), _row("x:2", "classifier_l0.3", False, "exhausted", 1),
              _row("x:3", "lm", True, "solved", 9), _row("x:3", "classifier_l0.3", False, "budget", 64)]
    rows_b = [_row("y:1", "lm", False, "statement error: bad", 0), _row("y:1", "classifier_l0.3", False,
                                                                         "statement error: bad", 0),
              _row("y:2", "lm", False, "budget", 64), _row("y:2", "classifier_l0.3", True, "solved", 30)]
    for d, rows, usd in ((a, rows_a, 1.5), (b, rows_b, 0.5)):
        d.mkdir()
        (d / "summary.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
        (d / "cost.json").write_text(json.dumps({"model": "m", "usd": usd, "requests": 3, "max_usd": 7}))
    from markov_lean.search.haiku_search import pool
    r = pool(tmp_path / "pooled", [a, b])
    assert r["paired_goals"] == 4 and r["statement_errors"] == 1
    assert r["arms"]["lm"]["solved"] == 2 and r["arms"]["classifier_l0.3"]["solved"] == 2
    c = r["arms"]["classifier_l0.3"]
    assert (c["only_this_arm"], c["only_lm"], c["mcnemar_p"]) == (1, 1, 1.0)
    assert r["exhausted"]["lm"] == 1 and r["solved_first_expansion"]["lm"] == 1
    assert r["order_matters"] == {"goals": 2, "lm": 1, "classifier_l0.3": 1}
    assert r["cost"]["usd"] == 2.0 and r["cost"]["requests"] == 6 and "max_usd" not in r["cost"]
