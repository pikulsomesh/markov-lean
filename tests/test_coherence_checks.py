"""Synthetic checks of markov_lean.coherence_checks (no data files)."""

import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import coherence_checks as cc
from markov_lean import switches as sw


def _areas(seqs):
    rows = [{"proof_id": f"p{i:04d}", "step": t, "area": f"{a:02d}"} for i, s in enumerate(seqs) for t, a in enumerate(s)]
    return pd.DataFrame(rows)


def _coherent(rng, P=300, L=20, K=6):
    out = []
    for _ in range(P):
        a, b = rng.choice(K, 2, replace=False)
        cut = rng.integers(3, L - 3)
        out.append([a] * cut + [b] * (L - cut))
    return out


def _iid(rng, P=300, L=20, K=6):
    return [list(rng.integers(0, K, L)) for _ in range(P)]


def _markov(rng, P=300, L=40, K=6, stay=0.85):
    out = []
    for _ in range(P):
        s = [rng.integers(K)]
        for _ in range(L - 1):
            s.append(s[-1] if rng.random() < stay else rng.integers(K))
        out.append(s)
    return out


def test_ratio_below_one_for_segments_and_near_one_for_iid():
    rng = np.random.default_rng(0)
    _, coh = cc.analyse(_areas(_coherent(rng)), n_perm=100, n_boot=200, seed=0)
    _, iid = cc.analyse(_areas(_iid(rng)), n_perm=100, n_boot=200, seed=0)
    c, i = coh["all"], iid["all"]
    assert c["ratio"] < 0.3 and c["ratio_ci95"][1] < 1
    assert c["p_less"] < 0.05
    assert 0.9 < i["ratio"] < 1.1
    assert i["ratio_ci95"][0] < 1 < i["ratio_ci95"][1]
    # exact shuffle expectation agrees with simulated shuffles
    assert abs(c["shuffle"] - c["shuffle_simulated"]) < 0.01
    assert abs(i["shuffle"] - i["shuffle_simulated"]) < 0.01


def test_masks_subset_proofs():
    rng = np.random.default_rng(1)
    seqs = _coherent(rng, P=100) + _iid(rng, P=100)
    _, r = cc.analyse(_areas(seqs), proof_masks=lambda s: {"first": np.arange(s.P) < 100}, n_perm=50, n_boot=50)
    assert r["first"]["n_proofs"] == 100
    assert r["first"]["ratio"] < r["all"]["ratio"]


def test_lag_curve_decays_for_markov_and_is_flat_for_iid():
    rng = np.random.default_rng(2)
    mk = cc.lag_curve(sw.Sequences(_areas(_markov(rng))), max_lag=16, n_boot=100)
    iid = cc.lag_curve(sw.Sequences(_areas(_iid(rng, L=40))), max_lag=16, n_boot=100)
    ex = np.asarray(mk["excess"])
    assert ex[0] > 0.5 and ex[0] > ex[4] > ex[15]
    assert 2 < mk["half_length"] < 10
    assert mk["observed"][0] == pytest.approx(1 - np.mean(
        sw.per_proof_stats(sw.Sequences(_areas(_markov(np.random.default_rng(2)))),
                           sw.Sequences(_areas(_markov(np.random.default_rng(2)))).y[None])["switch_rate"]), abs=1e-9)
    assert np.all(np.abs(iid["excess"]) < 0.03)


def test_half_length_interpolates():
    assert cc.half_length(np.array([0.4, 0.3, 0.2, 0.1])) == pytest.approx(3.0)
    assert cc.half_length(np.array([0.4, 0.1])) == pytest.approx(1 + 0.2 / 0.3)
    assert cc.half_length(np.array([0.4, 0.35, 0.3])) == float("inf")
    assert cc.exp_length(0.5 * np.exp(-np.arange(1, 9) / 3.0)) == pytest.approx(3.0)


def test_n_goals_and_targets():
    one = "x : ℕ\nh : x = 1\n⊢ x + 0 = 1"
    two = "case pos\nx : ℕ\n⊢ P x\n\ncase neg\nx : ℕ\n⊢ Q x ∧\n    R x"
    assert cc.n_goals(one) == 1 and cc.n_goals(two) == 2 and cc.n_goals(None) == 0
    assert cc.goal_targets(two) == "⊢ P x\n⊢ Q x ∧\n    R x"
    assert cc.jaccard("⊢ a b", "⊢ a b") == 1.0
    assert cc.jaccard("⊢ a", "⊢ b") == pytest.approx(1 / 3)


def test_merge_map_union_find_and_coarse_map():
    m = cc.merge_map([("03", "05", 9), ("12", "13", 8), ("05", "68", 7)])
    assert m["03"] == m["05"] == m["68"] == "03+05+68"
    assert m["12"] == "12+13"
    codes = [c for cs in cc.COARSE_GROUPS.values() for c in cs]
    assert len(codes) == len(set(codes)) and len(cc.COARSE_GROUPS) == 6
    assert cc.coarse_group("26") == "analysis" and cc.coarse_group("5") == "discrete"


