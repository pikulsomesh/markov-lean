"""Nested-parent flag shared by every consumer of exact case steps, the judges skipping flagged parents,
and the NIM judge on the AI-vs-human exact cases (scripts/nim_cases.sh). Fake endpoint: no key, no network."""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pandas as pd
import pytest

from markov_lean import ai_cases, case_study as cs, judge
from markov_lean import nim_judge as nj
from test_ai_cases import _case
from test_nim_judge import MODEL, FakeNim, completion

ROOT = Path(__file__).resolve().parents[1]
PFR_FIX = Path(__file__).parent / "fixtures" / "pfr"


def _steps(n_proofs=6, L=5, nested=True):
    """Proofs whose step 0 is a nested parent (``have ... := by <step 1>``) when ``nested``."""
    rows = []
    for p in range(n_proofs):
        for s in range(L):
            t = f"simp [x{s}]"
            if nested and s == 0:
                t = "have hPARENT : P := by simp [x1]"
            rows.append({"proof_id": f"c:t{p}", "step": s, "source": "c" if p % 2 else "d", "split": "c",
                         "theorem": f"t{p}", "file_path": "C/A.lean", "tactic": t,
                         "state_before": f"⊢ goal {p} {s}", "state_after": "", "true_area": None})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- the shared flag


def test_nested_parents_is_the_old_heuristic_and_order_safe():
    st = pd.DataFrame({"proof_id": ["a"] * 4 + ["b"], "step": [0, 1, 2, 3, 0],
                       "tactic": ["have h : P := by simp [foo]", "simp [foo]", "simp", "simp", "simp"]})
    assert cs.nested_parents(st).tolist() == [True, False, False, False, False]
    assert ai_cases.containers(st).tolist() == cs.nested_parents(st).tolist()
    shuffled = st.iloc[[3, 1, 4, 0, 2]]
    assert cs.nested_parents(shuffled).tolist() == [False, False, False, True, False]
    # text inside a block the parent does not open is no nesting; the last step of a proof never is
    assert not cs.nested_parents(pd.DataFrame({"proof_id": ["a", "a"], "step": [0, 1],
                                               "tactic": ["rw [foo] at hfoo", "foo"]})).any()
    f = cs.with_nested_flag(_steps())
    assert len(f) == 30 and f[cs.NESTED].sum() == 6
    d = cs.denest(f)
    assert len(d) == 24 and not d[cs.NESTED].any() and not d["tactic"].str.contains("PARENT").any()
    assert len(cs.denest(_steps())) == 24   # computes the flag when the column is missing


def test_skip_flagged_leaves_unflagged_tables_alone():
    plain = _steps()
    same, n = cs.skip_flagged(plain)
    assert same is plain and n == 0            # no column: nothing guessed, nothing dropped
    flagged = cs.with_nested_flag(plain)
    kept, n = cs.skip_flagged(flagged)
    assert n == 6 and len(kept) == 24
    back, n = cs.skip_flagged(flagged, keep_nested=True)
    assert back is flagged and n == 0


def test_convert_writes_the_flag_and_its_share(tmp_path):
    s = cs.convert(ROOT / "configs" / "cases" / "pfr.yaml", PFR_FIX, tmp_path)
    st = pd.read_parquet(tmp_path / "steps.parquet")
    assert cs.NESTED in st.columns and len(st) == s["steps"]       # every row kept
    assert s["nested_parent_share"] == pytest.approx(st[cs.NESTED].mean())
    assert json.loads((tmp_path / "summary.json").read_text())["nested_parent_share"] == s["nested_parent_share"]


def test_export_steps_flags_parquet_and_csv_cases(tmp_path):
    d, _ = _case(tmp_path)
    st = ai_cases.export_steps(d, tmp_path / "a.parquet")
    assert cs.NESTED in st.columns and not st[cs.NESTED].any()
    pq = tmp_path / "pq"
    pq.mkdir()
    _steps().to_parquet(pq / "steps.parquet")
    (pq / "free_labels.parquet").write_bytes(b"")   # marks a case_study convert folder
    both = ai_cases.export_steps([d, pq], tmp_path / "b.parquet")
    assert len(both) == 240 + 30 and both[cs.NESTED].sum() == 6
    assert ai_cases.main(["steps", "--case", str(d), "--case", str(pq), "--out", str(tmp_path / "c.parquet")]) == 0


# --------------------------------------------------------------------------- the judges skip flagged parents


