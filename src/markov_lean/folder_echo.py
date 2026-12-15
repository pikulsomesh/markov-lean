"""How often a step's label repeats the area of the theorem's own Mathlib folder (the folder echo).

    python -m markov_lean.folder_echo --labels data/repro/pilot_judge_labels.parquet \\
        --steps data/repro/pilot_steps.parquet --out results/robustness/folder_echo

The judges see the theorem's name, and a Mathlib name usually carries the namespace of the folder the theorem is
filed in (``MeasureTheory.``, ``Nat.``).  If the judges leaned on that cue, step labels would tend to repeat the area
of the theorem's own folder.  This module measures that share from the saved labels, with no API call and no new
labels.

The *folder area* of a proof is the MSC 2020 code that ``configs/premise_msc.yaml`` gives the theorem's own file
(``premise_areas.AreaMap``, the same longest-prefix table that places cited lemmas).  Two maps: the main one, which
gives glue folders (logic, sets, basic order, basic group and ring identities) no area, and one that keeps them.  A
step *echoes* its folder when its label equals the folder area.

Measured on the headline steps (consensus of the two Claude judges, proofs with two or more consensus-labelled
tactic steps), on the steps of proofs whose file has a folder area:

1. the echo rate of consensus labels, and of each judge's own labels on the same proofs;
2. the echo rate expected if labels and folder areas were independent (product of the two marginal distributions
   over the same steps), as a reference;
3. the share of proofs whose dominant consensus area is the folder area, and whose every consensus step is;
4. at moves between consecutive consensus steps: the echo rate at both endpoints of stays, and at switches the
   share with one endpoint in the folder area;
5. as a reference for how often a careful label echoes the folder, the expert's labels and the consensus on the
   same expert items (``results/calibration/expert/items.csv``, a stratified sample, counted unweighted).

Intervals are 95% percentile bootstrap intervals over proofs.  Outputs in ``--out``: ``REPORT.md``,
``summary.json``, ``by_area.csv`` (echo rate by folder area).
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from .premise_areas import AreaMap

KEY = ["proof_id", "step"]
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"
DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_OUT = "results/robustness/folder_echo"
DEFAULT_EXPERT = "results/calibration/expert/items.csv"


def step_table(labels: pd.DataFrame, steps: pd.DataFrame) -> pd.DataFrame:
    """Tactic steps (step >= 0) with ``haiku``, ``sonnet`` and ``consensus`` areas (``""`` when missing) and the
    theorem's ``file_path``, sorted by proof and step."""
    lab = labels.assign(proof_id=labels["proof_id"].astype(str), step=pd.to_numeric(labels["step"]).astype("int64"))
    lab = lab[lab["step"] >= 0]
    lab = lab.assign(msc=lab["msc"].astype(str).str.zfill(2))
    w = lab.drop_duplicates(KEY + ["judge"]).pivot(index=KEY, columns="judge", values="msc")
    st = steps[["proof_id", "step", "file_path"]].copy()
    st["proof_id"] = st["proof_id"].astype(str)
    st["step"] = pd.to_numeric(st["step"]).astype("int64")
    st = st[st["step"] >= 0].drop_duplicates(KEY).sort_values(KEY, kind="stable").reset_index(drop=True)
    idx = pd.MultiIndex.from_frame(st[KEY])
    for j, col in ((HAIKU, "haiku"), (SONNET, "sonnet")):
        s = w[j] if j in w.columns else pd.Series(dtype=object, index=w.index)
        v = s.reindex(idx).to_numpy(object)
        st[col] = np.where(pd.isna(v), "", v).astype(str)
    st["consensus"] = np.where((st["haiku"] == st["sonnet"]) & (st["haiku"] != ""), st["haiku"], "")
    return st


def add_folder_area(st: pd.DataFrame, amap: AreaMap, *, glue: bool = False) -> pd.DataFrame:
    files = pd.Series(st["file_path"].unique())
    area = {f: amap.area(f, glue=glue) for f in files}
    return st.assign(folder_area=st["file_path"].map(area).astype(object))


def headline(st: pd.DataFrame) -> pd.DataFrame:
    """Consensus-labelled steps of proofs with two or more of them (the paper's headline steps)."""
    c = st[st["consensus"] != ""]
    n = c.groupby("proof_id")["step"].transform("size")
    return c[n >= 2].reset_index(drop=True)


