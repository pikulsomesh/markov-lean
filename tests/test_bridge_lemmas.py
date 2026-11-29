"""Tests for the bridge-lemma analysis. Synthetic tables only, no files outside tmp_path."""
from __future__ import annotations

import itertools
import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import bridge_lemmas as bl
from markov_lean.msc import CODES

C = {c: i for i, c in enumerate(CODES)}


# ------------------------------------------------------------------ small pieces


def test_kappa_matches_sklearn():
    from sklearn.metrics import cohen_kappa_score

    rng = np.random.default_rng(0)
    a = rng.integers(0, 5, 400)
    b = np.where(rng.random(400) < 0.6, a, rng.integers(0, 5, 400))
    conf = np.zeros((bl.K, bl.K))
    np.add.at(conf, (a, b), 1)
    assert bl.kappa(conf) == pytest.approx(cohen_kappa_score(a, b))


def test_gini_and_cover():
    assert bl.gini_rows(np.ones(10))[0] == pytest.approx(0.0)
    x = np.zeros(10)
    x[3] = 5
    assert bl.gini_rows(x)[0] == pytest.approx(0.9)
    assert bl.cover_rows(np.array([5, 3, 1, 1]), 0.5)[0] == 1
    assert bl.cover_rows(np.array([5, 3, 1, 1]), 0.8)[0] == 2
    assert bl.cover_rows(np.array([[1, 1, 1, 1]]), 0.5)[0] == 2


def test_shuffle_expected_matches_enumeration():
    labels = [0, 0, 1, 1, 2]
    perms = set(itertools.permutations(labels))
    brute = np.mean([sum(a != b for a, b in zip(p[:-1], p[1:])) for p in perms])
    got = bl.shuffle_expected(np.zeros(5, int), np.array(labels), 1)
    assert got[0] == pytest.approx(brute)
    # a single step has no move
    assert bl.shuffle_expected(np.array([0]), np.array([3]), 2).tolist() == [0.0, 0.0]


def test_step_premises_majority_ties_go_to_first_cited():
    steps = pd.DataFrame({"pidx": [0, 0, 0]})
    cites = pd.DataFrame({"sidx": [0, 0, 1, 1, 1], "pos": [0, 1, 0, 1, 2],
                          "area": [C["28"], C["11"], C["11"], C["28"], C["28"]]})
    sp = bl.step_premises(steps, cites)
    assert sp["maj"].tolist() == [C["28"], C["28"], -1]
    assert sp["n_res"].tolist() == [2, 3, 0]
    assert sp["n_areas"].tolist() == [2, 2, 0]


def test_neighbours_rank_by_cocitation():
    anchor = np.array([1, 1, 1, 1, 2, 2])
    area = np.array([1, 5, 5, 7, 3, 3])
    nb = bl.neighbours(anchor, area, 2)
    assert nb == {1: [5, 7], 2: [3]}


def test_interval_and_public_drop_private_keys():
    out = bl.public({"a": {"est": 1.0, "_boot": np.arange(3)}, "b": float("nan"), "c": np.int64(3)})
    assert out == {"a": {"est": 1.0}, "b": None, "c": 3}
    e = bl.interval(0.5, np.array([0.4, 0.5, 0.6, np.nan]))
    assert e["lo"] < 0.5 < e["hi"]


# ------------------------------------------------------------------ synthetic data, end to end