def _label(steps_path, out, *extra, client=None):
    c = client or FakeNim()
    rc = nj.main(["label", "--steps", str(steps_path), "--model", MODEL, "--sample-steps", "1000",
                  "--stratify-by", "source", "--workers", "2", "--out", str(out), *extra],
                 client_factory=lambda: c, sleep=lambda _: None, echo=lambda _: None)
    return rc, c


def test_nim_label_skips_parents_and_unflagged_data_is_unchanged(tmp_path):
    flagged = cs.with_nested_flag(_steps())
    flagged.to_parquet(tmp_path / "flagged.parquet")
    _steps().to_parquet(tmp_path / "plain.parquet")
    rc, c = _label(tmp_path / "flagged.parquet", tmp_path / "skip")
    assert rc == 0 and len(c.bodies) == 6
    assert not any("PARENT" in json.dumps(b) for b in c.bodies)
    lab = pd.read_parquet(tmp_path / "skip" / "labels.parquet")
    assert set(lab.loc[lab["step"] >= 0, "step"]) == {1, 2, 3, 4}
    # without the column (LeanDojo, older case tables) and with --keep-nested: the same requests as before
    _, plain = _label(tmp_path / "plain.parquet", tmp_path / "plain")
    _, keep = _label(tmp_path / "flagged.parquet", tmp_path / "keep", "--keep-nested")
    # two workers answer in either order, so compare the requests as a set
    assert sorted(json.dumps(b["messages"]) for b in plain.bodies) == sorted(json.dumps(b["messages"]) for b in keep.bodies)
    assert sum("PARENT" in json.dumps(b) for b in plain.bodies) == 6


def test_claude_judge_estimate_and_submit_skip_parents(tmp_path, capsys):
    flagged = cs.with_nested_flag(_steps())
    flagged.to_parquet(tmp_path / "f.parquet")
    cfg = judge.load_config(judge.DEFAULT_CONFIG)
    args = SimpleNamespace(steps=str(tmp_path / "f.parquet"), known=None, sample=None, seed=0, keep_nested=False)
    proofs = judge._load_proofs(args, cfg)
    assert sum(len(p.steps) for p in proofs) == 24 and "skipping 6" in capsys.readouterr().err
    args.keep_nested = True
    assert sum(len(p.steps) for p in judge._load_proofs(args, cfg)) == 30
    assert judge.main(["estimate", "--steps", str(tmp_path / "f.parquet")]) == 0


def test_estimate_and_status_need_no_client(tmp_path):
    cs.with_nested_flag(_steps(n_proofs=40)).to_parquet(tmp_path / "s.parquet")

    def boom():
        raise AssertionError("estimate must not build a client")

    out = []
    assert nj.main(["estimate", "--steps", str(tmp_path / "s.parquet"), "--sample-steps", "40", "--stratify-by",
                    "source", "--rpm", "35", "--json"], client_factory=boom, echo=out.append) == 0
    e = json.loads(out[-1])
    assert e["requests"] == e["proofs"] == 10 and e["shown_steps"] == 40 and e["cost_usd"] == 0.0
    assert e["minutes_at_rpm"] == pytest.approx(10 / 35, abs=0.05) and e["minutes_at_40"] == pytest.approx(0.25, abs=0.05)
    assert set(e["by_source"]) == {"c", "d"}
    assert nj.main(["status", "--out", str(tmp_path / "none"), "--check"], echo=out.append) == 1
    _label(tmp_path / "s.parquet", tmp_path / "lab")
    assert nj.main(["status", "--out", str(tmp_path / "lab"), "--check"], echo=out.append) == 0
    assert "answered" in out[-1]


# --------------------------------------------------------------------------- AI vs human with judge labels


def _nest(folder: Path):
    """Make step 0 of every proof of a CSV case a nested parent of step 1."""
    for f in [folder / "steps_compact.csv", *sorted(folder.glob("steps_full-*.csv"))]:
        d = pd.read_csv(f, dtype=str, keep_default_na=False)
        d.loc[d["step"] == "0", "tactic"] = "have h : P := by simp [x1]"
        d.to_csv(f, index=False)


