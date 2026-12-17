import json
from types import SimpleNamespace

import pytest

from markov_lean import claude_one_goal as C
from markov_lean import judge as J
from markov_lean import prompts as P

DESIGN = {"seed": 0, "proofs": 3, "models": {
    "claude-haiku-5-5": {"proofs": 3, "repeats": 2, "expert": True, "no_bookkeeping": True},
    "claude-sonnet-5-5": {"proofs": 1, "repeats": 1, "expert": True, "no_bookkeeping": False},
}}


def _proofs():
    proofs = J.synthetic_proofs(3, 3, 40, seed=1)
    expert = [(proofs[0], proofs[0].steps[0].step)]
    return proofs, expert


class FakeBatches:
    def __init__(self, answer):
        self.created, self.status, self.answer = [], {}, answer

    def create(self, requests):
        bid = f"msgbatch_{len(self.created)}"
        self.created.append((bid, requests))
        self.status[bid] = "in_progress"
        return SimpleNamespace(id=bid)

    def retrieve(self, bid):
        counts = SimpleNamespace(processing=0, succeeded=0, errored=0, expired=0, canceled=0)
        return SimpleNamespace(processing_status=self.status[bid], request_counts=counts)

    def results(self, bid):
        reqs = dict(self.created)[bid]
        for r in reqs:
            yield self.answer(r)


def _answer(r):
    text = r["params"]["messages"][0]["content"]
    steps = [int(x.split("]")[0]) for x in text.split("[step ")[1:]]
    data = {"steps": [{"step": s, "msc": "11", "confidence": 0.9} for s in steps], "proof_msc": "11",
            "proof_confidence": 0.8}
    msg = {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps(data)}],
           "usage": {"input_tokens": 1000, "output_tokens": 500}}
    return {"custom_id": r["custom_id"], "result": {"type": "succeeded", "message": msg}}


def test_plan_counts_and_order():
    proofs, expert = _proofs()
    units = C.plan_units(proofs, expert, DESIGN)
    n_steps = sum(len(p.steps) for p in proofs)
    haiku = [u for u in units if u[1] == "claude-haiku-5-5"]
    sonnet = [u for u in units if u[1] == "claude-sonnet-5-5"]
    assert len(haiku) == 2 * 2 * (n_steps + 1) + 3
    assert len(sonnet) == 2 * (len(proofs[0].steps) + 1)
    assert len({u[0] for u in units}) == len(units)
    assert units == C.plan_units(proofs, expert, DESIGN)  # deterministic


def test_requests_hide_what_the_view_hides():
    proofs, expert = _proofs()
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    by_id = C.proof_index(proofs, expert)
    units = C.plan_units(proofs, expert, DESIGN)
    bare = next(u for u in units if u[3] == "goal")
    shown = next(u for u in units if u[3] == "statement")
    whole = next(u for u in units if u[3] == C.NO_BK)
    rb = C.request_for(bare, by_id, cfg)["params"]
    rs = C.request_for(shown, by_id, cfg)["params"]
    rw = C.request_for(whole, by_id, cfg)["params"]
    assert by_id[bare[5]].theorem not in rb["messages"][0]["content"]
    assert by_id[shown[5]].theorem in rs["messages"][0]["content"]
    assert rs["system"] == J.SYSTEM_PROMPT and P.BOOKKEEPING_LINE in rs["system"]
    assert P.BOOKKEEPING_LINE not in rw["system"]
    assert rw["messages"][0]["content"].count("[step ") == len(by_id[whole[5]].steps)


