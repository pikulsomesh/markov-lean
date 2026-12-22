"""Expert step labels: the sample, the labelling page and its local server.

    python -m markov_lean.expert_labels sample     # draw the design (cloud or Mac; writes data/expert/)
    python -m markov_lean.expert_labels serve      # the labelling page on http://127.0.0.1:8765 (Mac)
    python -m markov_lean.expert_labels status     # how many items are labelled
    python -m markov_lean.expert_labels sample-goal  # the goal-only second pass (data/expert/goal_only/)
    python -m markov_lean.expert_labels serve --goal # ... and its page; status --goal likewise
    python -m markov_lean.expert_labels sample-blind # the blinded third pass (data/expert/blind/): goal text only

Why pairs.  The paper's estimands are about pairs of labelled steps of one proof: the switch rate per
move (adjacent pairs) and the within-proof matched ratio ``rho_wp`` (adjacent pairs against far pairs,
lag 3-10, of the same proof in the same goal-similarity cell; ``confound.py``).  So the sampling unit is
a pair, and the expert labels both of its steps.  Pairs are drawn from the population the headline uses:
the consensus-labelled steps of the pilot proofs (Haiku and Sonnet give the same area).

Design (seed 0, stated in ``design.json``):

* ``A1`` / ``A0``: adjacent pairs (lag 1) where the consensus labels switch / do not switch, drawn
  uniformly with replacement within the stratum.
* ``F1`` / ``F0``: far pairs (lag 3-10) that count in ``rho_wp`` (their proof x cell stratum also holds
  an adjacent pair) where the consensus switches / does not, drawn with replacement with probability
  proportional to a size measure ``z`` = half the pair's share of the all-three-measures denominator plus
  half its share of the cosine-cell denominator (``v`` = n_adjacent / n_far of its stratum), so both
  versions of ``rho_wp`` are estimable.

Switches are about 11% of moves, so ``A1`` and ``F1`` oversample them about four-fold.  Every quantity
is a ratio of population totals of pair-level variables; ``calibration.py`` estimates each total by the
difference (prediction-powered) estimator: the judges' total over the whole population plus the
Hansen-Hurwitz estimate of (expert - judge) from the sample.  Weights and selection probabilities are in
``design.csv``; the population totals of the judges' variables, overall and per proof (for the proof
bootstrap), are in ``population.json`` and ``population_by_proof.parquet``.

What the expert sees, per step: the theorem name, its statement (the proof's initial goal), the step's
tactic and the goal before it.  Not the file path, not the goal after the step (that is the next step's
goal) and not the neighbouring steps; the steps come in a random order with steps of one proof kept
apart.  The proof-level context is the same for adjacent and far pairs of a proof, so it cannot create a
lag gradient; it is also what the one-goal judge sees (``one_goal.py``, view ``statement``).  The judges'
labels are never in ``items.json``.

Labels go to ``data/expert/labels.csv`` (one row per item, rewritten on every answer) and to the page's
local storage as a backup.  Nothing leaves the machine; return them with ``scripts/push_branch.sh``.
"""
from __future__ import annotations

import argparse
import csv
import http.server
import json
import os
import random
import socketserver
import sys
import tempfile
import threading
import time
import webbrowser
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DIR = Path("data") / "expert"
GOAL_DIR = DEFAULT_DIR / "goal_only"   # the goal-only second pass (``sample-goal``)
GOAL_STRATA = ("A1", "F1")             # the pairs where the judges switch area
BLIND_DIR = DEFAULT_DIR / "blind"      # the blinded third pass (``sample-blind``)
BLIND_N = {"A1": 50, "A0": 50, "F1": 0, "F0": 0}  # adjacent pairs only: judge switches and judge stays
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
ASSET = Path(__file__).resolve().parent / "assets" / "expert_labeller.html"
STRATA = ("A1", "A0", "F1", "F0")
DEFAULT_N = {"A1": 24, "A0": 52, "F1": 24, "F0": 52}  # more where the variance is (judge stays)
MAX_CHARS = 1500            # judge.JudgeConfig.max_state_chars; tactics are cut at 400 as in judge.py
LABEL_FIELDS = ["item", "proof_id", "step", "msc", "unsure", "skip", "note", "seconds", "labelled_at"]
CELLS = {"all3": "all3", "head": "headline"}


# --------------------------------------------------------------------------- population