def _proof_codes(proof_id: pd.Series) -> tuple[np.ndarray, int]:
    codes, uniq = pd.factorize(proof_id, sort=False)
    return codes, len(uniq)


def _boot_weights(P: int, n_boot: int, seed: int) -> np.ndarray:
    rng = np.random.default_rng(seed)
    return rng.multinomial(P, np.full(P, 1.0 / P), size=n_boot).astype(float)


def _ratio_ci(num: np.ndarray, den: np.ndarray, W: np.ndarray) -> tuple[float, list[float]]:
    """sum(num)/sum(den) over proofs, with a percentile interval from proof weights ``W``."""
    point = float(num.sum() / den.sum()) if den.sum() else float("nan")
    b = (W @ num) / np.where((W @ den) > 0, W @ den, np.nan)
    return point, [float(np.nanquantile(b, 0.025)), float(np.nanquantile(b, 0.975))]


def echo_stats(h: pd.DataFrame, col: str, W: np.ndarray, codes: np.ndarray, P: int) -> dict:
    """Echo rate of ``col`` on the rows of ``h`` (steps with a folder area and a label in ``col``)."""
    lab = h[col].to_numpy(object)
    fa = h["folder_area"].to_numpy(object)
    ok = (lab != "") & pd.notna(fa)
    echo = ok & (lab == fa)
    num = np.bincount(codes[ok], weights=echo[ok].astype(float), minlength=P)
    den = np.bincount(codes[ok], minlength=P).astype(float)
    rate, ci = _ratio_ci(num, den, W)
    pl = pd.Series(lab[ok]).value_counts(normalize=True)
    pf = pd.Series(fa[ok]).value_counts(normalize=True)
    chance = float(sum(pl.get(a, 0.0) * p for a, p in pf.items()))
    return {"steps": int(ok.sum()), "echo": rate, "echo_ci": ci, "independent": chance}


def proof_stats(h: pd.DataFrame, W: np.ndarray, codes: np.ndarray, P: int) -> dict:
    g = h.groupby("proof_id", sort=False)
    dom = g["consensus"].agg(lambda s: s.value_counts().index[0])
    fa = g["folder_area"].first()
    allsame = g.apply(lambda d: bool((d["consensus"] == d["folder_area"]).all()), include_groups=False)
    order = pd.unique(h["proof_id"])
    dom_echo = (dom.reindex(order).to_numpy(object) == fa.reindex(order).to_numpy(object)).astype(float)
    all_echo = allsame.reindex(order).to_numpy(bool).astype(float)
    ones = np.ones(P)
    d, dci = _ratio_ci(dom_echo, ones, W)
    a, aci = _ratio_ci(all_echo, ones, W)
    return {"proofs": int(P), "dominant_is_folder": d, "dominant_is_folder_ci": dci,
            "every_step_is_folder": a, "every_step_is_folder_ci": aci}


def move_stats(h: pd.DataFrame, W: np.ndarray, codes: np.ndarray, P: int) -> dict:
    same = h["proof_id"].to_numpy(object)[1:] == h["proof_id"].to_numpy(object)[:-1]
    a = h["consensus"].to_numpy(object)
    fa = h["folder_area"].to_numpy(object)
    i = np.flatnonzero(same)
    x, y, f = a[i], a[i + 1], fa[i]
    c = codes[i]
    stay = x == y
    sw = ~stay
    stay_echo = (stay & (x == f)).astype(float)
    sw_one = (sw & ((x == f) | (y == f))).astype(float)
    sw_from = (sw & (x == f)).astype(float)
    n_stay = np.bincount(c, weights=stay.astype(float), minlength=P)
    n_sw = np.bincount(c, weights=sw.astype(float), minlength=P)
    r1, c1 = _ratio_ci(np.bincount(c, weights=stay_echo, minlength=P), n_stay, W)
    r2, c2 = _ratio_ci(np.bincount(c, weights=sw_one, minlength=P), n_sw, W)
    r3, c3 = _ratio_ci(np.bincount(c, weights=sw_from, minlength=P), n_sw, W)
    return {"moves": int(len(i)), "stays": int(stay.sum()), "switches": int(sw.sum()),
            "stay_in_folder_area": r1, "stay_in_folder_area_ci": c1,
            "switch_touching_folder_area": r2, "switch_touching_folder_area_ci": c2,
            "switch_leaving_folder_area": r3, "switch_leaving_folder_area_ci": c3}


