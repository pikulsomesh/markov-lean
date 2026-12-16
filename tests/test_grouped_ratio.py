"""Synthetic checks of markov_lean.grouped_ratio (no data files, no API)."""

import numpy as np
import pandas as pd

from markov_lean import grouped_ratio as gr


def test_group_maps_cover_every_code():
    assert gr.group_map("msc2") is None
    two = gr.group_map("two_cluster")
    six = gr.group_map("coarse6")
    assert len(two) == len(six) == 100
    assert {two[c] for c in gr.ANALYSIS_CLUSTER} == {"analysis"}
    assert two["03"] == two["68"] == two["13"] == "other"
    assert six["26"] == six["46"]          # both analysis in the six coarse groups
    assert six["11"] != six["26"]


def test_prevalence_counts_switches_between_labelled_steps_only():
    st = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"] * 3 + ["c"] * 2,
                       "step": [0, 1, 2, 3, 0, 1, 2, 0, 1]})
    # a: 26, gap, 26, 28 -> switch; b: 11, 11, gap -> no switch; c: one labelled step -> dropped
    lab = pd.Series(["26", None, "26", "28", "11", "11", None, "13", None], dtype=object)
    r = gr.prevalence(st, lab)
    assert r["proofs"] == 2 and r["steps"] == 5
    assert r["share_with_switch"] == 0.5


def test_grouping_before_and_after_consensus():
    p = pd.DataFrame({"proof_id": ["a"] * 3, "step": [0, 1, 2],
                      "msc_h": ["26", "28", "11"], "msc_s": ["28", "28", "11"],
                      "conf_h": [0.9] * 3, "conf_s": [0.9] * 3})
    # merged before the consensus, the 26/28 disagreement becomes an agreed analysis step
    before = gr.grouped_label(p, "two_cluster", "before")
    assert list(before) == ["analysis", "analysis", "other"]
    # merged on the headline's consensus steps, the disagreement stays unlabelled
    after = gr.grouped_label(p, "two_cluster", "headline_steps")
    assert pd.isna(after.iloc[0]) and list(after.iloc[1:]) == ["analysis", "other"]
    # merging can only remove switches between labelled steps
    st = p[["proof_id", "step"]]
    raw = gr.prevalence(st, gr.grouped_label(p, "msc2", "before"))["share_with_switch"]
    merged = gr.prevalence(st, after)["share_with_switch"]
    assert merged <= raw or np.isnan(raw)


def test_api_idioms_merges_two_groups_only():
    api = gr.group_map("api_idioms")
    assert len(api) == 100
    assert api["26"] == api["28"] == api["54"] != api["12"]
    assert api["12"] == api["13"] == api["16"]
    assert api["30"] == "30" and api["05"] == "05" and api["11"] == "11"   # every other code unchanged
    assert len(set(api.values())) == 100 - 4


def test_within_group_switches_counts_switches_that_merging_removes():
    st = pd.DataFrame({"proof_id": ["a"] * 5 + ["b"] * 3, "step": [0, 1, 2, 3, 4, 0, 1, 2]})
    # a: 26 -> 28 (inside), 28 -> 05 (outside), 05 -> 54 (outside), gap, 54; b: 12 -> 16 (inside), 16 -> 30
    lab = pd.Series(["26", "28", "05", "54", None, "12", "16", "30"], dtype=object)
    w = gr.within_group_switches(st, lab)
    assert w["adjacent_switches"] == 5
    assert w["api_analysis"]["switches"] == 1 and w["api_algebra"]["switches"] == 1
    assert w["merged_total"]["share"] == 2 / 5
    p = pd.DataFrame({"proof_id": st.proof_id, "step": st.step, "msc_h": lab, "msc_s": lab,
                      "conf_h": 0.9, "conf_s": 0.9})
    merged = gr.grouped_label(p, "api_idioms", "headline_steps")
    assert gr.adjacent_switches(st, merged).shape[0] == 5 - 2