def _raw(rng, P=60, L=10):
    rows = []
    for i in range(P):
        base = f"{rng.choice([11, 26, 28, 54]):02d}"
        for t in [-1, *range(L)]:
            a = base if rng.random() < 0.85 else f"{rng.choice([3, 5, 13]):02d}"
            b = a if rng.random() < 0.8 else f"{rng.choice([3, 5, 68]):02d}"
            rows += [{"proof_id": f"p{i}", "step": t, "judge": cc.HAIKU, "msc": a, "confidence": rng.uniform(0.4, 1)},
                     {"proof_id": f"p{i}", "step": t, "judge": cc.SONNET, "msc": b, "confidence": rng.uniform(0.4, 1)}]
    return pd.DataFrame(rows)


def test_consensus_matches_bridges_and_kinds():
    from markov_lean.bridges import judge_areas

    raw = _raw(np.random.default_rng(3))
    pairs = cc.paired_labels(raw)
    mine = cc.variant_areas(pairs, "consensus").sort_values(cc.KEY).reset_index(drop=True)
    ref = judge_areas(raw)[0].sort_values(cc.KEY).reset_index(drop=True)
    pd.testing.assert_frame_equal(mine[cc.KEY + ["area"]], ref[cc.KEY + ["area"]], check_dtype=False)
    assert len(cc.variant_areas(pairs, "tiebreak")) == len(pairs) == len(cc.variant_areas(pairs, "a"))
    hi = cc.variant_areas(pairs, "consensus", min_conf=0.8)
    assert len(hi) < len(mine)
    merged = cc.variant_areas(pairs, "consensus", mapping=cc.merge_map([("03", "05"), ("05", "68")]))
    assert len(merged) >= len(mine)
    top = cc.confusion_pairs(pairs, 3)
    assert len(top) == 3 and all(x < y for x, y, _ in top) and top[0][2] >= top[-1][2]


def test_agreement_scores_match_sklearn():
    from sklearn.metrics import cohen_kappa_score, normalized_mutual_info_score

    rng = np.random.default_rng(4)
    x = rng.integers(0, 5, 2000).astype(str)
    y = np.where(rng.random(2000) < 0.7, x, rng.integers(0, 5, 2000).astype(str))
    proof = np.repeat(np.arange(200), 10)
    r = cc.agreement_scores(proof, x, y, same_space=True, n_boot=100)
    assert r["nmi"] == pytest.approx(normalized_mutual_info_score(x, y), abs=1e-9)
    assert r["kappa"] == pytest.approx(cohen_kappa_score(x, y), abs=1e-9)
    assert r["nmi_ci95"][0] < r["nmi"] < r["nmi_ci95"][1]
    f = cc.agreement_scores(proof, np.char.add("f", x), y, n_boot=50)
    assert "kappa" not in f and f["nmi"] == pytest.approx(normalized_mutual_info_score(np.char.add("f", x), y))


def test_run_end_to_end(tmp_path):
    rng = np.random.default_rng(5)
    raw = _raw(rng, P=80, L=12)
    raw.to_parquet(tmp_path / "labels.parquet")
    steps = []
    for i in range(80):
        for t in range(12):
            g = "⊢ a b c" if t != 5 or i % 7 else "case h\n⊢ a\n\ncase g\n⊢ b"
            steps.append({"proof_id": f"p{i}", "step": t, "file_path": f"Mathlib/{['Algebra', 'Topology'][i % 2]}/X.lean",
                          "state_before": g + f" {t // 4}"})
    pd.DataFrame(steps).to_parquet(tmp_path / "steps.parquet")
    s = cc.run(tmp_path / "labels.parquet", tmp_path / "steps.parquet", tmp_path / "out", figure_dir=tmp_path / "fig",
               reference=None, significance=None, n_perm=30, n_boot=30, min_folder=10, figures=True, verbose=False)
    assert (tmp_path / "out" / "summary.json").exists() and (tmp_path / "out" / "REPORT.md").exists()
    assert (tmp_path / "fig" / "coherence_checks.pdf").exists() and (tmp_path / "out" / "coherence_checks.png").exists()
    j = json.loads((tmp_path / "out" / "summary.json").read_text())
    names = {v["name"] for v in j["variants"]}
    assert {"Consensus (headline)", "Haiku alone", "Sonnet alone", "Coarse 6 groups", "Single-goal steps only"} <= names
    assert j["reproduction"]["n_proofs"] == s["variants"][0]["result"]["n_proofs"]
    assert j["per_folder"]["n_folders"] == 2
    assert 0 < j["multigoal"]["share_multi_steps"] < 0.2


def test_thin_areas_drops_repeats_and_near_duplicates():
    areas = pd.DataFrame({"proof_id": ["p"] * 4 + ["q"] * 2, "step": [0, 1, 2, 3, 0, 1],
                          "area": ["11", "11", "26", "26", "05", "05"]})
    tok = {("p", 0): "a b", ("p", 1): "a b", ("p", 2): "a b c", ("p", 3): "x y", ("q", 0): "a", ("q", 1): "a"}
    tokens = pd.Series({k: frozenset(v.split()) for k, v in tok.items()})
    tokens.index = pd.MultiIndex.from_tuples(tokens.index)
    assert cc.thin_areas(areas, tokens, 1.0)["step"].tolist() == [0, 2, 3, 0]
    assert cc.thin_areas(areas, tokens, 0.5)["step"].tolist() == [0, 3, 0]