def test_advance_pilot_then_rest_then_labels(tmp_path):
    proofs, expert = _proofs()
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    by_id = C.proof_index(proofs, expert)
    units = C.plan_units(proofs, expert, DESIGN)
    C.write_plan(tmp_path, units, C.estimate(units, by_id, cfg))
    client = SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches(_answer)))
    b = client.messages.batches
    assert C.advance(tmp_path, by_id, cfg, client, 68.0, pilot=4, chunk=10) == 10
    assert len(b.created) == 2  # one pilot per model
    assert C.advance(tmp_path, by_id, cfg, client, 68.0, pilot=4, chunk=10) == 3
    for bid in b.status:
        b.status[bid] = "ended"
    rc, calls = 10, 0
    while rc == 10:
        rc = C.advance(tmp_path, by_id, cfg, client, 68.0, pilot=4, chunk=10)
        for bid in b.status:
            b.status[bid] = "ended"
        calls += 1
    assert rc == 0
    sent = [r["custom_id"] for _, reqs in b.created for r in reqs]
    assert sorted(sent) == sorted(u[0] for u in units)  # every request once, none twice
    lab = __import__("pandas").read_parquet(tmp_path / "labels.parquet")
    og = lab[lab["judge"] == "claude-haiku-5-5#one_goal"]
    assert set(zip(og.proof_id, og.step)) == {(p.proof_id, s.step) for p in proofs for s in p.steps}
    assert "claude-haiku-5-5#one_goal_bare_r2" in set(lab["judge"])
    assert (lab[lab["judge"] == "claude-haiku-5-5#no_bookkeeping"]["step"] == J.PROOF_LEVEL_STEP).sum() == 3
    assert json.loads((tmp_path / "summary.json").read_text())["spent_usd"] > 0


def test_projection_over_cap_stops(tmp_path):
    proofs, expert = _proofs()
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    by_id = C.proof_index(proofs, expert)
    units = C.plan_units(proofs, expert, DESIGN)
    C.write_plan(tmp_path, units, C.estimate(units, by_id, cfg))
    client = SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches(_answer)))
    b = client.messages.batches
    assert C.advance(tmp_path, by_id, cfg, client, 0.0001, pilot=4, chunk=10) == 10
    for bid in b.status:
        b.status[bid] = "ended"
    assert C.advance(tmp_path, by_id, cfg, client, 0.0001, pilot=4, chunk=10) == 2
    assert len(b.created) == 2
    assert C.advance(tmp_path, by_id, cfg, client, 68.0, pilot=4, chunk=10) == 2  # stays stopped
    assert "STOPPED" in C.status(tmp_path)


@pytest.mark.parametrize("model", ["claude-haiku-5-5", "claude-sonnet-5-5"])
def test_usage_price(model):
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    p = cfg.pricing[model]
    assert C.usage_usd(model, 1_000_000, 0, 0, 0, cfg) == pytest.approx(p.input / 2)


def test_context_views_show_neighbours_and_premises():
    steps = [J.Step(step=i, tactic=f"tac{i}", state_before=f"goal {i}", state_after=f"after {i}") for i in range(4)]
    proof = J.Proof(proof_id="p", theorem="thm_name", statement="stmt", steps=steps, n_steps_total=4)
    first, pos = C.neighbour_view(proof, 0)
    assert pos == 1 and [s.tactic for s in first.steps] == ["tac0", "tac1"]
    mid, pos = C.neighbour_view(proof, 2)
    assert pos == 2 and [s.tactic for s in mid.steps] == ["tac1", "tac2", "tac3"]
    text = J.render_user(mid)
    assert "thm_name" not in text and "stmt" not in text and "after 3" not in text
    pv = J.render_user(C.premise_view(proof, 1, {("p", 1): "Nat.succ_le foo_bar"}))
    assert "Nat.succ_le, foo_bar" in pv and "thm_name" not in pv
    assert "none recorded" in J.render_user(C.premise_view(proof, 2, {}))
    units = C.plan_units([proof], [], C.CONTEXTS_DESIGN)
    assert len(units) == 8 and {u[3] for u in units} == {C.NEIGHBOURS, C.PREMISES}
    assert C.judge_name("claude-haiku-5-5", C.NEIGHBOURS) == "claude-haiku-5-5#neighbours_bare"