def _sticky(body):
    user = body["messages"][-1]["content"]
    steps = [int(s) for s in re.findall(r"^\[step (\d+)\]", user, flags=re.M)]
    pid = sum(map(ord, user[:200]))
    codes = [("11" if ((s + pid) // 2) % 2 else "46") for s in steps]
    return 200, completion(json.dumps({"steps": [{"step": s, "msc": c, "confidence": 0.8}
                                                 for s, c in zip(steps, codes)],
                                       "proof_msc": codes[0] if codes else "11", "proof_confidence": 0.9}))


def test_ai_vs_human_run_with_nim_labels_on_both_sides(tmp_path):
    d, cfgp = _case(tmp_path, name="foo")
    _nest(d)
    hd, hcfg = _case(tmp_path / "h", name="carleson", seed=1)
    ai_steps = ai_cases.export_steps(d, tmp_path / "ai.parquet")
    hu_steps = ai_cases.export_steps(hd, tmp_path / "human.parquet")
    assert ai_steps[cs.NESTED].sum() == 40 and not hu_steps[cs.NESTED].any()
    for side in ("ai", "human"):
        c = FakeNim()
        c.script = [_sticky] * 1000
        rc, c = _label(tmp_path / f"{side}.parquet", tmp_path / "nim" / side, client=c)
        assert rc == 0
        assert not any("have h : P" in json.dumps(b) for b in c.bodies)
    groups = tmp_path / "groups.yaml"
    groups.write_text("groups:\n  ai: [foo]\n  human: [carleson]\nmin_proofs: 5\n")
    args = SimpleNamespace(case=[f"{d}={cfgp}", f"{hd}={hcfg}"], human=None, work=str(tmp_path / "work"),
                           out=str(tmp_path / "out"), proxy_proofs=None, groups=str(groups), map=None, n_perm=20,
                           n_boot=50, seed=0, rho=True, rho_boot=20, rho_max_proofs=None, rho_ref=None, denest=True,
                           figure=None, check=None,
                           judge=[str(tmp_path / "nim" / "ai" / "labels.parquet"),
                                  str(tmp_path / "nim" / "human" / "labels.parquet")], judge_name=None)
    assert ai_cases.run(args) == 0
    res = json.loads((tmp_path / "out" / "ai_cases.json").read_text())
    assert res["judge"] == nj.judge_name(MODEL)
    assert res["exact_pooled_switches"]["foo"]["judge_labelled_nested_parents"] == 0
    assert res["exact_pooled_switches"]["foo"]["nested_parent_share"] == pytest.approx(1 / 6)
    jt = res["group_test"]["exact_denested:judge"]
    assert jt["basis"] == "exact" and jt["labels"] == "judge"
    assert jt["ai_projects"] == ["foo"] and jt["human_projects"] == ["carleson"]
    tab = pd.read_csv(tmp_path / "out" / "comparison.csv")
    j = tab[tab["labels"] == "judge"]
    assert set(j["case"]) == {"foo", "carleson"} and set(j["extraction"]) == {"exact", "exact_denested"}
    assert np.isfinite(j["switch_ratio_shuffle"]).all()
    assert "judge" in res["rho_wp"]["foo~exact_denested"]
    rep = (tmp_path / "out" / "REPORT.md").read_text()
    assert "AI - human on judge labels" in rep and "exact, no nesting" in rep and "Carleson" in rep


def test_run_without_judge_or_proxy_is_as_before(tmp_path):
    d, cfgp = _case(tmp_path)
    groups = tmp_path / "groups.yaml"
    groups.write_text("groups:\n  ai: [foo]\n  human: [carleson]\nmin_proofs: 5\n")
    args = SimpleNamespace(case=[f"{d}={cfgp}"], human=str(tmp_path / "missing"), work=str(tmp_path / "w"),
                           out=str(tmp_path / "o"), proxy_proofs=None, groups=str(groups), map=None, n_perm=20,
                           n_boot=50, seed=0, rho=False, rho_boot=20, rho_max_proofs=None, rho_ref=None,
                           denest=False, figure=None, check=None)
    assert ai_cases.run(args) == 0
    tab = pd.read_csv(tmp_path / "o" / "comparison.csv")
    assert set(tab["labels"]) == {"premise", "premise_own"} and not (tmp_path / "o" / "REPORT.md").exists()


# --------------------------------------------------------------------------- the Thursday wrapper


def _env(tmp_path, **extra):
    env = {k: v for k, v in os.environ.items() if k not in ("NVIDIA_API_KEY", "ANTHROPIC_API_KEY")}
    env.update(PY=str(Path(os.sys.executable)),
               PYTHONPATH=os.pathsep.join([str(ROOT / "src"), os.environ.get("PYTHONPATH", "")]), **extra)
    return env


def test_wrapper_refuses_without_key_and_follows_the_guard_pattern(tmp_path):
    sh = ROOT / "scripts/nim_cases.sh"
    assert subprocess.run(["bash", "-n", str(sh)]).returncode == 0
    text = sh.read_text()
    for mode in ("estimate", "submit", "collect", "report", "run", "--status"):
        assert mode in text
    for piece in ('-m markov_lean.mac_guard --hours "${HOURS:-72}"', '--resume-free-gb "${RESUME_FREE_GB:-3}"',
                  '${GUARD_LOCK+--lock "$GUARD_LOCK"}', '[ "${YIELD_TO_RUNNER:-1}" = 0 ] && echo --no-runner-yield',
                  '"${NOW:-0}" = 1'):
        assert piece in text and piece in (ROOT / "scripts/thursday.sh").read_text()
    assert "nim_cases" not in (ROOT / "configs/mac_queue.yaml").read_text()
    r = subprocess.run(["bash", str(sh), "submit"], env=_env(tmp_path, NIM_MODEL=MODEL), capture_output=True, text=True)
    assert r.returncode == 1 and "NVIDIA_API_KEY is not set" in r.stderr
    r = subprocess.run(["bash", str(sh), "submit"], env=_env(tmp_path, NVIDIA_API_KEY="nvapi-x"),
                       capture_output=True, text=True)
    assert r.returncode == 1 and "set NIM_MODEL" in r.stderr


def test_wrapper_estimate_runs_offline_and_skips_missing_human_cases(tmp_path):
    root = tmp_path / "cases"
    _case(root, name="navier_stokes")
    hd, _ = _case(tmp_path / "hsrc", name="carleson", seed=1)
    pq = root / "carleson"
    pq.mkdir(parents=True)
    ai_cases.case_steps(hd).drop(columns=cs.NESTED).to_parquet(pq / "steps.parquet")
    for f in ("free_labels.parquet", "premises.parquet"):
        (pq / f).write_bytes(b"")
    env = _env(tmp_path, CASES_ROOT=str(root), STEPS_DIR=str(tmp_path / "steps"), SAMPLE_STEPS="60",
               AI_CASES="navier_stokes euler", HUMAN_CASES="carleson pnt")
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh")], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "human case pnt" in r.stderr and "skipped" in r.stderr
    assert re.search(r"^ai: 10 requests", r.stdout, re.M) and re.search(r"^human: 10 requests", r.stdout, re.M)
    assert "at 35/min" in r.stdout and "at 40/min" in r.stdout and "cost $0" in r.stdout
    assert pd.read_parquet(tmp_path / "steps" / "human_steps.parquet")[cs.NESTED].notna().all()
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "--dry-run"],
                       env={**env, "NIM_MODEL": MODEL}, capture_output=True, text=True)
    assert r.returncode == 0 and "--denest --rho" in r.stdout and "--judge" in r.stdout


def test_wrapper_label_order_workers_and_timeout(tmp_path):
    steps = tmp_path / "steps"
    steps.mkdir()
    for f in ("ai_steps.parquet", "human_steps.parquet"):
        (steps / f).write_bytes(b"")
    log = tmp_path / "calls.log"
    stub = tmp_path / "py"
    stub.write_text(f'#!/bin/bash\nif [ "$2" = markov_lean.nim_judge ]; then echo "$*" >> {log}; exit 0; fi\n'
                    f'exec {os.sys.executable} "$@"\n')
    stub.chmod(0o755)
    env = _env(tmp_path, NIM_MODEL=MODEL, NVIDIA_API_KEY="nvapi-x", STEPS_DIR=str(steps),
               OUT=str(tmp_path / "out"), SIDES="human ai", WORKERS="32", TIMEOUT="120")
    env["PY"] = str(stub)
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "--label"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    calls = [c for c in log.read_text().splitlines() if " label " in f" {c} "]
    assert len(calls) == 2 and "human_steps" in calls[0] and "ai_steps" in calls[1]
    assert all("--workers 32" in c and "--timeout 120" in c for c in calls)


# --------------------------------------------------------------------------- the mixed group (RH)


def test_mixed_case_gets_its_own_tests_and_leaves_ai_human_alone(tmp_path):
    d, cfgp = _case(tmp_path, name="foo")
    hd, hcfg = _case(tmp_path / "h", name="carleson", seed=1)
    md, mcfg = _case(tmp_path / "m", name="rh", seed=2)
    for side, folder in (("ai", d), ("human", hd), ("mixed", md)):
        ai_cases.export_steps(folder, tmp_path / f"{side}.parquet")
        c = FakeNim()
        c.script = [_sticky] * 1000
        rc, _ = _label(tmp_path / f"{side}.parquet", tmp_path / "nim" / side, client=c)
        assert rc == 0
    groups = tmp_path / "groups.yaml"
    groups.write_text("groups:\n  ai: [foo]\n  human: [carleson]\n  mixed: [rh]\nmin_proofs: 5\n")

    def go(cases, sides, out):
        args = SimpleNamespace(case=cases, human=None, work=str(tmp_path / f"w_{out}"), out=str(tmp_path / out),
                               proxy_proofs=None, groups=str(groups), map=None, n_perm=20, n_boot=50, seed=0,
                               rho=False, rho_boot=20, rho_max_proofs=None, rho_ref=None, denest=False, figure=None,
                               check=None, judge_name=None,
                               judge=[str(tmp_path / "nim" / s / "labels.parquet") for s in sides])
        assert ai_cases.run(args) == 0
        return json.loads((tmp_path / out / "ai_cases.json").read_text())

    base = go([f"{d}={cfgp}", f"{hd}={hcfg}"], ["ai", "human"], "base")
    both = go([f"{d}={cfgp}", f"{hd}={hcfg}", f"{md}={mcfg}"], ["ai", "human", "mixed"], "mixed")
    assert not any("mixed_vs" in k for k in base["group_test"])
    # the venue's AI - human test is the same with or without the mixed case
    assert both["group_test"]["exact:judge"] == base["group_test"]["exact:judge"]
    for k, other in (("exact:judge:mixed_vs_human", "carleson"), ("exact:judge:mixed_vs_ai", "foo"),
                     ("exact:mixed_vs_human", "carleson")):
        g = both["group_test"][k]
        assert g["ai_projects"] == ["rh"] and g["human_projects"] == [other] and g["comparison"].startswith("mixed - ")
    tab = pd.read_csv(tmp_path / "mixed" / "comparison.csv")
    r = tab[(tab["case"] == "rh") & (tab["labels"] == "judge")]
    assert len(r) == 1 and r["authorship"].item() == "mixed" and np.isfinite(r["switch_ratio_shuffle"]).all()
    rep = (tmp_path / "mixed" / "REPORT.md").read_text()
    assert "Mixed authorship (RH) against human and AI" in rep and "mixed - human ratio difference" in rep


def test_wrapper_mixed_modes_use_their_own_files(tmp_path):
    root = tmp_path / "cases"
    _case(root, name="navier_stokes")
    _case(root, name="rh", seed=2)
    steps = tmp_path / "steps"
    env = _env(tmp_path, CASES_ROOT=str(root), STEPS_DIR=str(steps), SAMPLE_STEPS="60", HUMAN_CASES="carleson")
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "mixed-estimate"], env=env,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert re.search(r"^mixed: 10 requests", r.stdout, re.M)
    assert (steps / "mixed_steps.parquet").exists() and not (steps / "ai_steps.parquet").exists()
    out = tmp_path / "out"
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "--dry-run-mixed"],
                       env={**env, "NIM_MODEL": MODEL, "OUT": str(out)}, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert f"--work {out}/work_mixed --out {out}/analysis_mixed" in r.stdout
    assert f"{root}/rh/csv" in r.stdout and f"{out}/mixed/labels.parquet" in r.stdout
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "--dry-run"],
                       env={**env, "NIM_MODEL": MODEL, "OUT": str(out)}, capture_output=True, text=True)
    assert f"{root}/rh/csv" not in r.stdout and f"{out}/mixed/labels" not in r.stdout and "analysis_mixed" not in r.stdout
    assert f"--out {out}/analysis " in r.stdout
    # the mixed report refuses before the model's AI and human labels are in
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "mixed-report"],
                       env={**env, "NIM_MODEL": MODEL, "OUT": str(out), "NOW": "1"}, capture_output=True, text=True)
    assert r.returncode == 1 and "needs this model's AI and human case labels" in r.stderr
    # labelling: only the mixed sample, PASSES passes until every proof is answered
    log = tmp_path / "calls.log"
    stub = tmp_path / "py"
    stub.write_text(f'#!/bin/bash\nif [ "$2" = markov_lean.nim_judge ] && [ "$3" != estimate ]; then '
                    f'echo "$*" >> {log}; exit 1; fi\nexec {os.sys.executable} "$@"\n')
    stub.chmod(0o755)
    r = subprocess.run(["bash", str(ROOT / "scripts/nim_cases.sh"), "mixed"],
                       env={**env, "PY": str(stub), "NIM_MODEL": MODEL, "NVIDIA_API_KEY": "nvapi-x", "OUT": str(out),
                            "NOW": "1", "PASSES": "2"}, capture_output=True, text=True)
    calls = log.read_text().splitlines()
    labels = [c for c in calls if " label " in f" {c} "]
    assert len(labels) == 2 and all("mixed_steps" in c and f"{out}/mixed" in c for c in labels)
    assert "some proofs still have no final answer" in r.stdout
    assert r.returncode == 1 and "needs this model's AI and human case labels" in r.stderr