def synthetic(n_proofs: int = 60, seed: int = 0) -> bl.Data:
    """Proofs in area 28 (or 11) whose goal never moves; every step cites an own-area lemma, and one step in
    three also cites the bridge lemma ``norm_bridge`` (area 26); in one proof in three the goal visits 26 for one
    step, the step before cites the bridge lemma and the visiting step cites only 26 lemmas."""
    rng = np.random.default_rng(seed)
    srows, crows = [], []
    for p in range(n_proofs):
        home = C["28"] if p % 2 else C["11"]
        n = 6
        goals = [home] * n
        if p % 3 == 0:
            goals[3] = C["26"]
        for s in range(n):
            sidx = len(srows)
            nxt = goals[s + 1] if s + 1 < n else -1
            srows.append({"pidx": p, "proof_id": f"p{p}", "step": s, "goal": goals[s], "conf": 0.5 + 0.1 * (s % 5),
                          "goal_next": nxt, "move": 0 if nxt < 0 else (1 if nxt == goals[s] else 2),
                          "file_area": home, "proof_area": home})
            if goals[s] == C["26"]:   # a goal in 26 cites two 26 lemmas
                crows.append((sidx, p, 0, "real_lemma", "real_lemma", "exact", "", C["26"], C["26"]))
                crows.append((sidx, p, 1, "norm_bridge", "norm_bridge", "suffix", "", C["26"], C["26"]))
                continue
            own = f"own_{CODES[home]}_{rng.integers(0, 40)}"
            crows.append((sidx, p, 0, own, own, "exact", "", home, home))
            crows.append((sidx, p, 1, own + "b", own + "b", "namespace_open", "", home, home))
            if s % 3 == 1 or (s + 1 < n and goals[s + 1] == C["26"]):
                crows.append((sidx, p, 2, "norm_bridge", "norm_bridge", "suffix", "", C["26"], C["26"]))
    steps = pd.DataFrame(srows)
    cites = pd.DataFrame(crows, columns=["sidx", "pidx", "pos", "name", "lemma", "tier", "file", "area", "area_glue"])
    return bl.Data(steps, cites, [f"p{p}" for p in range(n_proofs)],
                   {"judge": "synthetic", "steps": len(steps), "proofs": n_proofs,
                    "steps_with_goal": len(steps), "moves": int((steps["move"] > 0).sum()),
                    "judge_switch_rate": float((steps["move"] == 2).mean()), "premise_areas_reproduced": True})


def test_run_variant_finds_the_bridge_lemma():
    data = synthetic()
    boot = bl.Boot(len(data.proofs), 50, 0)
    res, top, curves = bl.run_variant(data, "main", boot, n_null=20, say=lambda *a, **k: None)
    assert top.iloc[0]["lemma"] == "norm_bridge"
    assert top.iloc[0]["cross_share"] > 0.5
    va = res["validation"]["judge_vs_premise"]
    assert va["accuracy"]["est"] == pytest.approx(1.0)
    ca = res["cross_area"]
    assert 0 < ca["stay"]["share_steps_citing_other_area"]["est"] < 1
    # the bridge lemma is cited at every move into 26, so switches cite another area more often
    assert ca["switch"]["share_steps_citing_other_area"]["est"] > ca["stay"]["share_steps_citing_other_area"]["est"]
    de = res["destination"]
    assert de["share_citing_destination"]["est"] > de["expected_share_from_stay_moves"]["est"]
    rt = res["retrieval"]["goal"]["k"]
    losses = [rt[k]["share_steps_losing_premise"]["est"] for k in bl.KS]
    assert losses[0] > 0 and losses[-1] <= losses[0]
    assert res["concentration"]["cross"]["gini"] > res["concentration"]["within"]["gini"]
    assert set(curves) == {"cross", "within", "null"}


def test_strict_variant_drops_heuristic_tiers():
    data = synthetic()
    c = bl.variant_cites(data, "strict")
    assert set(c["tier"]) <= {"exact", "namespace_open"}
    assert "norm_bridge" not in set(bl.variant_cites(data, "no_suffix")["lemma"])
    with pytest.raises(ValueError):
        bl.variant_cites(data, "nope")


def test_coupling_counts_and_odds_ratio():
    data = synthetic()
    sp = bl.step_premises(data.steps, bl.variant_cites(data, "main"))
    boot = bl.Boot(len(data.proofs), 30, 1)
    cp = bl.coupling(data.steps, sp, boot)
    e = cp["all_pairs"]
    assert sum(e["counts"].values()) == e["n_pairs"]
    assert e["p_judge_switch_given_premise_change"]["est"] >= e["p_judge_switch_given_no_premise_change"]["est"]
    sh = cp["against_shuffle"]
    assert sh["judge"]["switch_rate"]["est"] > 0 and sh["judge"]["shuffle"]["est"] > 0


