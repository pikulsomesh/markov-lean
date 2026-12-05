"""scripts/nim_new_judges.sh: stage order and state, without a key or the network (--dry-run, --status)."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "nim_new_judges.sh"


def _run(tmp_path, *args, **env):
    e = {**os.environ, "PY": sys.executable, "STATE_DIR": str(tmp_path / "state"), **env}
    e.pop("NVIDIA_API_KEY", None)
    return subprocess.run(["bash", str(SCRIPT), *args], cwd=ROOT, env=e, capture_output=True, text=True, timeout=120)


def test_dry_run_order(tmp_path):
    r = _run(tmp_path, "--dry-run", MODELS="z-ai/glm-5.3-flash minimaxai/minimax-m3.1-flash")
    assert r.returncode == 0, r.stderr
    out = r.stdout
    seq = ["nim_judge check --model z-ai/glm-5.3-flash", "--out results/gold/nim/z-ai/glm-5.3-flash",
           "three_judges --gate z-ai/glm-5.3-flash", "three_judges --gate minimaxai/minimax-m3.1-flash",
           "--run results/pilot3 --model z-ai/glm-5.3-flash --out results/pilot3/judge/nim/z-ai_glm-5.3-flash --sample-steps 2000",
           "NIM_MODEL=z-ai/glm-5.3-flash NOW=1 RPM=35 WORKERS=8 bash scripts/nim_cases.sh submit",
           "nim_cases.sh report", "thursday.sh --analyse", "nim_context_control.sh submit"]
    pos = [out.index(s) for s in seq]
    assert pos == sorted(pos)            # every gold gate before any long run; analyses after each model
    assert "-u NVIDIA_API_KEY" in out    # the analyses run without the key


def test_gate_state_skips_failed_model(tmp_path):
    d = tmp_path / "state" / "z-ai_glm-5.3-flash"
    d.mkdir(parents=True)
    for f in ("check.ok", "gold.done"):
        (d / f).write_text("x")
    (d / "gate.fail").write_text("gate z-ai/glm-5.3-flash: gold 70.0% vs best Claude 83.0%: fails")
    r = _run(tmp_path, "--dry-run", MODELS="z-ai/glm-5.3-flash", CONTEXT="0")
    assert "--model z-ai/glm-5.3-flash --out results/pilot3" not in r.stdout and "passed the gold gate: none" in r.stdout
    s = _run(tmp_path, "--status", MODELS="z-ai/glm-5.3-flash")
    assert "gate.fail" in s.stdout and "fails" in s.stdout


def test_needs_key(tmp_path):
    r = _run(tmp_path, MODELS="z-ai/glm-5.3-flash")
    assert r.returncode == 1 and "NVIDIA_API_KEY" in r.stderr


def test_gold_only_models_wait(tmp_path):
    r = _run(tmp_path, "--dry-run", MODELS="z-ai/glm-5.3-flash mistralai/mistral-large-4-1t-a52b")
    assert "three_judges --gate mistralai/mistral-large-4-1t-a52b" in r.stdout
    assert "--model mistralai/mistral-large-4-1t-a52b --out results/pilot3" not in r.stdout
    r = _run(tmp_path, "--dry-run", MODELS="mistralai/mistral-large-4-1t-a52b", GOLD_ONLY="")
    assert "--model mistralai/mistral-large-4-1t-a52b --out results/pilot3" in r.stdout


def _stub_py(tmp_path, pilot_ok: bool, cases_done: bool = False):
    """A PY that logs every nim_judge call and answers `status` (pilot unfinished unless pilot_ok), and runs
    the real Python for anything else (the slug helper)."""
    log = tmp_path / "calls.log"
    stub = tmp_path / "py"
    stub.write_text(f"""#!/usr/bin/env bash
if [ "$2" = markov_lean.nim_judge ]; then
  echo "$*" >> {log}
  if [ "$3" = status ]; then case "$5" in *pilot3*) {"exit 0" if pilot_ok else "exit 1"} ;; *ai_vs_human_nim*) {"exit 0" if cases_done else "exit 1"} ;; *) exit 0 ;; esac; fi
  exit 0
