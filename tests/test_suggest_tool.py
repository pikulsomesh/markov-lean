"""Synthetic checks for the saturation and next-area tool (markov_lean.suggest_tool, suggest_eval, suggest.js)."""
import json
import shutil
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from markov_lean import suggest_eval as E
from markov_lean import suggest_tool as T

HERE = Path(__file__).resolve().parent
JS = HERE.parent / "site_src" / "assets" / "suggest.js"
WORDS = {"11": ["Nat.Prime", "ZMod", "Nat.gcd", "padicValNat"], "28": ["MeasureTheory.integral", "volume", "ae", "Measurable"],
         "54": ["IsOpen", "Continuous", "nhds", "TopologicalSpace"]}


def _goal(area, rng, n=3):
    w = rng.choice(WORDS[area], n)
    return "x : ℕ\nh : " + " ".join(w[:-1]) + "\n⊢ " + w[-1] + " x = x"


def _data(n_proofs=120, seed=0):
    rng = np.random.default_rng(seed)
    lab, st = [], []
    for p in range(n_proofs):
        home = ["11", "28", "54"][p % 3]
        seq = [home] * int(rng.integers(3, 6))
        if rng.random() < 0.6:
            away = ["11", "28", "54"][(p + 1) % 3]
            seq += [away] * int(rng.integers(1, 3)) + ([home] if rng.random() < 0.5 else [])
        pid = f"leandojo:T{p}"
        for i, a in enumerate(seq):
            for j in ("claude-haiku-5-5", "claude-sonnet-5-5"):
                lab.append({"proof_id": pid, "step": i, "judge": j, "msc": a, "confidence": 0.9})
            st.append({"proof_id": pid, "step": i, "file_path": f"Mathlib/F{p % 7}/X{p % 11}.lean", "tactic": "simp",
                       "state_before": _goal(a, rng), "state_after": _goal(a, rng), "theorem": f"T{p}"})
    return pd.DataFrame(lab), pd.DataFrame(st)


@pytest.fixture(scope="module")
def model(tmp_path_factory):
    lab, st = _data()
    out = tmp_path_factory.mktemp("sg") / "model.json"
    m = T.fit_all(lab, st, out, keep_weights=10**9, say=lambda *_: None)
    return m, out, lab, st


def test_read_goals_splits_on_dashes_or_blank_lines():
    assert T.read_goals("a\n---\nb\n  ---  \nc") == ["a", "b", "c"]
    assert T.read_goals("a\nb\n\nc\n") == ["a\nb", "c"]


def test_pooling_gives_distributions():
    rng = np.random.default_rng(0)
    p_seq, p_text = rng.dirichlet(np.ones(5), 20), rng.dirichlet(np.ones(5), 20)
    cur = rng.integers(0, 5, 20)
    nxt = np.where(rng.random(20) < 0.5, cur, rng.integers(0, 5, 20))
    w = T.tune_pooling(cur, nxt, p_seq, p_text)
    P = T.apply_pooling(cur, p_seq, p_text, w)
    assert np.allclose(P.sum(1), 1) and (P >= 0).all()


def test_exported_tagger_and_filter_match_the_fitted_models(model):
    m, out, lab, st = model
    a = T.load_steps(lab, st)
    ix = {x: i for i, x in enumerate(m["areas"])}
    tagger = T.Tagger(len(ix)).fit(a["state_before"].tolist(), a["area"].map(ix).to_numpy())
    s = T.Suggester(out)
    goals = a["state_before"].tolist()[:30]
    assert np.abs(tagger.proba(goals) - np.stack([s.tag(g) for g in goals])).max() < 2e-3
    from markov_lean.home_model import D_MAX, HomeExcursion

    seqs = T.sequences(a, m["areas"])
    m2 = HomeExcursion(len(ix), D_MAX).fit(list(seqs["seq"]), list(seqs["folder"]))
    for seq, (A, P) in zip(seqs["seq"][:10], T.m2_filter(m2, list(seqs["seq"][:10]), ["?"] * 10)):
        al = s._forward([int(x) for x in seq])
        for t in range(len(seq) - 1):
            q = s._pred(al[t], int(seq[t]))
            assert np.abs(q / q.sum() - P[t] / P[t].sum()).max() < 1e-3


