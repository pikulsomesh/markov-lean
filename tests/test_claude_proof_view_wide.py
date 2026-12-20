"""The proof-view wide design draws n proofs at random from those outside the excluded set."""
from types import SimpleNamespace

from markov_lean import claude_one_goal as cog


def test_rest_random_excludes_and_is_seeded():
    proofs = [SimpleNamespace(proof_id=f"p{i}") for i in range(50)]
    done = {f"p{i}" for i in range(10)}
    a = cog.rest_random(proofs, done, 20, 0)
    b = cog.rest_random(list(reversed(proofs)), done, 20, 0)
    assert len(a) == 20 and not {p.proof_id for p in a} & done
    assert [p.proof_id for p in a] == [p.proof_id for p in b]  # input order does not matter
    assert len(cog.rest_random(proofs, done, 100, 0)) == 40


def test_design_is_capped_and_registered():
    d = cog.DESIGNS["proof_view_wide"]
    assert d["max_usd"] <= 18.0 and d["n_rest"] == 2000 and d["views"] == (cog.PROOF_VIEW,)
    assert cog.judge_name("claude-haiku-5-5", cog.PROOF_VIEW) == "claude-haiku-5-5#proof_view"