fi
if [ "$2" = markov_lean.three_judges ]; then echo "gate $4: passes"; exit 0; fi
exec {sys.executable} "$@"
""")
    stub.chmod(0o755)
    return stub, log


def test_pilot_status_reads_the_slug_folder_and_cases_still_run(tmp_path):
    stub, log = _stub_py(tmp_path, pilot_ok=False)
    fake = tmp_path / "bin"
    fake.mkdir()
    # nim_cases.sh / nim_context_control.sh / thursday.sh are run as `bash scripts/...`: log them instead
    (fake / "bash").write_text(f"""#!/bin/bash
case "$1" in scripts/*) echo "bash $*" >> {tmp_path / "calls.log"}; exit 0 ;; esac
exec /bin/bash "$@"
""")
    (fake / "bash").chmod(0o755)
    r = _run(tmp_path, "--stages", PY=str(stub), MODELS="z-ai/glm-5.3-flash", PASSES="2", GOLD_ONLY="",
             PATH=f"{fake}:{os.environ['PATH']}")
    assert r.returncode == 0, r.stderr + r.stdout
    calls = (tmp_path / "calls.log").read_text()
    assert "status --out results/pilot3/judge/nim/z-ai_glm-5.3-flash --check" in calls
    assert "results/pilot3/judge/nim/z-ai/glm-5.3-flash" not in calls
    assert calls.count("label --run results/pilot3") == 2          # PASSES passes, then on to the cases
    assert "nim_cases.sh submit" in calls and "nim_cases.sh report" in calls
    assert calls.index("nim_cases.sh report") < calls.index("nim_context_control.sh submit")
    st = tmp_path / "state" / "z-ai_glm-5.3-flash"
    assert (st / "cases.done").exists() and not (st / "pilot.done").exists()


def test_context_waits_for_case_labels(tmp_path):
    stub, log = _stub_py(tmp_path, pilot_ok=True)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "bash").write_text(f"""#!/bin/bash
case "$*" in *"nim_cases.sh submit"*) echo "bash $*" >> {tmp_path / "calls.log"}; exit 1 ;; scripts/*) echo "bash $*" >> {tmp_path / "calls.log"}; exit 0 ;; esac
exec /bin/bash "$@"
""")
    (fake / "bash").chmod(0o755)
    _run(tmp_path, "--stages", PY=str(stub), MODELS="z-ai/glm-5.3-flash", GOLD_ONLY="",
         PATH=f"{fake}:{os.environ['PATH']}")
    calls = (tmp_path / "calls.log").read_text()
    assert "nim_cases.sh submit" in calls and "nim_context_control.sh" not in calls


def test_slug_matches_python():
    from markov_lean.nim_judge import slug
    for m in ("z-ai/glm-5.3-flash", "stepfun-ai/step-5-preview", "a//b c", "/x/"):
        r = subprocess.run(["bash", "-c", f'source <(sed -n "/^slug()/p" {SCRIPT}); slug "$1"', "_", m],
                           capture_output=True, text=True)
        assert r.stdout.strip() == slug(m)


def test_cases_labelled_by_hand_are_not_redone(tmp_path):
    stub, log = _stub_py(tmp_path, pilot_ok=True, cases_done=True)
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "bash").write_text(f"""#!/bin/bash
case "$1" in scripts/*) echo "bash $*" >> {tmp_path / "calls.log"}; exit 0 ;; esac
exec /bin/bash "$@"
""")
    (fake / "bash").chmod(0o755)
    r = _run(tmp_path, "--stages", PY=str(stub), MODELS="z-ai/glm-5.3-flash", GOLD_ONLY="", CONTEXT="0",
             PATH=f"{fake}:{os.environ['PATH']}")
    assert r.returncode == 0, r.stderr + r.stdout
    calls = (tmp_path / "calls.log").read_text()
    assert "nim_cases.sh submit" not in calls and "nim_cases.sh report" in calls
    assert "labelled by hand" in r.stdout
