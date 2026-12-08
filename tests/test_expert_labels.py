"""Tests for the expert labelling tool: the committed sample, the label file and the local page's server."""
from __future__ import annotations

import json
import threading
import urllib.request
from pathlib import Path

import pandas as pd
import pytest

from markov_lean import expert_labels as E

ROOT = Path(__file__).resolve().parents[1]
DESIGN = ROOT / "data" / "expert"


def test_committed_sample_is_consistent():
    d = json.loads((DESIGN / "design.json").read_text())
    units = pd.read_csv(DESIGN / "design.csv")
    items = json.loads((DESIGN / "items.json").read_text())["items"]
    assert len(units) == d["n_units"] == sum(s["n"] for s in d["strata"].values())
    ids = {it["item"] for it in items}
    assert set(units["item_i"]) | set(units["item_j"]) == ids
    # the expert sees no judge label
    assert not any(k in it for it in items for k in ("msc", "consensus", "haiku", "sonnet", "area"))
    for it in items:
        assert len(it["goal"]) <= E.MAX_CHARS + 40 and len(it["tactic"]) <= 440
    # probabilities: uniform in the adjacent strata, proper in every stratum
    for h, g in units.groupby("stratum"):
        assert (g["p"] > 0).all() and (g["p"] <= 1).all()
        if h.startswith("A"):
            assert g["p"].nunique() == 1 and abs(g["p"].iloc[0] * d["strata"][h]["N"] - 1) < 1e-9
    pop = json.loads((DESIGN / "population.json").read_text())
    t = pop["totals"]
    assert abs(t["num_all3"] / t["den_all3"] - pop["judge_rho_wp_all3"]) < 1e-9
    by = pd.read_parquet(DESIGN / "population_by_proof.parquet")
    assert abs(by["sw"].sum() - t["sw"]) < 1e-6


def test_norm_code_and_clean_row():
    assert E.norm_code("5") == "05" and E.norm_code(None) is None and E.norm_code("") is None
    items = {"e001": {"proof_id": "p", "step": 3}}
    r = E.clean_row({"item": "e001", "msc": "11", "unsure": True, "seconds": 12.34}, items)
    assert (r["msc"], r["unsure"], r["skip"], r["step"]) == ("11", 1, 0, 3)
    assert E.clean_row({"item": "e001", "skip": True}, items)["msc"] == ""
    with pytest.raises(ValueError):
        E.clean_row({"item": "e001", "msc": "99x"}, items)
    with pytest.raises(ValueError):
        E.clean_row({"item": "nope", "msc": "11"}, items)


def test_server_round_trip(tmp_path):
    items = tmp_path / "items.json"
    items.write_text(json.dumps({"items": [
        {"item": "e001", "proof_id": "p", "step": 1, "theorem": "T", "statement": "S", "tactic": "simp", "goal": "⊢ a"},
        {"item": "e002", "proof_id": "p", "step": 9, "theorem": "T", "statement": "S", "tactic": "ring", "goal": "⊢ b"}]}))
    labels = tmp_path / "labels.csv"
    import socketserver
    from http.server import BaseHTTPRequestHandler  # noqa: F401  (the handler subclasses it)

    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), E.make_handler(items, labels))
    port = srv.server_address[1]
    th = threading.Thread(target=srv.serve_forever, daemon=True)
    th.start()
    try:
        base = f"http://127.0.0.1:{port}"
        page = urllib.request.urlopen(base + "/").read().decode()
        assert "<html" in page.lower()
        got = json.loads(urllib.request.urlopen(base + "/api/items").read())
        assert [i["item"] for i in got["items"]] == ["e001", "e002"]

        def post(body):
            req = urllib.request.Request(base + "/api/label", data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "Origin": base})
            return json.loads(urllib.request.urlopen(req).read())

        post({"item": "e002", "msc": "54", "seconds": 5})
        post({"item": "e001", "msc": "11", "unsure": 1})
        post({"item": "e002", "msc": "55"})  # changed answer replaces the old one
        df = pd.read_csv(labels, dtype=str)
        assert df["item"].tolist() == ["e001", "e002"] and df["msc"].tolist() == ["11", "55"]
        assert "2/2" in E.status(items, labels).replace(" of ", "/")
    finally:
        srv.shutdown()
