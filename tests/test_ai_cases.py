import json
from types import SimpleNamespace

import numpy as np
import pandas as pd

from markov_lean import ai_cases, source_cases as sc
from markov_lean.premise_areas import AreaMap

ML = ".lake/packages/mathlib/Mathlib/"
PATHS = {"16": ML + "NumberTheory/Padics/Basic.lean", "20": ML + "Analysis/Normed/Group/Basic.lean", "own": "Foo/Bar.lean"}
CODE = {"16": "11", "20": "46"}


def _case(tmp, name="foo", n_proofs=40, L=6, seed=0):
    """A tiny CSV export: proofs whose steps cite one Mathlib area (11 or 46, sticky) or the project."""
    rng = np.random.default_rng(seed)
    d = tmp / name / "csv"
    d.mkdir(parents=True)
    steps, labels, prem, full = [], [], [], []
    for p in range(n_proofs):
        pid = f"{name}:Foo.t{p}"
        a = "16" if rng.random() < 0.5 else "20"
        for s in range(L):
            if rng.random() < 0.3:
                a = "20" if a == "16" else "16"
            kind = "own" if s == L - 1 else a
            paths = [PATHS[kind]] + ([PATHS["16"], PATHS["20"]] if s == 0 else [])
            steps.append({"proof_id": pid, "step": s, "theorem": f"Foo.t{p}", "file_path": "Foo/Bar.lean",
                          "tactic": f"simp [x{s}]", "state_before_chars": 9, "state_before_sha1": "0"})
            mir = [k for k in ([kind] + (["16", "20"] if s == 0 else [])) if k != "own"]
            maj = CODE[max(mir, key=mir.count)] if mir else ""
            labels.append({"proof_id": pid, "step": s, "file_area": "35", "premise_area": maj,
                           "premise_own_area": maj if kind != "own" else "35"})
            prem.append({"proof_id": pid, "step": s, "module": "Foo.Bar", "premises": "x",
                         "premise_paths": ";".join(paths)})
            full.append({"proof_id": pid, "step": s, "source": name, "split": name, "theorem": f"Foo.t{p}",
                         "file_path": "Foo/Bar.lean", "tactic": f"simp [x{s}]",
                         "state_before": f"x : ℕ\n⊢ f{p} x = g{s} {a}", "state_after": "", "true_area": ""})
    pd.DataFrame(steps).to_csv(d / "steps_compact.csv", index=False)
    pd.DataFrame(labels).to_csv(d / "free_labels.csv", index=False)
    pd.DataFrame(prem).to_csv(d / "premises.csv", index=False)
    pd.DataFrame(full).to_csv(d / "steps_full-001.csv", index=False)
    cfg = tmp / f"{name}.yaml"
    cfg.write_text(f"name: {name}\nroot: Foo\ndefault: '35'\nareas: {{}}\n")
    return d, cfg


def test_read_labels_matches_csv_and_keeps_codes_as_text(tmp_path):
    d, cfgp = _case(tmp_path)
    cfg = ai_cases.case_config(d, cfgp)
    st = ai_cases.read_steps(d, cfg["name"])
    lab, chk = ai_cases.read_labels(d, cfg, AreaMap.load(None))
    assert len(st) == len(lab) == 240
    assert chk == {"premise": 0.0, "premise_own": 0.0}
    assert set(lab["premise"]) <= {"11", "46", ""} and (lab["premise_own"] == "35").sum() == 40
    assert lab.loc[lab["step"] == 0, "disagree"].notna().all()


def test_run_writes_comparison_with_authorship(tmp_path):
    d, cfgp = _case(tmp_path)
    # a "human" proxy case through the same analyse_case path
    hd, hcfg = _case(tmp_path / "h", name="carleson", seed=1)
    cfg = ai_cases.case_config(hd, hcfg)
    lab, _ = ai_cases.read_labels(hd, cfg)
    human = tmp_path / "human"
    rep = sc.analyse_case("carleson", ai_cases.read_steps(hd, "carleson"), lab.drop(columns="file_area"),
                          n_perm=20, n_boot=50, seed=0, out=human / "carleson")
    (human / "summary.json").write_text(json.dumps({"carleson": rep}, default=sc.sw._jsonable))
    groups = tmp_path / "groups.yaml"
    groups.write_text("groups:\n  ai: [foo]\n  human: [carleson]\n")
    args = SimpleNamespace(case=[f"{d}={cfgp}"], human=str(human), work=str(tmp_path / "work"),
                           out=str(tmp_path / "out"), proxy_proofs=None, groups=str(groups), map=None,
                           n_perm=20, n_boot=50, seed=0, rho=True, rho_boot=20, rho_max_proofs=30,
                           rho_ref=None, denest=True, figure=str(tmp_path / "fig" / "ai_vs_human"), check=None)
    assert ai_cases.run(args) == 0
    tab = pd.read_csv(tmp_path / "out" / "comparison.csv")
    assert set(tab["case"]) == {"foo", "carleson"}
    row = tab[(tab["case"] == "foo") & (tab["labels"] == "premise")].iloc[0]
    assert row["authorship"] == "ai" and row["extraction"] == "exact" and row["n_proofs"] == 40
    assert row["switch_ratio_shuffle_ci95_lo"] <= row["switch_ratio_shuffle"] <= row["switch_ratio_shuffle_ci95_hi"]
    assert np.isfinite(row["rho_wp_headline"])
    lt = pd.read_csv(tmp_path / "out" / "by_length.csv")
    assert set(lt["case"]) == {"foo", "carleson"} and (lt["length_bin"] == "4-7").all()
    res = json.loads((tmp_path / "out" / "ai_cases.json").read_text())
    assert res["rho_wp"]["foo"]["premise"]["subsampled"] is True
    assert (tmp_path / "fig" / "ai_vs_human.pdf").exists()
    # the fixture's step 0 is never a container (its text is no superset of step 1's), so nothing is dropped
    assert set(tab["extraction"]) == {"exact", "exact_denested", "source_proxy"}