def _matched_weights(pr, cell: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Per pair: ``m`` (1 for an adjacent pair in a stratum that also holds far pairs) and ``v``
    (n_adjacent / n_far of the stratum for a far pair whose stratum holds adjacent pairs), so that
    ``rho_wp = sum(m * switch) / sum(v * switch)`` exactly as ``confound.matched_ratio``."""
    from .confound import FAR_MIN, _strata

    adj = pr.lag == 1
    far = pr.lag >= FAR_MIN
    use = adj | far
    s = np.full(len(pr.lag), -1, np.int64)
    s[use] = _strata(pr.proof[use], cell[use])
    S = int(s.max()) + 1
    na = np.bincount(s[use], weights=adj[use].astype(float), minlength=S)
    nf = np.bincount(s[use], weights=far[use].astype(float), minlength=S)
    ok = (na > 0) & (nf > 0)
    m = np.zeros(len(pr.lag))
    v = np.zeros(len(pr.lag))
    m[adj] = ok[s[adj]].astype(float)
    sf = s[far]
    v[far] = np.where(ok[sf], na[sf] / np.maximum(nf[sf], 1), 0.0)
    return m, v


def population(steps_path: str = DEFAULT_STEPS, labels_path: str = DEFAULT_LABELS, log=print) -> dict:
    """Every adjacent pair and every far pair that counts in ``rho_wp`` (either cell definition), with the
    consensus switch, the matching weights and the rows of both steps."""
    from . import confound as C

    D = C.load_pilot(labels_path, steps_path, None)
    st = D["steps"]
    M = C.build_matrices(st, log)
    pr = C.Pairs(st, st.consensus.to_numpy(object), M)
    w = {k: _matched_weights(pr, pr.cells(kind)) for k, kind in CELLS.items()}
    adj = pr.lag == 1
    far = (pr.lag >= C.FAR_MIN) & ((w["all3"][1] > 0) | (w["head"][1] > 0))
    keep = adj | far
    df = pd.DataFrame({
        "kind": np.where(adj, "adjacent", "far")[keep],
        "lag": pr.lag[keep], "proof": pr.proof[keep],
        "row_i": pr.rows[pr.I][keep], "row_j": pr.rows[pr.J][keep],
        "f_switch": pr.switch[keep].astype(int),
        "m_all3": w["all3"][0][keep], "v_all3": w["all3"][1][keep],
        "m_head": w["head"][0][keep], "v_head": w["head"][1][keep],
    })
    for k in CELLS:
        r = C.matched_ratio(pr.switch, pr.lag, pr.cells(CELLS[k]), pr.proof, pr.P)
        num = (df.m_all3 if k == "all3" else df.m_head) @ df.f_switch
        den = (df.v_all3 if k == "all3" else df.v_head) @ df.f_switch
        assert abs(num / den - r["ratio_wp"]) < 1e-9, (k, num / den, r["ratio_wp"])
    return {"steps": st, "pairs": df, "proof_ids": pr.proof_ids, "P": pr.P, "judge_used": D["judge_used"]}


def stratum(df: pd.DataFrame) -> np.ndarray:
    return np.where(df.kind == "adjacent", np.where(df.f_switch == 1, "A1", "A0"),
                    np.where(df.f_switch == 1, "F1", "F0"))


def size_measure(df: pd.DataFrame) -> np.ndarray:
    """Adjacent pairs: 1 (uniform within stratum).  Far pairs: half the share of the all-three denominator
    plus half the share of the cosine-cell denominator, within the far pairs."""
    z = np.ones(len(df))
    far = (df.kind == "far").to_numpy()
    va, vh = df.v_all3.to_numpy(), df.v_head.to_numpy()
    z[far] = 0.5 * va[far] / va[far].sum() + 0.5 * vh[far] / vh[far].sum()
    return z


# --------------------------------------------------------------------------- the draw


def draw(pop: dict, n: dict[str, int] | None = None, seed: int = 0) -> tuple[pd.DataFrame, dict]:
    """Draw each stratum with replacement, probability proportional to the size measure.  Returns the
    sampled units (one row per draw) with ``p`` (selection probability of one draw within the stratum)."""
    n = dict(DEFAULT_N, **(n or {}))
    df = pop["pairs"].copy()
    df["stratum"] = stratum(df)
    df["z"] = size_measure(df)
    rng = np.random.default_rng(seed)
    units, info = [], {}
    for h in STRATA:
        idx = np.flatnonzero(df.stratum.to_numpy() == h)
        z = df.z.to_numpy()[idx]
        p = z / z.sum()
        pick = rng.choice(len(idx), size=n[h], replace=True, p=p)
        u = df.iloc[idx[pick]].copy()
        u["p"] = p[pick]
        u["pop_index"] = idx[pick]
        units.append(u)
        info[h] = {"N": int(len(idx)), "n": int(n[h]), "distinct": int(len(np.unique(pick)))}
    u = pd.concat(units, ignore_index=True)
    u.insert(0, "unit", [f"u{i:03d}" for i in range(len(u))])
    return u, info


def population_totals(pop: dict) -> tuple[dict, pd.DataFrame, pd.DataFrame]:
    """Totals of the judges' pair-level variables over the whole population, overall and per proof."""
    df = pop["pairs"]
    st = pop["steps"]
    adj = df[df.kind == "adjacent"]
    far = df[df.kind == "far"]
    per = pd.DataFrame({"proof": np.arange(pop["P"])})
    g = lambda d, col: d.groupby("proof")[col].sum() if col else d.groupby("proof").size()  # noqa: E731
    cols = {
        "n_moves": (adj, None),
        "sw": (adj, "f_switch"),
        "num_all3": (adj.assign(x=adj.m_all3 * adj.f_switch), "x"),
        "num_head": (adj.assign(x=adj.m_head * adj.f_switch), "x"),
        "den_all3": (far.assign(x=far.v_all3 * far.f_switch), "x"),
        "den_head": (far.assign(x=far.v_head * far.f_switch), "x"),
    }
    for name, (d, col) in cols.items():
        per[name] = per.proof.map(g(d, col)).fillna(0.0).astype(float)
    per.insert(0, "proof_id", pop["proof_ids"])
    # area prevalence over move endpoints: each move gives half a count to each of its two steps' areas
    a_i = st.consensus.to_numpy(object)[adj.row_i.to_numpy()]
    a_j = st.consensus.to_numpy(object)[adj.row_j.to_numpy()]
    ends = pd.DataFrame({"proof": np.concatenate([adj.proof, adj.proof]), "area": np.concatenate([a_i, a_j]),
                         "count": 0.5})
    area = ends.groupby(["proof", "area"], as_index=False)["count"].sum()
    area.insert(0, "proof_id", pop["proof_ids"][area.proof.to_numpy()])
    tot = {k: float(per[k].sum()) for k in cols}
    tot["areas"] = {str(a): float(c) for a, c in area.groupby("area")["count"].sum().items()}
    return tot, per, area


def _clip(x, limit: int = MAX_CHARS) -> str:
    """The judges' truncation (``judge._truncate``), so the expert sees exactly what they saw."""
    from .judge import _truncate

    return _truncate(x, limit)


def _spread(pids: list[str], seed: int = 0, gap: int = 6) -> list[int]:
    """A random order of ``range(len(pids))`` where no two positions of one proof are fewer than ``gap``
    apart, when that can be arranged (otherwise the order with fewest such near pairs)."""
    rng = random.Random(seed)
    order = list(range(len(pids)))
    best = None
    for _ in range(2000):
        rng.shuffle(order)
        last: dict[str, int] = {}
        bad = 0
        for pos, i in enumerate(order):
            pid = pids[i]
            if pid in last and pos - last[pid] < gap:
                bad += 1
            last[pid] = pos
        if best is None or bad < best[0]:
            best = (bad, list(order))
        if bad == 0:
            break
    return best[1]


def items_for(units: pd.DataFrame, pop: dict, steps_full: pd.DataFrame, seed: int = 0, gap: int = 6) -> list[dict]:
    """One item per distinct step of the sampled pairs, in a random order where no two steps of one proof
    are fewer than ``gap`` positions apart (when that can be arranged)."""
    st = pop["steps"]
    rows = sorted(set(units.row_i.tolist()) | set(units.row_j.tolist()))
    key = st.iloc[rows][["proof_id", "step"]].reset_index(drop=True)
    full = steps_full.assign(proof_id=steps_full.proof_id.astype(str),
                             step=pd.to_numeric(steps_full.step).astype("int64"))
    first = full.sort_values(["proof_id", "step"]).drop_duplicates("proof_id")[["proof_id", "state_before"]]
    first = first.rename(columns={"state_before": "statement"})
    info = full[["proof_id", "step", "theorem", "tactic", "state_before"]].drop_duplicates(["proof_id", "step"])
    key = key.merge(info, on=["proof_id", "step"], how="left").merge(first, on="proof_id", how="left")
    order = _spread(key.proof_id.tolist(), seed, gap)
    items = []
    for k, i in enumerate(order):
        r = key.iloc[i]
        items.append({"item": f"e{k + 1:03d}", "proof_id": str(r.proof_id), "step": int(r.step),
                      "theorem": str(r.theorem), "statement": _clip(r.statement), "tactic": _clip(r.tactic, 400),
                      "goal": _clip(r.state_before)})
    return items


def sample(steps_path: str = DEFAULT_STEPS, labels_path: str = DEFAULT_LABELS, out: str | Path = DEFAULT_DIR,
           n: dict[str, int] | None = None, seed: int = 0, log=print) -> dict:
    """Draw the design and write ``items.json``, ``design.csv``, ``design.json``, ``population.json``,
    ``population_by_proof.parquet`` and ``population_areas.parquet`` to ``out``."""
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    pop = population(steps_path, labels_path, log)
    units, info = draw(pop, n, seed)
    st = pop["steps"]
    for side in ("i", "j"):
        r = units[f"row_{side}"].to_numpy()
        units["proof_id"] = st.proof_id.to_numpy()[r]
        units[f"step_{side}"] = st.step.to_numpy()[r]
        for j in ("consensus", "haiku", "sonnet"):
            units[f"{j}_{side}"] = st[j].to_numpy(object)[r]
    steps_full = pd.read_parquet(steps_path, columns=["proof_id", "step", "theorem", "tactic", "state_before"])
    items = items_for(units, pop, steps_full, seed)
    item_of = {(it["proof_id"], it["step"]): it["item"] for it in items}
    units["item_i"] = [item_of[(p, int(s))] for p, s in zip(units.proof_id, units.step_i)]
    units["item_j"] = [item_of[(p, int(s))] for p, s in zip(units.proof_id, units.step_j)]
    cols = ["unit", "stratum", "kind", "lag", "proof_id", "step_i", "step_j", "item_i", "item_j", "p", "z",
            "f_switch", "m_all3", "v_all3", "m_head", "v_head", "consensus_i", "consensus_j", "haiku_i", "haiku_j",
            "sonnet_i", "sonnet_j"]
    units[cols].to_csv(out / "design.csv", index=False)
    tot, per, area = population_totals(pop)
    per.drop(columns="proof").to_parquet(out / "population_by_proof.parquet", index=False)
    area.drop(columns="proof").to_parquet(out / "population_areas.parquet", index=False)
    (out / "population.json").write_text(json.dumps({
        "inputs": {"steps": str(steps_path), "labels": str(labels_path)}, "labels_used": pop["judge_used"],
        "n_proofs": pop["P"], "n_steps_labelled": int(st.consensus.notna().sum()),
        "n_adjacent_pairs": int((pop["pairs"].kind == "adjacent").sum()),
        "n_far_pairs_matched": int((pop["pairs"].kind == "far").sum()),
        "judge_switch_rate": tot["sw"] / tot["n_moves"],
        "judge_rho_wp_all3": tot["num_all3"] / tot["den_all3"],
        "judge_rho_wp_head": tot["num_head"] / tot["den_head"], "totals": tot}, indent=1))
    (out / "items.json").write_text(json.dumps({"version": 1, "seed": seed, "items": items}, ensure_ascii=False,
                                               indent=0))
    design = {"seed": seed, "strata": info, "n_units": int(len(units)), "n_items": len(items),
              "rule": ("Pairs of consensus-labelled steps of one pilot proof. A1/A0: adjacent pairs (lag 1) whose "
                       "consensus labels switch / do not, uniform with replacement. F1/F0: far pairs (lag 3-10) "
                       "that count in rho_wp under the all-three or the cosine cells, switch / not, with replacement, "
                       "probability proportional to z = 0.5 v_all3/sum(v_all3) + 0.5 v_head/sum(v_head). p is the "
                       "probability of one draw within its stratum."),
              "shown": "theorem name, statement (initial goal), tactic, goal before; random order; no judge labels"}
    (out / "design.json").write_text(json.dumps(design, indent=1))
    drawn = ", ".join("{} {} of {:,}".format(h, info[h]["n"], info[h]["N"]) for h in STRATA)
    log(f"{len(units)} pairs ({drawn}), {len(items)} distinct steps to label -> {out}")
    return design


# --------------------------------------------------------------------------- goal-only second pass


def sample_goal(design_dir: str | Path = DEFAULT_DIR, out: str | Path = GOAL_DIR,
                strata: tuple[str, ...] = GOAL_STRATA, seed: int = 1, log=print) -> list[dict]:
    """The second, goal-only pass: every distinct step of the sampled pairs in ``strata`` (by default the
    pairs where the judges switch area), shown with only the tactic and the goal before it.  No theorem
    name and no statement, so a label cannot come from the proof's own area; the one-goal judge's
    ``--view goal`` sees the same.  New item ids (``g001``...) in a new random order, each with the
    first-pass item it repeats (``source_item``), so the two passes stay separate files."""
    design_dir, out = Path(design_dir), Path(out)
    units = pd.read_csv(design_dir / "design.csv", dtype={"item_i": str, "item_j": str, "proof_id": str})
    first = {it["item"]: it for it in json.loads((design_dir / "items.json").read_text())["items"]}
    sel = units[units["stratum"].isin(strata)]
    src = sorted(set(sel["item_i"]) | set(sel["item_j"]))
    order = _spread([first[i]["proof_id"] for i in src], seed)
    items = []
    for k, i in enumerate(order):
        it = first[src[i]]
        items.append({"item": f"g{k + 1:03d}", "source_item": it["item"], "proof_id": it["proof_id"],
                      "step": it["step"], "tactic": it["tactic"], "goal": it["goal"]})
    out.mkdir(parents=True, exist_ok=True)
    meta = {"version": 1, "mode": "goal", "seed": seed, "strata": list(strata), "pairs": int(len(sel)),
            "shown": "tactic and goal before only; no theorem name, no statement; random order",
            "items": items}
    (out / "items.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    log(f"{len(sel)} pairs in {'/'.join(strata)}, {len(items)} distinct steps to label -> {out / 'items.json'}")
    return items


# --------------------------------------------------------------------------- blinded third pass


def sample_blind(steps_path: str = DEFAULT_STEPS, labels_path: str = DEFAULT_LABELS, out: str | Path = BLIND_DIR,
                 n: dict[str, int] | None = None, seed: int = 2, log=print) -> dict:
    """The blinded third pass: a fresh draw of adjacent pairs (``A1`` judge switches, ``A0`` judge stays,
    uniform within each stratum), labelled from the goal text alone.  No theorem name, no statement, no
    tactic (a tactic can cite a lemma whose name gives the area away) and no judge label.  The design,
    population totals and selection probabilities are written exactly as ``sample`` writes them, so the
    same difference estimator applies (``blind_check.py``); only ``items.json`` is cut down to the goal."""
    out = Path(out)
    design = sample(steps_path, labels_path, out, dict(BLIND_N, **(n or {})), seed, log)
    data = json.loads((out / "items.json").read_text())
    items = [{"item": "b" + it["item"][1:], "proof_id": it["proof_id"], "step": it["step"], "goal": it["goal"]}
             for it in data["items"]]
    rename = {"e" + it["item"][1:]: it["item"] for it in items}
    units = pd.read_csv(out / "design.csv", dtype={"item_i": str, "item_j": str, "proof_id": str})
    units["item_i"] = units.item_i.map(rename)
    units["item_j"] = units.item_j.map(rename)
    units.to_csv(out / "design.csv", index=False)
    shown = "goal before the step only; no theorem name, no statement, no tactic, no judge label; random order"
    (out / "items.json").write_text(json.dumps({"version": 1, "mode": "blind", "seed": seed, "shown": shown,
                                                "items": items}, ensure_ascii=False, indent=0))
    design.update({"pass": "blind", "shown": shown,
                   "inputs": {"steps": DEFAULT_STEPS, "labels": DEFAULT_LABELS}})
    (out / "design.json").write_text(json.dumps(design, indent=1))
    pj = json.loads((out / "population.json").read_text())
    pj["inputs"] = {"steps": DEFAULT_STEPS, "labels": DEFAULT_LABELS}
    (out / "population.json").write_text(json.dumps(pj, indent=1))
    return design


# --------------------------------------------------------------------------- labels file


def norm_code(v) -> str | None:
    """A two-digit MSC 2020 top-level code, or None for an empty or unreadable label."""
    from . import msc

    if v is None or (isinstance(v, float) and v != v):
        return None
    t = str(v).strip()
    if not t or t.lower() == "nan":
        return None
    if t.isdigit() and len(t) <= 2:
        t = t.zfill(2)
    return msc.normalize(t)


def read_labels(path: str | Path) -> dict[str, dict]:
    p = Path(path)
    if not p.exists():
        return {}
    with open(p, newline="") as f:
        return {r["item"]: r for r in csv.DictReader(f)}


def write_labels(path: str | Path, rows: dict[str, dict], order: list[str]) -> None:
    """Rewrite the CSV atomically, in item order."""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=p.parent, prefix=".labels-", suffix=".csv")
    with os.fdopen(fd, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LABEL_FIELDS, extrasaction="ignore")
        w.writeheader()
        for it in order:
            if it in rows:
                w.writerow(rows[it])
    os.replace(tmp, p)


def clean_row(d: dict, items: dict[str, dict]) -> dict:
    from . import msc

    it = str(d.get("item", ""))
    if it not in items:
        raise ValueError(f"unknown item {it!r}")
    skip = bool(d.get("skip"))
    code = None if skip else msc.normalize(d.get("msc"))
    if not skip and code is None:
        raise ValueError(f"not an MSC 2020 top-level code: {d.get('msc')!r}")
    return {"item": it, "proof_id": items[it]["proof_id"], "step": items[it]["step"], "msc": code or "",
            "unsure": int(bool(d.get("unsure"))), "skip": int(skip), "note": str(d.get("note", ""))[:500],
            "seconds": round(float(d.get("seconds") or 0), 1),
            "labelled_at": time.strftime("%Y-%m-%dT%H:%M:%S")}


# --------------------------------------------------------------------------- server


def make_handler(items_path: Path, labels_path: Path):
    from . import msc

    data = json.loads(items_path.read_text())
    items = {it["item"]: it for it in data["items"]}
    order = [it["item"] for it in data["items"]]
    lock = threading.Lock()
    codes = [{"code": c, "title": t, "short": msc.MSC2020_SHORT[c], "common": c in msc.LEAN_COMMON}
             for c, t in msc.MSC2020_TOP.items()]

    class Handler(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):  # quiet
            pass

        def _send(self, code: int, body: bytes, ctype: str) -> None:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _json(self, obj, code: int = 200) -> None:
            self._send(code, json.dumps(obj, ensure_ascii=False).encode(), "application/json; charset=utf-8")

        def do_GET(self):
            if self.path in ("/", "/index.html"):
                self._send(200, ASSET.read_bytes(), "text/html; charset=utf-8")
            elif self.path == "/api/items":
                self._json({"items": data["items"], "codes": codes, "mode": data.get("mode", "full"),
                            "labels_file": str(labels_path)})
            elif self.path == "/api/labels":
                with lock:
                    self._json(read_labels(labels_path))
            else:
                self._send(404, b"not found", "text/plain")

        def do_POST(self):
            if self.path != "/api/label":
                return self._send(404, b"not found", "text/plain")
            if self.headers.get("Origin") not in (None, f"http://{self.headers.get('Host')}"):
                return self._send(403, b"other origin", "text/plain")
            try:
                d = json.loads(self.rfile.read(int(self.headers.get("Content-Length") or 0)))
                with lock:
                    rows = read_labels(labels_path)
                    if d.get("clear"):
                        rows.pop(str(d.get("item")), None)
                    else:
                        row = clean_row(d, items)
                        rows[row["item"]] = row
                    write_labels(labels_path, rows, order)
                    n = len(rows)
                self._json({"ok": True, "labelled": n, "total": len(order)})
            except (ValueError, json.JSONDecodeError) as e:
                self._json({"ok": False, "error": str(e)}, 400)

    return Handler


def serve(items: str | Path = DEFAULT_DIR / "items.json", labels: str | Path = DEFAULT_DIR / "labels.csv",
          port: int = 8765, open_browser: bool = True) -> None:
    items, labels = Path(items), Path(labels)
    if not items.exists():
        raise SystemExit(f"no {items}; run `git pull` (or `python -m markov_lean.expert_labels sample`)")
    handler = make_handler(items, labels)
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("127.0.0.1", port), handler) as httpd:
        url = f"http://127.0.0.1:{port}/"
        done = len(read_labels(labels))
        total = len(json.loads(items.read_text())["items"])
        print(f"Labelling page: {url}  ({done}/{total} labelled; saving to {labels} on every answer)")
        print("Leave this window open while you label. Ctrl-C stops the server; your labels are already saved.")
        if open_browser:
            threading.Timer(0.5, lambda: webbrowser.open(url)).start()
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print(f"\nStopped. {len(read_labels(labels))}/{total} labelled in {labels}.")


