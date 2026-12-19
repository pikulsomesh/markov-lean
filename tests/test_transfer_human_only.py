"""transfer_human_only scores the human-written repositories against leave-one-out matrices from those alone."""
import numpy as np
import pandas as pd

from markov_lean import transfer as tf
from markov_lean import transfer_human_only as tho


class _Corpus:
    def __init__(self, seqs):
        self.seqs = seqs
        self.ntac = np.array([10] * len(seqs))

    def filter(self, mask):
        return _Corpus([s for s, m in zip(self.seqs, mask) if m])


def test_only_human_projects_enter(monkeypatch, tmp_path):
    corp = {("mathlib", "Claude consensus"): _Corpus([["26", "28", "26"]])}
    for p in tf.HUMAN + tf.AI:
        corp[(p, "Claude consensus")] = _Corpus([["26", "11", "26"]])
    monkeypatch.setattr(tf, "corpora", lambda *a: corp)
    seen = []

    class _T:
        def __init__(self, mseqs, proj, groups, areas):
            seen.append((sorted(proj), groups))

        def run(self, alpha, n_boot, seed):
            units = list(seen[-1][1]["human"]) + ["human"]
            d = pd.DataFrame({"unit": units, "task": "switch", "baseline": "lopo", "metric": "logloss",
                              "est": -0.1, "lo": -0.2, "hi": 0.0})
            return pd.DataFrame(), d

    monkeypatch.setattr(tf, "Transfer", _T)
    tho.run("m", "s", "c", "n", str(tmp_path), n_boot=1)
    assert seen and all(projs == sorted(tf.HUMAN) for projs, _ in seen)
    assert all(g == {"human": list(tf.HUMAN)} for _, g in seen)
    assert "human" in (tmp_path / "REPORT.md").read_text()
