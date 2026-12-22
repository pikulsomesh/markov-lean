"""AI-written vs human-written comparison (markov_lean.ai_human). Synthetic and tiny fixture cases only."""
from __future__ import annotations

import json

import numpy as np
import pandas as pd
import pytest

from markov_lean import ai_human as H


@pytest.fixture(scope="module")
def cfg():
    return H.load_config()


def test_exact_shuffle_matches_brute_force():
    lab = pd.DataFrame({"proof_id": ["a"] * 5, "step": range(5), "area": list("xxyxz")})
    p = H.proofs_from_labels(lab, "area").iloc[0]
    assert p.switch_rate == pytest.approx(3 / 4)
    # brute force over all orderings of the multiset x,x,x,y,z
    import itertools

    rates = [np.mean([a != b for a, b in zip(o, o[1:])]) for o in itertools.permutations("xxxyz")]
    assert p.shuffle == pytest.approx(np.mean(rates))


def test_unlabelled_and_root_steps_dropped():
    lab = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"] * 2, "step": [-1, 0, 1, 2, 0, 1],
                        "area": ["q", "x", None, "x", "y", ""]})
    p = H.proofs_from_labels(lab, "area")
    assert list(p.proof_id) == ["a"] and p.iloc[0].length == 2 and p.iloc[0].switch_rate == 0


def test_synthetic_difference_recovered(cfg):
    rep = H.analyse(H.synthetic(cfg, seed=0), cfg, n_boot=200, n_perm=200)
    c = rep["sources"]["judge"]["comparison"]
    adj = c["length_adjusted"]
    assert adj["ratio_difference"] < -0.03 and adj["ci95_excludes_zero"]
    assert c["project_permutation"]["p_two_sided"] < 0.05
    assert rep["primary_source"] == "judge"
    assert "rh" in rep["sources"]["judge"]["mixed"]


def test_synthetic_no_difference_is_equivalent(cfg):
    df = H.synthetic(cfg, seed=1, stay={"ai": 0.4, "human": 0.4, "mixed": 0.4}, n=300)
    adj = H.analyse(df, cfg, n_boot=200, n_perm=100)["sources"]["judge"]["comparison"]["length_adjusted"]
    assert not adj["ci95_excludes_zero"]
    assert abs(adj["ratio_difference"]) < 0.05


def _write_cases(root, cfg, rng):
    """navier_stokes: judge switches CSV; pfr: free labels; sphere_packing + gauss: source proxy."""
    def seqs(case, n, stay):
        rows = []
        for p in range(n):
            a = [rng.integers(3)]
            for _ in range(int(rng.integers(2, 12))):
                a.append(a[-1] if rng.random() < stay else rng.integers(3))
            rows += [(f"{case}:t{p}", s, str(x)) for s, x in enumerate(a)]
        return pd.DataFrame(rows, columns=["proof_id", "step", "premise_area"])

    ns = H.proofs_from_labels(seqs("navier_stokes", 60, 0.5), "premise_area")
    (root / "navier_stokes" / "switches").mkdir(parents=True)
    ns.rename(columns={"shuffle": "shuffle_switch_rate"}).assign(source="judge").to_csv(
        root / "navier_stokes" / "switches" / "proofs.csv", index=False)
    (root / "pfr").mkdir()
    seqs("pfr", 60, 0.3).to_parquet(root / "pfr" / "free_labels.parquet")
    for case in ("sphere_packing", "sphere_packing_gauss"):
        d = root / "source" / case
        d.mkdir(parents=True)
        H.proofs_from_labels(seqs(case, 50, 0.4), "premise_area").rename(
            columns={"shuffle": "shuffle_switch_rate"}).to_csv(d / "proofs_premise.csv", index=False)


def test_load_and_cli_on_fixture(tmp_path, cfg):
    cases = tmp_path / "cases"
    _write_cases(cases, cfg, np.random.default_rng(0))
    df, found = H.load_all(cfg, cases, case_dirs={"pfr": cases / "pfr"})
    assert found["navier_stokes"] == ["judge"] and found["pfr"] == ["premise"]
    assert found["sphere_packing_gauss"] == ["premise_proxy"]
    out, paper = tmp_path / "out", tmp_path / "fig"
    rc = H.main(["--cases", str(cases), "--case-dir", f"pfr={cases / 'pfr'}", "--out", str(out),
                 "--paper", str(paper), "--n-boot", "100", "--n-perm", "100"])
    assert rc == 0
    rep = json.loads((out / "ai_human.json").read_text())
    # judge source has only an AI project, premise only a human one: the proxy has both sides
    assert rep["primary_source"] == "premise_proxy"
    assert rep["sources"]["premise_proxy"]["pairs"][0]["ai"] == "sphere_packing_gauss"
    tex = (paper / "table_ai_human.tex").read_text()
    assert "\\begin{tabular}" in tex and "{,}" not in tex.split("\\midrule")[-1].split("&")[0]
    assert (paper / "ai_human.pdf").stat().st_size > 1000


def test_cli_no_cases(tmp_path):
    # configs/ai_human.yaml points pfr at results/pfr, which holds saved labels: point it at the empty folder too
    assert H.main(["--cases", str(tmp_path), "--case-dir", f"pfr={tmp_path / 'pfr'}",
                   "--out", str(tmp_path / "o"), "--paper", ""]) == 2