def status(items: str | Path = DEFAULT_DIR / "items.json", labels: str | Path = DEFAULT_DIR / "labels.csv") -> str:
    total = len(json.loads(Path(items).read_text())["items"])
    rows = read_labels(labels)
    sk = sum(int(r.get("skip") or 0) for r in rows.values())
    un = sum(int(r.get("unsure") or 0) for r in rows.values())
    secs = [float(r.get("seconds") or 0) for r in rows.values()]
    med = float(np.median(secs)) if secs else 0.0
    left = (total - len(rows)) * med / 3600
    return (f"{len(rows)}/{total} items labelled ({sk} skipped, {un} marked unsure) in {labels}; "
            f"median {med:.0f} s per item, about {left:.1f} h left at that pace")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m markov_lean.expert_labels", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sample", help="draw the design and write data/expert/")
    s.add_argument("--steps", default=DEFAULT_STEPS)
    s.add_argument("--labels", default=DEFAULT_LABELS)
    s.add_argument("--out", default=str(DEFAULT_DIR))
    s.add_argument("--seed", type=int, default=0)
    for h in STRATA:
        s.add_argument(f"--n-{h.lower()}", type=int, default=DEFAULT_N[h], help=f"draws in stratum {h}")
    g = sub.add_parser("sample-goal", help="write the goal-only second pass (data/expert/goal_only/items.json)")
    g.add_argument("--design", default=str(DEFAULT_DIR))
    g.add_argument("--out", default=str(GOAL_DIR))
    g.add_argument("--strata", default=",".join(GOAL_STRATA), help="comma-separated strata (default A1,F1)")
    g.add_argument("--seed", type=int, default=1)
    b = sub.add_parser("sample-blind", help="write the blinded third pass (data/expert/blind/)")
    b.add_argument("--steps", default=DEFAULT_STEPS)
    b.add_argument("--labels", default=DEFAULT_LABELS)
    b.add_argument("--out", default=str(BLIND_DIR))
    b.add_argument("--seed", type=int, default=2)
    b.add_argument("--n-a1", type=int, default=BLIND_N["A1"])
    b.add_argument("--n-a0", type=int, default=BLIND_N["A0"])
    v = sub.add_parser("serve", help="the labelling page on a local port (labels saved to the repo)")
    v.add_argument("--items", default=str(DEFAULT_DIR / "items.json"))
    v.add_argument("--labels-out", default=str(DEFAULT_DIR / "labels.csv"))
    v.add_argument("--port", type=int, default=8765)
    v.add_argument("--no-browser", action="store_true")
    v.add_argument("--goal", action="store_true", help="the goal-only pass (data/expert/goal_only/)")
    t = sub.add_parser("status", help="how many items are labelled")
    t.add_argument("--items", default=str(DEFAULT_DIR / "items.json"))
    t.add_argument("--labels-out", default=str(DEFAULT_DIR / "labels.csv"))
    t.add_argument("--goal", action="store_true", help="the goal-only pass (data/expert/goal_only/)")
    a = ap.parse_args(argv)
    if getattr(a, "goal", False):
        if a.items == str(DEFAULT_DIR / "items.json"):
            a.items = str(GOAL_DIR / "items.json")
        if a.labels_out == str(DEFAULT_DIR / "labels.csv"):
            a.labels_out = str(GOAL_DIR / "labels.csv")
    if a.cmd == "sample":
        sample(a.steps, a.labels, a.out, {h: getattr(a, f"n_{h.lower()}") for h in STRATA}, a.seed)
    elif a.cmd == "sample-blind":
        sample_blind(a.steps, a.labels, a.out, {"A1": a.n_a1, "A0": a.n_a0}, a.seed)
    elif a.cmd == "sample-goal":
        sample_goal(a.design, a.out, tuple(h.strip() for h in a.strata.split(",") if h.strip()), a.seed)
    elif a.cmd == "serve":
        serve(a.items, a.labels_out, a.port, not a.no_browser)
    else:
        print(status(a.items, a.labels_out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