def _pv_answer(r, off=0):
    text = r["params"]["messages"][0]["content"]
    target = int(text.rsplit("label step ", 1)[1].split()[0])
    data = {"step": target + off, "msc": "11", "confidence": 0.9}
    msg = {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps(data)}],
           "usage": {"input_tokens": 3000, "output_tokens": 300}}
    return {"custom_id": r["custom_id"], "result": {"type": "succeeded", "message": msg}}


def test_proof_view_request_shows_whole_proof_and_asks_one_step():
    steps = [J.Step(step=i, tactic=f"tac{i}", state_before=f"goal {i}", state_after=f"after {i}") for i in range(4)]
    proof = J.Proof(proof_id="p", theorem="thm_name", statement="stmt", steps=steps, n_steps_total=4)
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    units = C.plan_units([proof], [], C.PROOF_VIEW_DESIGN)
    assert len(units) == 4 and {u[3] for u in units} == {C.PROOF_VIEW}
    assert all(u[0].startswith("pv-h-") for u in units)
    u = next(x for x in units if x[6] == 2)
    r = C.request_for(u, {"p": proof}, cfg)["params"]
    text = r["messages"][0]["content"]
    assert text.count("[step ") == 4 and "thm_name" not in text and "stmt" in text
    assert text.rstrip().endswith("label step 2 only, and write 2 in `step`.")
    assert r["system"] == P.SYSTEM_PROMPT_PROOF_VIEW
    assert r["output_config"]["format"]["schema"] == P.output_schema_proof_view()
    assert C.judge_name("claude-haiku-5-5", C.PROOF_VIEW) == "claude-haiku-5-5#proof_view"
    assert C.PROOF_VIEW_DESIGN["max_usd"] == 16.0


def test_proof_view_collect_keeps_asked_and_echoed_step(tmp_path):
    import pandas as pd
    proofs, _ = _proofs()
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    by_id = C.proof_index(proofs, [])
    units = C.plan_units(proofs, [], C.PROOF_VIEW_DESIGN)
    client = SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches(_pv_answer)))
    reqs = [C.request_for(u, by_id, cfg) for u in units]
    bid = client.messages.batches.create(reqs).id
    got = C.collect_batch(client, {"id": bid, "model": "claude-haiku-5-5"}, {u[0]: u for u in units}, cfg,
                          tmp_path, {}, by_id)
    assert got["labels"] == len(units) and got["issues"] == 0
    df = pd.read_parquet(tmp_path / "batches" / f"{bid}.parquet")
    assert set(df["judge"]) == {"claude-haiku-5-5#proof_view"}
    assert (df["step"] == df["asked_step"]).all() and (df["echoed_step"] == df["asked_step"]).all()
    assert (df["shown_offset"] == 0).all()
    assert set(zip(df.proof_id, df.step)) == {(p.proof_id, s.step) for p in proofs for s in p.steps}


def test_trim_drops_whole_proofs_from_the_unsubmitted_rest(tmp_path):
    units = [[f"pv-h-{i:07d}", "m", "proofs", "proof_view", 1, f"p{i % 10}", i] for i in range(100)]
    C.write_plan(tmp_path, units, {})
    state = {"batches": [{"id": "b1", "model": "m", "start": 0, "end": 20}],
             "collected": {"b1": {"model": "m", "requests": 20, "usd": 2.0}},
             "halted": "projected $10.00 is over the $8.00 cap; the rest was not submitted"}
    C.write_state(tmp_path, state)
    assert C.trim(tmp_path, 8.0, seed=1) == 0
    new, st = C.read_units(tmp_path), C.read_state(tmp_path)
    assert new[:20] == units[:20]  # the submitted prefix is untouched
    assert len(new) <= 80 and st["trimmed"]["projected_usd"] <= 8.0
    dropped = set(st["trimmed"]["dropped_proofs"])
    assert dropped and all(u[5] not in dropped for u in new[20:])
    assert all(u[5] in dropped for u in units[20:] if u not in new)  # only whole proofs are dropped
    assert st["halted"] is None and C.projection(st, new)["usd"] <= 8.0