def by_area(h: pd.DataFrame) -> pd.DataFrame:
    d = h.assign(echo=(h["consensus"] == h["folder_area"]))
    t = d.groupby("folder_area").agg(proofs=("proof_id", "nunique"), steps=("step", "size"), echo=("echo", "mean"))
    return t.sort_values("steps", ascending=False).reset_index()


def analyse(st: pd.DataFrame, amap: AreaMap, *, n_boot: int = 1000, seed: int = 0) -> dict:
    head = headline(st)
    out: dict = {"headline_proofs": int(head["proof_id"].nunique()), "headline_steps": int(len(head)),
                 "n_boot": n_boot, "seed": seed, "maps": {}}
    for name, glue in (("main", False), ("glue_kept", True)):
        h = add_folder_area(head, amap, glue=glue)
        h = h[h["folder_area"].notna()].reset_index(drop=True)
        codes, P = _proof_codes(h["proof_id"])
        W = _boot_weights(P, n_boot, seed)
        # each judge on all its own labels in the same proofs (not only consensus steps)
        full = add_folder_area(st[st["proof_id"].isin(set(h["proof_id"]))], amap, glue=glue).reset_index(drop=True)
        fcodes = pd.Categorical(full["proof_id"], categories=pd.unique(h["proof_id"])).codes
        res = {"proofs": int(P), "steps": int(len(h)),
               "proof_share": P / out["headline_proofs"], "step_share": len(h) / out["headline_steps"],
               "consensus": echo_stats(h, "consensus", W, codes, P),
               "haiku": echo_stats(full, "haiku", W, fcodes, P),
               "sonnet": echo_stats(full, "sonnet", W, fcodes, P),
               "proof_level": proof_stats(h, W, codes, P),
               "moves": move_stats(h, W, codes, P)}
        out["maps"][name] = res
        if name == "main":
            out["_by_area"] = by_area(h)
    return out


def expert_echo(items: pd.DataFrame, steps: pd.DataFrame, amap: AreaMap) -> dict:
    """Echo rate of the expert's labels and of the consensus on the expert items whose file has a folder area and
    which carry both labels (unweighted over the stratified sample)."""
    it = items.assign(proof_id=items["proof_id"].astype(str))
    files = steps.assign(proof_id=steps["proof_id"].astype(str)).drop_duplicates("proof_id")
    it = it.merge(files[["proof_id", "file_path"]], on="proof_id", how="left")
    it = it.assign(folder_area=it["file_path"].map(lambda f: amap.area(f)))
    norm = lambda v: v.map(lambda x: "" if pd.isna(x) or str(x).strip() == "" else str(int(float(x))).zfill(2))
    e, c = norm(it["expert"]), norm(it["consensus"])
    ok = it["folder_area"].notna() & (e != "") & (c != "")
    fa = it.loc[ok, "folder_area"]
    return {"items": int(ok.sum()), "expert_echo": float((e[ok] == fa).mean()),
            "consensus_echo": float((c[ok] == fa).mean())}


def _p(x: float) -> str:
    return f"{100 * x:.1f}%"


def _pci(x: float, ci: list[float]) -> str:
    return f"{100 * x:.1f}% [{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"