def test_run_writes_outputs(tmp_path):
    out = bl.run(out=tmp_path / "out", figures_dir=tmp_path / "fig", n_boot=20, n_null=10,
                 variants=["main", "strict"], data=synthetic(), verbose=False)
    for f in ("summary.json", "REPORT.md", "top_bridge_lemmas.csv", "bridge_lemmas.pdf", "bridge_lemmas.png"):
        assert (tmp_path / "out" / f).exists()
    assert (tmp_path / "fig" / "bridge_lemmas.pdf").exists()
    s = json.loads((tmp_path / "out" / "summary.json").read_text())
    assert set(s["variants"]) == {"main", "strict"}
    assert '"_boot"' not in json.dumps(s)
    assert "Bridge lemmas" in (tmp_path / "out" / "REPORT.md").read_text()
    top = pd.read_csv(tmp_path / "out" / "top_bridge_lemmas.csv")
    assert top.loc[top["variant"] == "main", "lemma"].iloc[0] == "norm_bridge"
    assert out["data"]["proofs"] == 60


# ------------------------------------------------------------------ loading from tables


def test_load_resolves_cited_names_and_judge_consensus():
    prem = pd.DataFrame({
        "theorem": ["Foo.a", "Bar.b", "Foo.p", "Foo.p"],
        "file_path": ["Mathlib/NumberTheory/X.lean", "Mathlib/MeasureTheory/Y.lean",
                      "Mathlib/NumberTheory/Z.lean", "Mathlib/NumberTheory/Z.lean"],
        "proof_id": ["leandojo:Foo.a", "leandojo:Bar.b", "leandojo:Foo.p", "leandojo:Foo.p"],
        "step": [0, 0, 0, 1],
        "cited": ["", "", "a Bar.b", "Nope.zzz"],
        "premise_areas": ["", "", "11 28", ""],
    })
    labels = pd.DataFrame({
        "proof_id": ["leandojo:Foo.p"] * 6,
        "step": [-1, -1, 0, 0, 1, 1],
        "judge": ["j1", "j2"] * 3,
        "msc": ["11", "11", "11", "11", "28", "11"],
        "confidence": [0.9, 0.7, 0.8, 0.6, 0.9, 0.9],
    })
    steps = prem[prem["proof_id"] == "leandojo:Foo.p"][["proof_id", "step"]]
    data = bl.load(prem, labels, steps)
    assert data.notes["premise_areas_reproduced"]
    st = data.steps.set_index("step")
    assert st.loc[0, "goal"] == C["11"] and st.loc[1, "goal"] == -1      # judges disagree on step 1
    assert st.loc[0, "conf"] == pytest.approx(0.7)
    assert st.loc[0, "proof_area"] == C["11"] and st.loc[0, "file_area"] == C["11"]
    assert st.loc[0, "move"] == 0                                            # no label on the next step
    c = data.cites.sort_values("pos")
    assert c["lemma"].tolist() == ["Foo.a", "Bar.b"]
    assert c["tier"].tolist() == ["namespace_open", "exact"]
    assert c["area"].tolist() == [C["11"], C["28"]]
    assert c["file"].tolist() == ["Mathlib/NumberTheory/X.lean", "Mathlib/MeasureTheory/Y.lean"]


def test_main_parses_arguments(monkeypatch):
    seen = {}
    monkeypatch.setattr(bl, "run", lambda *a, **k: seen.update(args=a, kw=k))
    assert bl.main(["--out", "x", "--n-boot", "7", "--variants", "strict", "--no-figures", "--figures-dir", ""]) == 0
    assert seen["args"][3] == "x" and seen["args"][4] is None
    assert seen["kw"]["n_boot"] == 7 and seen["kw"]["variants"] == ["strict"] and seen["kw"]["figures"] is False
