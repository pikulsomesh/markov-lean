"""Tests for markov_lean.lemma_kinds on tiny synthetic data (no data files, no API)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from markov_lean import lemma_kinds as lk


# ----------------------------------------------------------------------------- kinds


def test_move_kinds_detour_lasting_stay_end():
    # A A B A C: A->A stay; A->B detour (A comes back); B->A lasting (B never returns);
    # A->C lasting (A never returns); last position: end
    assert lk.move_kinds(["A", "A", "B", "A", "C"]) == ["stay", "detour", "lasting", "lasting", "end"]


def test_move_kinds_return_much_later_is_detour():
    assert lk.move_kinds(["A", "B", "C", "C", "A"]) == ["detour", "lasting", "stay", "lasting", "end"]


def test_move_kinds_edge_cases():
    assert lk.move_kinds([]) == []
    assert lk.move_kinds(["A"]) == ["end"]
    assert lk.move_kinds(["A", "B"]) == ["lasting", "end"]
    assert lk.move_kinds(["A", "B", "A"]) == ["detour", "lasting", "end"]


def test_kind_table_skips_unlabelled_steps_and_marks_adjacency_and_room():
    st = pd.DataFrame({"pidx": [0, 0, 0, 0, 0, 1, 1],
                       "step": [0, 1, 2, 3, 4, 0, 1],
                       "goal": [3, -1, 5, 3, 3, 7, 7]})
    t = lk.kind_table(st)
    assert t["kind"].tolist() == ["detour", "none", "lasting", "stay", "end", "stay", "end"]
    assert t["nxt"].tolist() == [5, -1, 3, 3, -1, 7, -1]
    # step 0 -> step 2 skips the unlabelled step 1
    assert t["adjacent"].tolist() == [False, False, True, True, False, True, False]
    # labelled steps after the next one
    assert t["room"].tolist() == [2, -1, 1, 0, -1, 0, -1]


def test_kind_table_order_independent_of_row_order():
    st = pd.DataFrame({"pidx": [0, 0, 0], "step": [2, 0, 1], "goal": [1, 1, 2]})
    t = lk.kind_table(st)
    # sequence by step: 1 (step 0), 2 (step 1), 1 (step 2)
    assert dict(zip(t["step"], t["kind"])) == {0: "detour", 1: "lasting", 2: "end"}


# ----------------------------------------------------------------------------- plumbing


@pytest.mark.parametrize("name,cat", [
    ("Nat.cast_add", "cast"), ("Int.cast_natCast", "cast"), ("ofReal_re", "cast"), ("Finset.coe_insert", "cast"),
    ("ENNReal.toReal_nonneg", "cast"),
    ("smul_eq_mul", "scalar_action"), ("norm_smul", "scalar_action"), ("nsmul_eq_mul", "scalar_action"),
    ("algebraMap_eq", "algebra_map"), ("Algebra.commutes", "algebra_map"),
    ("map_pow", "morphism_law"),
    ("Function.comp_apply", "unfolding"), ("LinearMap.add_apply", "unfolding"), ("id_eq", "unfolding"),
    ("if_pos", "logic"), ("not_lt", "logic"),
    ("Prod.ext_iff", "ext_mem"), ("Set.mem_setOf_eq", "ext_mem"), ("Finset.mem_univ", "ext_mem"),
    ("mul_comm", "ring_identity"), ("pow_succ'", "ring_identity"), ("two_mul", "ring_identity"),
    ("lt_of_le_of_lt", "order_identity"), ("le_max_left", "order_identity"), ("mul_le_mul", "order_identity"),
    ("div_pos", "order_identity"), ("half_pos", "order_identity"),
    ("pow_zero", "ring_identity"), ("norm_one", "trivial_value"), ("Nat.succ_eq_add_one", "trivial_value"),
])
def test_plumbing_patterns(name, cat):
    assert lk.plumbing_category(name) == cat


@pytest.mark.parametrize("name", [
    "setIntegral_congr", "measurableSet_Ioi", "Real.norm_eq_abs", "tendsto_const_nhds", "Real.pi_pos",
    "dist_eq_norm", "Polynomial.coeff_add", "le_of_tendsto", "Finset.sum_congr", "intervalIntegral.integral_of_le",
    "Complex.exp_add", "exists_prime_and_dvd", "Real.exp_pos",
])
def test_not_plumbing(name):
    assert lk.plumbing_category(name) == ""


def test_projections_are_stripped_before_matching():
    assert lk.strip_projections("Metric.mem_closure_iff.1") == "Metric.mem_closure_iff"
    assert lk.strip_projections("Real.pi_pos.le") == "Real.pi_pos"
    assert lk.strip_projections("Nat.one_le_iff_ne_zero.mpr") == "Nat.one_le_iff_ne_zero"
    assert lk.strip_projections("le_refl") == "le_refl"
    assert lk.plumbing_category("Metric.mem_closure_iff.1") == "ext_mem"
    assert lk.plumbing_category("Real.pi_pos.le") == ""


def test_plumbing_uses_resolved_name_too():
    # a bare cited name that is not plumbing, resolved to a cast lemma
    assert lk.plumbing_category("foo", "Nat.cast_foo") == "cast"
    assert lk.plumbing_category("foo", None) == ""


def test_narrow_set_is_the_reviewers_list():
    assert lk.NARROW == {"cast", "scalar_action", "algebra_map"}


def test_citation_plumbing_folder_rules():
    c = pd.DataFrame({"name": ["Real.pi_pos", "foo_bar", "baz_qux", "Nat.cast_add"],
                      "lemma": ["Real.pi_pos", "foo_bar", "baz_qux", "Nat.cast_add"],
                      "area": [3, -1, -1, -1], "area_glue": [3, 5, -1, 4]})
    assert lk.citation_plumbing(c).tolist() == ["", "glue_folder", "no_area_folder", "cast"]


def test_lemma_identity_trusts_only_strict_tiers():
    assert lk.lemma_identity("smul_eq_mul", "Ordinal.smul_eq_mul", "suffix") == "smul_eq_mul"
    assert lk.lemma_identity("sum_comm", "Finset.sum_comm", "namespace_open") == "Finset.sum_comm"


def test_mathlib_folder():
    assert lk.mathlib_folder("Mathlib/Analysis/SpecialFunctions/Pow/Real.lean") == "Analysis/SpecialFunctions"
    assert lk.mathlib_folder("Mathlib/Topology/Basic.lean") == "Topology"
    assert lk.mathlib_folder("") == ""


# ----------------------------------------------------------------------------- log-odds and bootstrap


def test_log_odds_sign_and_antisymmetry():
    y1 = np.array([30, 5, 5])
    y2 = np.array([10, 15, 15])
    prior = (y1 + y2) / (y1 + y2).sum() * 10
    d, z = lk.log_odds(y1, y2, prior)
    assert z[0] > 0 and z[1] < 0
    d2, z2 = lk.log_odds(y2, y1, prior)
    assert np.allclose(d, -d2) and np.allclose(z, -z2)


def test_log_odds_equal_rates_give_zero():
    y = np.array([10, 20, 30])
    _, z = lk.log_odds(y, 2 * y, (3 * y) / (3 * y).sum() * 5)
    assert np.allclose(z, 0, atol=1e-9)


def test_boot_ratio_point_estimate_and_interval():
    b = lk.Boot(4, n_boot=200, seed=1)
    r = b.ratio(np.array([0, 0, 1, 2, 3]), np.array([1.0, 0.0, 1.0, 1.0, 0.0]))
    assert r["est"] == pytest.approx(0.6)
    assert 0 <= r["lo"] <= r["est"] <= r["hi"] <= 1


# ----------------------------------------------------------------------------- small end-to-end


def _toy():
    # proof 0: areas 1,1,2,1 (stay, detour, lasting, end); proof 1: 3,4 (lasting, end)
    st = pd.DataFrame({"pidx": [0, 0, 0, 0, 1, 1], "step": [0, 1, 2, 3, 0, 1], "goal": [1, 1, 2, 1, 3, 4],
                       "n_cited": [1, 2, 1, 0, 1, 0], "any_name_nonplumb": [True, True, False, False, True, False],
                       "theorem": ["t0"] * 4 + ["t1"] * 2, "file_path": ["f0"] * 4 + ["f1"] * 2,
                       "tactic": ["x"] * 6})
    st = lk.kind_table(st)
    cites = pd.DataFrame({
        "sidx": [0, 1, 1, 2, 4],
        "pidx": [0, 0, 0, 0, 1],
        "name": ["a_lemma", "b_lemma", "Nat.cast_add", "Nat.cast_mul", "d_lemma"],
        "lemma": ["a_lemma", "b_lemma", "Nat.cast_add", "Nat.cast_mul", "d_lemma"],
        "tier": ["exact"] * 5, "file": [""] * 5,
        "area": [1, 2, 5, 5, 4], "area_glue": [1, 2, 5, 5, 4]})
    cites["ident"] = cites["name"]
    cites["plumb"] = lk.citation_plumbing(cites)
    cites["strict"] = True
    cites["folder"] = ""
    return st, cites


def test_retrieval_loss_with_and_without_plumbing():
    st, cites = _toy()
    boot = lk.Boot(2, n_boot=50, seed=0)
    r = lk.retrieval_loss(st, cites, boot)["strict"]
    # base: steps 0, 1, 2, 4 (goal area and an area-bearing lemma)
    # paper: step 1 cites areas 2 and 5 with goal 1 -> lost; step 2 cites 5 with goal 2 -> lost;
    # step 4 cites 4 with goal 3 -> lost; step 0 cites 1 with goal 1 -> kept. 3 / 4
    assert r["paper"]["all steps with a goal area"]["share"]["est"] == pytest.approx(0.75)
    # without plumbing: step 2 only cites a cast -> no longer lost; step 1 still lost through b_lemma
    assert r["no plumbing"]["all steps with a goal area"]["share"]["est"] == pytest.approx(0.5)
    assert r["no narrow plumbing"]["all steps with a goal area"]["share"]["est"] == pytest.approx(0.5)
    assert r["paper"]["lasting"]["steps"] == 2


def test_interface_destination_and_origin():
    st, cites = _toy()
    boot = lk.Boot(2, n_boot=50, seed=0)
    res = lk.interface(st, cites, boot)["strict/all_lemmas"]
    # detour 1 -> 2 at step 1 cites a lemma from 2 (destination)
    assert res["detour"]["lemma_in_destination"]["est"] == pytest.approx(1.0)
    # lasting moves: step 2 (2 -> 1) cites area 5 (neither); step 4 (3 -> 4) cites area 4 (destination)
    assert res["lasting"]["lemma_in_destination"]["est"] == pytest.approx(0.5)
    assert res["lasting"]["neither"]["est"] == pytest.approx(0.5)


def test_enrichment_counts_one_per_step_and_lemma():
    st, cites = _toy()
    dup = pd.concat([cites, cites.iloc[[0]]], ignore_index=True)
    e = lk.enrichment(st, dup, min_cites=1)
    row = e.set_index("lemma").loc["a_lemma"]
    assert (row["stay"], row["detour"], row["lasting"]) == (1, 0, 0)
    assert {"z_lasting_vs_stay", "z_detour_vs_stay", "z_lasting_vs_detour"} <= set(e.columns)