def _np_answer(r):
    text = r["params"]["messages"][0]["content"]
    steps = [int(x.split("]")[0]) for x in text.split("[step ")[1:]]
    data = {"steps": [{"step": s, "msc": "11", "confidence": 0.9} for s in steps]}
    msg = {"stop_reason": "end_turn", "content": [{"type": "text", "text": json.dumps(data)}],
           "usage": {"input_tokens": 1000, "output_tokens": 500}}
    return {"custom_id": r["custom_id"], "result": {"type": "succeeded", "message": msg}}


def test_no_proof_label_asks_every_step_and_no_proof_area(tmp_path):
    import pandas as pd
    proofs, _ = _proofs()
    cfg = J.load_config(str(J.DEFAULT_CONFIG))
    by_id = C.proof_index(proofs, [])
    units = C.plan_units(proofs, [], C.NO_PROOF_LABEL_DESIGN)
    assert len(units) == 2 * len(proofs) and {u[3] for u in units} == {C.NO_PL}
    r = C.request_for(units[0], by_id, cfg)["params"]
    assert r["system"] == C.SYSTEM_NO_PROOF_LABEL
    assert P.WHOLE_PROOF_LINE not in r["system"] and "proof_msc" not in json.dumps(
        r["output_config"]["format"]["schema"])
    assert C.judge_name("claude-haiku-5-5", C.NO_PL, 2) == "claude-haiku-5-5#no_proof_label_r2"
    assert C.NO_PROOF_LABEL_DESIGN["max_usd"] == 16.0
    client = SimpleNamespace(messages=SimpleNamespace(batches=FakeBatches(_np_answer)))
    reqs = [C.request_for(u, by_id, cfg) for u in units]
    bid = client.messages.batches.create(reqs).id
    shown = {pid: [s.step for s in p.steps] for pid, p in by_id.items()}
    got = C.collect_batch(client, {"id": bid, "model": "claude-haiku-5-5"}, {u[0]: u for u in units}, cfg,
                          tmp_path, shown, by_id)
    assert got["issues"] == 0
    df = pd.read_parquet(tmp_path / "batches" / f"{bid}.parquet")
    assert set(df["judge"]) == {"claude-haiku-5-5#no_proof_label", "claude-haiku-5-5#no_proof_label_r2"}
    n_steps = sum(len(p.steps) for p in proofs)
    assert len(df) == 2 * n_steps


def test_one_goal_wide_labels_every_step_of_the_rest_once_in_the_goal_view(tmp_path, monkeypatch):
    import pandas as pd
    proofs, _ = _proofs()
    done = tmp_path / "done.parquet"
    pd.DataFrame({"proof_id": [proofs[0].proof_id], "step": [0]}).to_parquet(done)
    monkeypatch.setattr(C.ncc, "sample_proofs", lambda steps, labels, cfg, n, seed: proofs[:n])
    monkeypatch.setattr(C.J, "_read_table", lambda p: pd.read_parquet(p) if str(p) == str(done) else pd.DataFrame(
        {"proof_id": ["x"]}))
    design = dict(C.ONE_GOAL_WIDE_DESIGN, exclude=done)
    kept, expert = C.load_inputs("steps", str(tmp_path / "none.parquet"), None, J.load_config(), design)
    assert [p.proof_id for p in kept] == [p.proof_id for p in proofs[1:]] and expert == []
    units = C.plan_units(kept, expert, design)
    assert len(units) == sum(len(p.steps) for p in kept)
    assert {(u[3], u[4]) for u in units} == {("goal", 1)}
    assert all(u[0].startswith("ow-h-") for u in units)
    assert C.judge_name("claude-haiku-5-5", "goal", 1) == "claude-haiku-5-5#one_goal_bare"
    assert C.ONE_GOAL_WIDE_DESIGN["max_usd"] == 18.0
