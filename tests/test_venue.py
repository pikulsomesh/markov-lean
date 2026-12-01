"""Dec 8 venue call (markov_lean.venue) on fake inputs."""
from __future__ import annotations

import json
import shutil

import pytest

import search_fixture as fx
from markov_lean import venue as V


@pytest.fixture
def cfg():
    return V.load_config()


def _switches(root, case, obs, null, p):
    d = root / "cases" / case / "switches"
    d.mkdir(parents=True)
    rep = {"sources": {"judge": {"strata": [{"kind": "all", "n_proofs": 300, "statistics": {"switch_rate": {
        "observed": obs, "nulls": {"shuffle": {"null_mean": null, "p_less": p}}}}}]}}}
    (d / "switches.json").write_text(json.dumps(rep))


def _ai_human(root, excl, equiv, source="judge"):
    d = root / "ai_human"
    d.mkdir(parents=True)
    rep = {"primary_source": source, "settings": {"equivalence_margin": 0.05}, "sources": {source: {
        "comparison": {"length_adjusted": {"ratio_difference": 0.01, "ratio_difference_ci95": [-0.02, 0.04],
                                           "ratio_difference_ci90": [-0.01, 0.03], "ci95_excludes_zero": excl,
                                           "equivalent_within_margin": equiv},
                       "project_permutation": {"p_two_sided": 0.5}}, "pairs": []}}}
    (d / "ai_human.json").write_text(json.dumps(rep))


def _run(cfg, root):
    return V.run(cfg, root, root / "cases", root / "ai_human" / "ai_human.json",
                 root / "three_judges" / "three_judges.json")


def test_all_pending(tmp_path, cfg):
    rep = _run(cfg, tmp_path)
    assert rep["verdict"] == "pending"
    assert [c["status"] for c in rep["criteria"]] == ["pending"] * 3
    assert len(rep["still_possible"]) == 2


def test_two_pass_is_icml(tmp_path, cfg):
    _switches(tmp_path, "sphere_packing", 0.30, 0.40, 0.001)
    _switches(tmp_path, "pnt", 0.32, 0.40, 0.01)
    _ai_human(tmp_path, excl=False, equiv=True)
    rep = _run(cfg, tmp_path)
    assert rep["criteria"][0]["status"] == "pass" and rep["criteria"][1]["status"] == "pass"
    assert rep["verdict"] == cfg["venue_pass"]


def test_two_fail_is_workshop(tmp_path, cfg):
    _switches(tmp_path, "sphere_packing", 0.39, 0.40, 0.2)
    _switches(tmp_path, "pnt", 0.39, 0.40, 0.3)
    _ai_human(tmp_path, excl=False, equiv=False)
    rep = _run(cfg, tmp_path)
    assert rep["criteria"][0]["status"] == "fail" and rep["criteria"][1]["status"] == "fail"
    assert rep["verdict"] == cfg["venue_fail"]


def test_provisional_source_flagged(tmp_path, cfg):
    _ai_human(tmp_path, excl=True, equiv=False, source="premise_proxy")
    c = _run(cfg, tmp_path)["criteria"][1]
    assert c["status"] == "pass" and c["provisional"]
    cfg["ai_human"]["pending_until_final_source"] = True
    assert _run(cfg, tmp_path)["criteria"][1]["status"] == "pending"


def test_classifier_search(tmp_path, cfg):
    root = tmp_path / "search"
    shutil.copytree(fx.FIXTURE / "minif2f", root / "minif2f")
    (root / "minif2f" / "area_l0.3").rename(root / "minif2f" / "classifier_l0.3")
    for f in (root / "minif2f" / "classifier_l0.3").glob("seed*/summary.jsonl"):
        rows = [json.loads(x) for x in f.read_text().splitlines() if x.strip()]
        f.write_text("".join(json.dumps({**r, "condition": "classifier_l0.3"}) + "\n" for r in rows))
    cfg["classifier_search"].update(root=str(root), expected_problems=12)
    c = V.classifier_search(cfg, tmp_path)
    assert c["status"] in ("pass", "fail") and c["problems"] == 12
    cfg["classifier_search"]["expected_problems"] = 244
    assert V.classifier_search(cfg, tmp_path)["status"] == "pending"


def test_cli_writes(tmp_path):
    out = tmp_path / "venue"
    assert V.main(["--results", str(tmp_path), "--out", str(out)]) == 0
    assert (out / "venue.md").read_text().startswith("#") or (out / "venue.md").stat().st_size > 0