def test_suggester_ranks_the_other_areas(model):
    _, out, _, _ = model
    r = T.Suggester(out).run([_goal("11", np.random.default_rng(1)) for _ in range(4)])
    assert r["areas"][-1] == "11" and len(r["next"]) == 2
    assert all(n["area"] != "11" for n in r["next"])
    assert 0 <= r["p_switch_next"] <= 1


@pytest.mark.skipif(shutil.which("node") is None, reason="needs Node to run the page's script")
def test_page_script_matches_python(model, tmp_path):
    m, out, _, _ = model
    rng = np.random.default_rng(2)
    goals = [_goal("28", rng), _goal("28", rng), _goal("54", rng)]
    m["switch_threshold"] = 0.5
    m["pooling"] = {"a": 0.75, "b": 0.5, "switch_coef": [0.9, 0.3], "switch_intercept": 0.1}
    m["stall"] = {"features": list(T.STALL_FEATURES) + list(T.STALL_AREA_FEATURES), "coef": [0.1] * 14,
                  "intercept": -0.2, "mean": [0.0] * 14, "scale": [1.0] * 14}
    mp = tmp_path / "m.json"
    mp.write_text(json.dumps(m))
    py = T.Suggester(mp).run(goals)
    script = (f"globalThis.window = {{Site: {{}}}}; require({json.dumps(str(JS))});"
              f"const m = JSON.parse(require('fs').readFileSync({json.dumps(str(mp))}, 'utf8'));"
              f"window.Site.Suggest.load(m); console.log(JSON.stringify(window.Site.Suggest.run({json.dumps(goals)})));")
    js = json.loads(subprocess.run(["node", "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout)
    assert [s["area"] for s in js["steps"]] == py["areas"]
    assert js["home"] == py["home"]
    assert abs(js["p_switch"] - py["p_switch_next"]) < 1e-6
    assert abs(js["stall"] - py["stall"]) < 1e-6
    assert [n["area"] for n in js["next"]] == [n["area"] for n in py["next"]]
    for a, b in zip(js["next"], py["next"]):
        assert abs(a["p"] - b["p"]) < 1e-6


def test_metrics_match_definitions():
    from sklearn.metrics import roc_auc_score

    rng = np.random.default_rng(3)
    s, y = rng.random(500), (rng.random(500) < 0.3).astype(float)
    gid, ng = E._auc_setup(s)
    assert abs(E._wauc(gid, ng, y, np.ones(500)) - roc_auc_score(y, s)) < 1e-9
    assert E._ece(np.full(10, 0.3), np.array([1, 0, 0, 1, 0, 0, 1, 0, 0, 0.0]), np.ones(10)) < 1e-9
    # destination rank ignores the current area
    P = np.array([[0.7, 0.2, 0.1], [0.1, 0.1, 0.8]])
    sc = E.Scored(P, np.array([0, 2]), np.array([0, 2]), np.array([2, 0]), np.array([False, True]))
    assert list(sc.rank) == [1, 0]
    m = sc.metrics(np.ones(2))
    assert m["dest_top1"] == 0.5 and m["dest_top3"] == 1.0


def test_tagged_areas_hold_through_unsure_steps():
    P = np.array([[0.9, 0.1], [0.4, 0.6], [0.2, 0.8], [0.45, 0.55]])
    assert list(T.tagged_areas(P, 0.7)) == [0, 0, 1, 1]



def test_moves_and_baselines():
    seqs = pd.DataFrame({"seq": [np.array([0, 0, 1, 0]), np.array([1, 1, 2])], "fold": [1, 2]})
    mv = E.moves_table(seqs)
    assert list(mv["is_return"][mv["cur"] != mv["nxt"]]) == [False, True, False]
    b = E.Baselines(3).fit(list(seqs["seq"]))
    for f in (b.marginal, b.current_only, b.chain):
        assert np.allclose(f(np.array([0, 1, 2])).sum(1), 1)
    assert list(E.dwell_of(np.array([0, 0, 1, 1, 1, 0]))) == [1, 2, 1, 2, 3, 1]