def markdown(S: dict) -> str:
    L = ["# Folder echo: step labels that repeat the area of the theorem's own Mathlib folder", "",
         "Generated by `python -m markov_lean.folder_echo` from the saved judge labels (no API call, no new labels). "
         f"Headline steps: consensus of {HAIKU} and {SONNET}, proofs with two or more consensus-labelled tactic "
         f"steps ({S['headline_proofs']:,} proofs, {S['headline_steps']:,} steps). The folder area of a proof is the "
         "MSC 2020 code `configs/premise_msc.yaml` gives the theorem's own file (`premise_areas.AreaMap`, the table "
         "that places cited lemmas). A step echoes its folder when its label equals that code. Brackets: 95% "
         f"percentile bootstrap over proofs ({S['n_boot']} draws, seed {S['seed']}). 'Independent' is the echo rate "
         "expected if labels and folder areas were independent over the same steps (product of the two marginal "
         "distributions).", ""]
    for name, title in (("main", "Main map (glue folders have no area)"), ("glue_kept", "Glue folders kept")):
        r = S["maps"][name]
        c, pl, mv = r["consensus"], r["proof_level"], r["moves"]
        L += [f"## {title}", "",
              f"Proofs whose file has a folder area: {r['proofs']:,} ({_p(r['proof_share'])} of headline proofs), "
              f"{r['steps']:,} consensus steps ({_p(r['step_share'])}).", "",
              "| labels | steps | echo rate [95% CI] | independent |", "|---|---|---|---|"]
        for k, nm in (("consensus", "consensus"), ("haiku", "Haiku, all its labels"), ("sonnet", "Sonnet, all its labels")):
            e = r[k]
            L.append(f"| {nm} | {e['steps']:,} | {_pci(e['echo'], e['echo_ci'])} | {_p(e['independent'])} |")
        L += ["", f"- Proofs whose dominant consensus area is the folder area: "
                  f"{_pci(pl['dominant_is_folder'], pl['dominant_is_folder_ci'])}; every consensus step: "
                  f"{_pci(pl['every_step_is_folder'], pl['every_step_is_folder_ci'])}.",
              f"- Moves between consecutive consensus steps: {mv['moves']:,} ({mv['stays']:,} stays, "
              f"{mv['switches']:,} switches). Stays in the folder area: "
              f"{_pci(mv['stay_in_folder_area'], mv['stay_in_folder_area_ci'])} of stays. Switches with one endpoint "
              f"in the folder area: {_pci(mv['switch_touching_folder_area'], mv['switch_touching_folder_area_ci'])}; "
              f"leaving it: {_pci(mv['switch_leaving_folder_area'], mv['switch_leaving_folder_area_ci'])}.", ""]
    if "expert" in S:
        x = S["expert"]
        L += ["## Reference: the expert's labels", "",
              f"On the {x['items']} expert items with a folder area and both labels (a stratified sample, unweighted), "
              f"the expert's labels echo the folder area at {_p(x['expert_echo'])} and the consensus at "
              f"{_p(x['consensus_echo'])}.", ""]
    b = S["_by_area"].head(12)
    L += ["## Echo rate by folder area (main map, consensus, the 12 areas with most steps)", "",
          "| folder area | proofs | steps | echo rate |", "|---|---|---|---|"]
    for row in b.itertuples():
        L.append(f"| {row.folder_area} | {row.proofs:,} | {row.steps:,} | {_p(row.echo)} |")
    L += ["", "## Reading", "",
          "The echo rate is an upper bound on how much the folder (and the name that carries it) steers the labels, "
          "not a measure of it: most theorems are filed in the folder of their subject, so a correct label also "
          "echoes the folder. The rate says how far the labels could be a copy of the folder; the switches that "
          "touch the folder area say how often a move starts or ends in it.", ""]
    return "\n".join(L)


def _jsonable(o):
    if isinstance(o, dict):
        return {k: _jsonable(v) for k, v in o.items() if not k.startswith("_")}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.floating, np.integer)):
        return o.item()
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, out=DEFAULT_OUT, *, map_path=None, expert=DEFAULT_EXPERT,
        n_boot: int = 1000, seed: int = 0) -> dict:
    raw_steps = pd.read_parquet(steps, columns=["proof_id", "step", "file_path"])
    st = step_table(pd.read_parquet(labels), raw_steps)
    amap = AreaMap.load(map_path)
    S = analyse(st, amap, n_boot=n_boot, seed=seed)
    if expert and Path(expert).exists():
        S["expert"] = expert_echo(pd.read_csv(expert), raw_steps, amap)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    S["_by_area"].to_csv(out / "by_area.csv", index=False)
    (out / "REPORT.md").write_text(markdown(S))
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--map", default=None)
    ap.add_argument("--expert", default=DEFAULT_EXPERT)
    ap.add_argument("--n-boot", type=int, default=1000)
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.out, map_path=a.map, expert=a.expert, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    sys.exit(main())
