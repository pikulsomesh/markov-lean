import json

import pytest

from markov_lean import prover_bounds as pb


def test_cp_upper_matches_known_values():
    # upper ends of two-sided 95% Clopper-Pearson intervals
    assert pb.cp_upper(2, 244) == pytest.approx(0.02929, abs=1e-4)
    assert pb.cp_upper(2, 212) == pytest.approx(0.03366, abs=1e-4)
    assert pb.cp_upper(1, 402) == pytest.approx(0.01378, abs=1e-4)
    assert pb.cp_upper(0, 10) == pytest.approx(1 - 0.025 ** (1 / 10), abs=1e-9)
    assert pb.cp_upper(5, 5) == 1.0


def _write(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")


def test_minif2f_bounds_counts_discordance_and_elaboration(tmp_path):
    lm = [{"proof_id": "a", "solved": True, "stop_reason": "solved"},
          {"proof_id": "b", "solved": False, "stop_reason": "budget"},
          {"proof_id": "c", "solved": False, "stop_reason": "statement error: x"},
          {"proof_id": "d", "solved": False, "stop_reason": "exhausted"}]
    area = [dict(lm[0]), {"proof_id": "b", "solved": True, "stop_reason": "solved"}, dict(lm[2]), dict(lm[3])]
    _write(tmp_path / "lm" / "seed0" / "summary.jsonl", lm)
    _write(tmp_path / "area_l0.3" / "seed0" / "summary.jsonl", area)
    out = pb.minif2f_bounds(tmp_path)
    assert out["statement_errors"] == 1
    a = out["arms"]["area_l0.3"]
    assert (a["shared"], a["elaborating"], a["only_this_arm"], a["only_lm"]) == (4, 3, 1, 0)
    assert a["upper95_elaborating"] == pytest.approx(pb.cp_upper(1, 3))


def test_haiku_bounds_reads_order_matters(tmp_path):
    rep = {"paired_goals": 1032, "order_matters": {"goals": 402},
           "arms": {"classifier_l0.3": {"only_this_arm": 0, "only_lm": 1}}}
    f = tmp_path / "report.json"
    f.write_text(json.dumps(rep))
    h = pb.haiku_bounds(f)
    assert h["discordant"] == 1
    assert h["upper95_order_matters"] == pytest.approx(0.01378, abs=1e-4)
    assert h["upper95_all"] == pytest.approx(0.00539, abs=1e-4)