def test_containers_marks_nested_parents():
    st = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"], "tactic": ["have h : P := by simp [foo]", "simp [foo]",
                                                                 "simp", "simp", "simp"]})
    assert ai_cases.containers(st).tolist() == [True, False, False, False, False]


def test_export_steps_keeps_states_and_drops_short(tmp_path):
    d, _ = _case(tmp_path)
    assert ai_cases.main(["steps", "--case", str(d), "--out", str(tmp_path / "s.parquet"), "--min-steps", "7"]) == 0
    assert len(pd.read_parquet(tmp_path / "s.parquet")) == 0
    st = ai_cases.export_steps(d, tmp_path / "s.parquet")
    assert len(st) == 240 and st["state_before"].str.contains("⊢").all() and list(st.columns)[:2] == ["proof_id", "step"]


def test_parquet_layout_and_exact_human_group_test(tmp_path):
    """A `case_study.convert` folder (parquet) reads like the CSV export, and an exact human case switches the
    group test to like-for-like."""
    d, cfgp = _case(tmp_path)
    hd, hcfg = _case(tmp_path / "h", name="carleson", seed=1)
    pq = tmp_path / "carleson_pq"
    pq.mkdir()
    full = pd.read_csv(hd / "steps_full-001.csv", dtype={"true_area": object})
    full.to_parquet(pq / "steps.parquet", index=False)
    fl = pd.read_csv(hd / "free_labels.csv", dtype=str, keep_default_na=False)
    fl["step"] = fl["step"].astype(int)
    fl.replace("", None).to_parquet(pq / "free_labels.parquet", index=False)
    pr = pd.read_csv(hd / "premises.csv", dtype=str, keep_default_na=False)
    pr["step"] = pr["step"].astype(int)
    pr["premise_paths"] = pr["premise_paths"].map(lambda s: [x for x in s.split(";") if x])
    pr.to_parquet(pq / "premises.parquet", index=False)
    cfg = ai_cases.case_config(hd, hcfg)
    a, ca = ai_cases.read_labels(hd, cfg)
    b, cb = ai_cases.read_labels(pq, cfg)
    assert ca == cb == {"premise": 0.0, "premise_own": 0.0}
    assert (a["premise"].to_numpy() == b["premise"].to_numpy()).all()
    assert len(ai_cases.read_states(pq)) == 240
    groups = tmp_path / "groups.yaml"
    groups.write_text("groups:\n  ai: [foo]\n  human: [carleson]\nmin_proofs: 5\n")
    human = tmp_path / "human"
    human.mkdir()
    (human / "summary.json").write_text("{}")
    args = SimpleNamespace(case=[f"{d}={cfgp}", f"{pq}={hcfg}"], human=str(human), work=str(tmp_path / "work"),
                           out=str(tmp_path / "out"), proxy_proofs=None, groups=str(groups), map=None, n_perm=20,
                           n_boot=50, seed=0, rho=False, rho_boot=20, rho_max_proofs=None, rho_ref=None, denest=False,
                           figure=str(tmp_path / "fig"), check=None)
    assert ai_cases.run(args) == 0
    res = json.loads((tmp_path / "out" / "ai_cases.json").read_text())
    assert res["group_test"]["exact"]["basis"] == "exact"
    assert res["group_test"]["exact"]["human_projects"] == ["carleson"]


def test_rho_wp_no_labelled_steps_is_none():
    """A label set the judge never saw (RH under a NIM run): nothing to match, no vectoriser crash."""
    import pandas as pd

    from markov_lean import ai_cases as AC

    st = pd.DataFrame({"proof_id": ["a", "a", "b", "b"], "step": [0, 1, 0, 1],
                       "state_before": ["x", "y", "z", "w"]})
    assert AC.rho_wp(st, pd.Series([""] * 4), n_boot=10) is None


def test_judge_sample_is_the_nim_sample_per_case(tmp_path):
    from markov_lean import judge as J, ollama_judge as oj
    from markov_lean.case_study import skip_flagged
    st = pd.concat([ai_cases.export_steps(_case(tmp_path, n, n_proofs=60, seed=i)[0], tmp_path / f"{n}.parquet")
                    for i, n in enumerate(("navier_stokes", "euler"))], ignore_index=True)
    got = ai_cases.judge_sample(st, tmp_path / "cases", n_steps=200, seed=0)
    assert set(got) == {"navier_stokes", "euler"}
    cfg = J.load_config(J.DEFAULT_CONFIG)
    kept, _ = skip_flagged(st, False)
    want = {p.proof_id for p in oj.plan_sample(kept.assign(proof_id=kept["proof_id"].astype(str)), cfg, None,
                                               "source", 200, 0)}
    have = set()
    for n in got:
        t = pd.read_parquet(tmp_path / "cases" / n / "judge_sample" / "steps.parquet")
        assert set(t["source"]) == {n}
        have |= set(t["proof_id"].astype(str))
    assert have == want
