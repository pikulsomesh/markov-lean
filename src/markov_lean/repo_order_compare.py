"""The research repositories against Mathlib in rho_wp, with Mathlib put in the research extractor's step order.

    python -m markov_lean.repo_order_compare --out results/reframe/repo_order_compare

No API call.  About 10 to 20 minutes on one core.

The main text compares the within-proof matched switch ratio rho_wp of the research repositories (PNT+, Carleson,
sphere packing, PFR, Navier-Stokes, Euler) with Mathlib's.  The two sides come from different extractors.  Mathlib's
steps are LeanDojo's trace, which lists the tactics of an enclosing ``by`` block before those of a ``have ... := by``
block nested in it.  The repositories' steps come from ``scripts/pfr/ExtractSteps.lean``, which walks Lean's info
tree in pre-order: a ``have`` step is followed at once by the tactics of its body, as in the source.  The appendix
on the goal tree (``goal_tree``) shows that putting Mathlib's steps in that *author order* (each ``have`` body right
after its ``have``) lowers Mathlib's rho_wp from 0.897 to 0.817.  This module compares like with like.

**Rules.**  Every table goes through ``projects_compare.prepare``: tactic steps only, the consensus of the two Claude
judges (Haiku 5.5 and Sonnet 5.5; a step keeps a two-digit MSC 2020 code when both judges give it), nested parents
dropped (``case_study.nested_parents``: a step whose tactic text contains the next step's inside a block it opens),
proofs with 8 or more kept tactics.  rho_wp is ``confound.matched_ratio`` with the paper's ``all3`` cells (adjacent
labelled steps against labelled steps 3 to 10 positions apart, inside the same proof and the same goal-similarity
cell), as ``annotation_matrix.rho_parts`` computes it for the repositories.

**Proofs.** Each table keeps the proofs of the paper's comparison: 8 or more kept tactics and two or more steps with a
two-digit consensus code (``projects_compare``, ``annotation_matrix``).  The set is fixed for a table across views
and labellings; for Mathlib it is taken from the trace view.

**Mathlib's three views** (on that one set of proofs):

* ``trace``: LeanDojo's order, nested parents found and dropped in that order (the paper's Mathlib value);
* ``author_same_steps``: the same kept steps and labels, only re-ordered into the author order (order alone);
* ``author_extractor``: all traced steps re-ordered into the author order first, then nested parents found and
  dropped in that order, as the research pipeline does on its own extraction (each ``have`` whose text holds its
  body is now followed by its body's first tactic and is dropped as a nested parent);
* ``trace_extractor_steps``: the steps kept by ``author_extractor``, put back in trace order (separates the
  effect of the steps dropped from the effect of the order).

The author order is ``goal_tree``'s: the goal tree rebuilt from the printed states, written depth first, a child
linked through a ``have`` hypothesis placed first among its siblings, other children in trace order, unlinked steps
hung under their trace predecessor.

**Labellings.** ``msc2``: two-digit codes.  ``idioms_before``: the library-idiom groups of ``grouped_ratio``
({26, 28, 54}: real functions, measure and integration, general topology, where Mathlib puts ``Filter`` and
``Measure``; and {12, 13, 16}: fields, commutative algebra, associative rings) merged in each judge's code before
the consensus is formed.  ``idioms_after``: the same groups merged after the two-digit consensus (same steps as
``msc2``).

**Intervals.** 95% percentile intervals from 2,000 bootstrap resamples of proofs.  Mathlib's views share one set of
proofs and one set of resamples, so contrasts between them are paired.  The repositories and Mathlib share no
proofs; a repository-over-Mathlib ratio (or difference) is formed resample by resample from independent resamples of
each side.  The six repositories are pooled as in ``annotation_matrix.pooled`` (sum of adjacent switches over the sum
of matched far expectations, each repository resampled on its own); the four human-written and the two AI-written repositories are also pooled
apart in the same way (``pooled_human``, ``pooled_ai``).

Outputs in ``--out``: ``REPORT.md``, ``summary.json``, ``rho.csv`` (one row per labelling and table) and
``contrasts.csv`` (each table against each Mathlib view).
"""
from __future__ import annotations

import argparse
import json
import shutil
import tempfile
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import projects_compare as PC

KEY = ["proof_id", "step"]
REPOS = ["pnt", "carleson", "sphere_packing", "pfr", "navier_stokes", "euler"]
MATHLIB_VIEWS = ["trace", "author_same_steps", "author_extractor", "trace_extractor_steps"]
VIEW_NAMES = {"trace": "Mathlib, trace order (LeanDojo)",
              "author_same_steps": "Mathlib, author order, same steps",
              "author_extractor": "Mathlib, author order, extractor rule",
              "trace_extractor_steps": "Mathlib, trace order, extractor rule's steps"}
POOL_NAMES = {"pooled": "Six repositories pooled", "pooled_human": "Human-written repositories pooled",
              "pooled_ai": "AI-written repositories pooled"}
LABELLINGS = ["msc2", "idioms_before", "idioms_after"]
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_OUT = "results/reframe/repo_order_compare"
N_BOOT, SEED = 2000, 0


# ----------------------------------------------------------------------------- statistics


def boot(P: int, B: int, seed: int) -> np.ndarray:
    from .context_free import proof_bootstrap

    return proof_bootstrap(P, B, seed)


def interval(x) -> list[float]:
    from .context_free import interval as _iv

    return _iv(np.asarray(x, float))


def ratio_boot(A: np.ndarray, F: np.ndarray, W: np.ndarray) -> np.ndarray:
    """Bootstrap values of sum(A) / sum(F) under proof resample counts ``W`` (B x P)."""
    num, den = W @ A, W @ F
    return np.divide(num, den, out=np.full(len(W), np.nan), where=den > 0)


def summarise(A: np.ndarray, F: np.ndarray, W: np.ndarray) -> dict:
    b = ratio_boot(A, F, W)
    return {"rho": float(A.sum() / F.sum()) if F.sum() > 0 else float("nan"), "ci": interval(b), "_boot": b}


def contrast(b1: np.ndarray, v1: float, b0: np.ndarray, v0: float) -> dict:
    """``1`` over and minus ``0``, resample by resample (paired when the two share resamples)."""
    return {"ratio": float(v1 / v0), "ratio_ci": interval(b1 / b0),
            "difference": float(v1 - v0), "difference_ci": interval(b1 - b0)}


# ----------------------------------------------------------------------------- author order


def author_rank(T: pd.DataFrame) -> np.ndarray:
    """Position of every row of ``T`` (``goal_tree.build_tree`` output, rows in (proof, step) order) in its proof's
    author order: depth first over the goal tree with unlinked steps hung under their trace predecessor, a child
    linked through a ``have`` hypothesis first among its siblings, other children in trace order."""
    from .goal_tree import OrderNull, full_parents

    par = full_parents(T)
    rule = T["rule"].to_numpy(object)
    pid = T["proof_id"].to_numpy()
    rank = np.zeros(len(T), np.int64)
    if not len(T):
        return rank
    start = np.r_[0, np.flatnonzero(pid[1:] != pid[:-1]) + 1]
    end = np.r_[start[1:], len(T)]
    for s, e in zip(start, end):
        m = e - s
        p = par[s:e] - s
        children: list[list[int]] = [[] for _ in range(m)]
        for t in range(1, m):
            children[p[t]].append(t)
        author = [sorted(c, key=lambda t: (rule[s + t] != "hypothesis", t)) for c in children]
        order = OrderNull.dfs(author)
        assert len(order) == m, "every step must hang under the first"
        rank[s + np.asarray(order)] = np.arange(m)
    return rank


def merge_codes(labels: pd.DataFrame) -> pd.DataFrame:
    """Judge labels with the library-idiom groups of ``grouped_ratio`` merged (other codes unchanged)."""
    from .grouped_ratio import group_map

    mp = group_map("api_idioms")
    lab = PC._clean_labels(labels)
    return lab.assign(msc=lab["msc"].map(lambda c: mp.get(c, c)))


def merge_consensus(st: pd.DataFrame) -> pd.DataFrame:
    from .grouped_ratio import group_map

    mp = group_map("api_idioms")
    return st.assign(consensus=st["consensus"].map(lambda c: mp.get(c, c) if c else ""))


# ----------------------------------------------------------------------------- tables


def mathlib_views(steps: pd.DataFrame, labels: pd.DataFrame, rank: pd.Series, labelling: str) -> dict:
    """The three Mathlib step tables for one labelling.  ``rank`` maps (proof_id, step) to the author position."""
    lab = merge_codes(labels) if labelling == "idioms_before" else PC._clean_labels(labels)
    out = {}
    tr = PC.prepare(steps, lab, denest=True)
    out["trace"] = tr
    r = tr.set_index(KEY).index.map(rank).to_numpy()
    same = tr.assign(_r=r).sort_values(["proof_id", "_r"], kind="stable")
    out["author_same_steps"] = same.assign(step=same["_r"].astype("int64")).drop(columns="_r").reset_index(drop=True)
    full = steps.assign(_r=steps.set_index(KEY).index.map(rank).to_numpy())
    lab2 = lab.assign(step=lab.set_index(KEY).index.map(rank).to_numpy())
    lab2 = lab2[pd.notna(lab2["step"])].assign(step=lambda d: d["step"].astype("int64"))
    full = full.assign(step=full["_r"].astype("int64")).drop(columns="_r")
    ae = PC.prepare(full, lab2, denest=True)
    out["author_extractor"] = ae
    inv = pd.Series(steps["step"].to_numpy(), index=pd.MultiIndex.from_arrays(
        [steps["proof_id"].to_numpy(), rank.reindex(pd.MultiIndex.from_frame(steps[KEY])).to_numpy()]))
    back = ae.set_index(KEY).index.map(inv).to_numpy()
    out["trace_extractor_steps"] = ae.assign(step=back.astype("int64")).sort_values(KEY, kind="stable") \
        .reset_index(drop=True)
    if labelling == "idioms_after":
        out = {k: merge_consensus(v) for k, v in out.items()}
    return out


def repo_table(data: dict, labelling: str) -> pd.DataFrame:
    lab = merge_codes(data["labels"]) if labelling == "idioms_before" else data["labels"]
    st = PC.prepare(data["steps"], lab, denest=True)
    return merge_consensus(st) if labelling == "idioms_after" else st


def parts(st: pd.DataFrame, proofs: list, M: dict) -> dict:
    """Per-proof adjacent switches ``A`` and matched far expectations ``F`` of rho_wp (``all3`` cells), aligned
    with ``proofs`` (zero for a proof without matched pairs), plus pair counts.  ``M`` belongs to ``st``'s rows."""
    from . import confound as C

    lab = st["consensus"].replace("", None).to_numpy(object)
    pr = C.Pairs(st, lab, M)
    r = C.matched_ratio(pr.switch, pr.lag, pr.cells("all3"), pr.proof, pr.P)
    A0, _, F0, _ = r["_per_proof"]
    pos = pd.Series(np.arange(len(proofs)), index=pd.Index(proofs))
    idx = pos.reindex(pr.proof_ids).to_numpy()
    assert not np.isnan(idx.astype(float)).any(), "pairs outside the proof set"
    A, F = np.zeros(len(proofs)), np.zeros(len(proofs))
    A[idx.astype(int)] = A0
    F[idx.astype(int)] = F0
    return {"A": A, "F": F, "proofs_with_pairs": int(pr.P), "labelled_steps": int(len(pr.rows)),
            "adjacent_pairs": r["n_adjacent"], "adjacent_matched": r["n_adjacent_matched"],
            "coverage": r["coverage"], "adjacent_rate": r["adjacent_rate"], "far_rate_matched": r["far_rate_matched"]}


def paper_proofs(st: pd.DataFrame) -> list:
    """The proofs of the paper's comparison (``projects_compare``, ``annotation_matrix``): 8 or more kept tactics
    and two or more steps with a two-digit consensus code."""
    ps = PC.ProofStats(st, "consensus")
    return sorted(ps.subset(ps.n_tactics >= PC.MIN_TACTICS).ids.tolist())


def nested_shares(steps: pd.DataFrame, rank: pd.Series, proofs: list) -> dict:
    """Share of Mathlib's tactic steps (in ``proofs``) that are nested parents in trace order and in author order."""
    from .case_study import nested_parents

    st = restrict(steps, proofs)
    au = st.assign(step=st.set_index(KEY).index.map(rank).to_numpy()).sort_values(KEY, kind="stable")
    return {"nested_share_trace": float(nested_parents(st).mean()),
            "nested_share_author": float(nested_parents(au).mean())}


def parent_pairs(st: pd.DataFrame) -> dict:
    """Consecutive consensus-labelled steps of ``st`` (in its row order) split by whether the first is a nested
    parent in that order: counts and switch rates."""
    from .case_study import nested_parents

    g = st.assign(_np=nested_parents(st))
    g = g[g["consensus"] != ""]
    nxt = g.groupby("proof_id")["consensus"].shift(-1)
    m = nxt.notna().to_numpy()
    sw = (g["consensus"].to_numpy(object) != nxt.to_numpy(object))[m]
    isn = g["_np"].to_numpy()[m]
    return {"pairs": int(m.sum()), "pairs_from_nested_parent": int(isn.sum()),
            "switch_rate_from_nested_parent": float(sw[isn].mean()) if isn.any() else float("nan"),
            "switch_rate_other": float(sw[~isn].mean()) if (~isn).any() else float("nan")}


def restrict(st: pd.DataFrame, proofs: list) -> pd.DataFrame:
    return st[st["proof_id"].isin(set(proofs))].sort_values(KEY, kind="stable").reset_index(drop=True)


# ----------------------------------------------------------------------------- run


def load_mathlib(steps_path: str, labels_path: str, log=print) -> tuple[pd.DataFrame, pd.DataFrame, pd.Series, dict]:
    from .goal_tree import build_tree

    raw = pd.read_parquet(steps_path, columns=["proof_id", "step", "theorem", "file_path", "tactic", "state_before",
                                               "state_after"])
    raw = raw.assign(proof_id=raw["proof_id"].astype(str), step=pd.to_numeric(raw["step"]).astype("int64"))
    raw = raw[raw["step"] >= 0].drop_duplicates(KEY).sort_values(KEY).reset_index(drop=True)
    for c in ("theorem", "file_path", "tactic", "state_before", "state_after"):
        raw[c] = raw[c].fillna("").astype(str)
    labels = pd.read_parquet(labels_path)
    labels = PC._clean_labels(labels)
    raw = raw[raw["proof_id"].isin(set(labels["proof_id"]))].reset_index(drop=True)
    gaps = raw.groupby("proof_id")["step"].diff().dropna()
    assert (gaps == 1).all(), "steps of a proof must be consecutive"
    T = build_tree(raw, log)
    r = author_rank(T)
    rank = pd.Series(r, index=pd.MultiIndex.from_frame(raw[KEY]))
    same = pd.Series(r == raw.groupby("proof_id").cumcount().to_numpy()).groupby(raw["proof_id"].to_numpy()).all()
    info = {"proofs": int(raw["proof_id"].nunique()), "steps": int(len(raw)),
            "share_proofs_author_equals_trace": float(same.mean()),
            "hypothesis_links": int((T["rule"] == "hypothesis").sum())}
    return raw.drop(columns="state_after"), labels, rank, info


def load_repos(cases_root: Path | None, log=print) -> tuple[dict, str, Path | None]:
    from .annotation_matrix import default_cases_root, extract_cases

    if cases_root is None and default_cases_root():
        cases_root = Path(default_cases_root())
    note = f"repository tables read from {cases_root}"
    tmp = None
    if cases_root is None:
        tmp = Path(tempfile.mkdtemp(prefix="r30repo_"))
        extract_cases(".", "archive/mac-results", tmp, log)
        cases_root = tmp / "results"
        note = "repository tables read with git show from archive/mac-results (not checked out, not changed)"
    out = {}
    for name in REPOS:
        d = PC.load_project(name, Path(cases_root), {})
        if d is not None:
            out[name] = d
    return out, note, tmp


def run(steps=DEFAULT_STEPS, labels=DEFAULT_LABELS, out=DEFAULT_OUT, cases_root=None, *, n_boot: int = N_BOOT,
        seed: int = SEED, log=print) -> dict:
    from . import confound as C

    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    ml_steps, ml_labels, rank, ml_info = load_mathlib(steps, labels, log)
    log(f"Mathlib: {ml_info['proofs']} proofs, author order equals trace in "
        f"{ml_info['share_proofs_author_equals_trace']:.1%} ({time.time() - t0:.0f}s)")
    repos, note, tmp_root = load_repos(Path(cases_root) if cases_root else None, log)
    S: dict = {"n_boot": n_boot, "seed": seed, "mathlib": ml_info, "source_note": note,
               "repos": [r for r in REPOS if r in repos], "absent": [r for r in REPOS if r not in repos],
               "labellings": {}}
    # fixed Mathlib proof set: the trace view's proofs under the paper's rule (two-digit labels)
    ml_proofs = paper_proofs(PC.prepare(ml_steps, ml_labels, denest=True))
    W_ml = boot(len(ml_proofs), n_boot, seed)
    S["mathlib"]["tactic_proofs"] = len(ml_proofs)
    S["mathlib"].update(nested_shares(ml_steps, rank, ml_proofs))
    repo_proofs = {}
    for name, d in repos.items():
        repo_proofs[name] = paper_proofs(PC.prepare(d["steps"], d["labels"], denest=True))
    W_rep = {name: boot(len(p), n_boot, seed + 101 * (k + 1)) for k, (name, p) in enumerate(repo_proofs.items())}
    M_cache: dict = {}
    rows, crow = [], []
    for labelling in LABELLINGS:
        log(f"labelling {labelling}")
        res: dict = {}
        views = mathlib_views(ml_steps, ml_labels, rank, labelling)
        for v in MATHLIB_VIEWS:
            st = restrict(views[v], ml_proofs)
            mk = ("mathlib", v)                  # the rows of a view are the same in every labelling
            if mk not in M_cache:
                M_cache[mk] = C.build_matrices(st, log=lambda *_: None)
            p = parts(st, ml_proofs, M_cache[mk])
            if labelling == "msc2" and v == "author_same_steps":
                S["mathlib"]["author_same_steps_pairs"] = parent_pairs(st)
            res[v] = {**p, **summarise(p["A"], p["F"], W_ml), "proofs": len(ml_proofs)}
            log(f"  {v}: rho_wp {res[v]['rho']:.3f} {res[v]['ci']}")
        for name, d in repos.items():
            st = restrict(repo_table(d, labelling), repo_proofs[name])
            mk = (name,)
            if mk not in M_cache:
                M_cache[mk] = C.build_matrices(st, log=lambda *_: None)
            p = parts(st, repo_proofs[name], M_cache[mk])
            res[name] = {**p, **summarise(p["A"], p["F"], W_rep[name]), "proofs": len(repo_proofs[name])}
            log(f"  {name}: rho_wp {res[name]['rho']:.3f} {res[name]['ci']}")
        # pooled six, and the human-written and AI-written repositories pooled apart (same resamples)
        pools = {"pooled": list(repos),
                 "pooled_human": [n for n in repos if PC.AUTHORSHIP.get(n) == "human"],
                 "pooled_ai": [n for n in repos if PC.AUTHORSHIP.get(n) == "AI"]}
        for key, members in pools.items():
            if not members:
                continue
            A0 = sum(res[n]["A"].sum() for n in members)
            F0 = sum(res[n]["F"].sum() for n in members)
            Ab = sum(W_rep[n] @ res[n]["A"] for n in members)
            Fb = sum(W_rep[n] @ res[n]["F"] for n in members)
            res[key] = {"rho": float(A0 / F0), "ci": interval(Ab / Fb), "_boot": Ab / Fb,
                        "proofs": int(sum(len(repo_proofs[n]) for n in members)),
                        "adjacent_matched": int(sum(res[n]["adjacent_matched"] for n in members)),
                        "adjacent_pairs": int(sum(res[n]["adjacent_pairs"] for n in members))}
        pool_keys = [k for k in pools if k in res]
        # contrasts
        con: dict = {}
        for base in MATHLIB_VIEWS:
            b0, v0 = res[base]["_boot"], res[base]["rho"]
            for t in MATHLIB_VIEWS + list(repos) + pool_keys:
                if t == base:
                    continue
                c = contrast(res[t]["_boot"], res[t]["rho"], b0, v0)
                c["paired"] = t in MATHLIB_VIEWS
                con[f"{t}|{base}"] = c
                crow.append({"labelling": labelling, "table": t, "against": base, **{
                    k: (c[k] if not isinstance(c[k], list) else None) for k in ("ratio", "difference", "paired")},
                    "ratio_lo": c["ratio_ci"][0], "ratio_hi": c["ratio_ci"][1],
                    "difference_lo": c["difference_ci"][0], "difference_hi": c["difference_ci"][1]})
        for t, r in res.items():
            rows.append({"labelling": labelling, "table": t,
                         "name": VIEW_NAMES.get(t, PC.NAMES.get(t, POOL_NAMES.get(t, t))),
                         "proofs": r.get("proofs"), "proofs_with_pairs": r.get("proofs_with_pairs"),
                         "labelled_steps": r.get("labelled_steps"), "adjacent_pairs": r.get("adjacent_pairs"),
                         "adjacent_matched": r.get("adjacent_matched"), "coverage": r.get("coverage"),
                         "rho_wp": r["rho"], "rho_wp_lo": r["ci"][0], "rho_wp_hi": r["ci"][1]})
        S["labellings"][labelling] = {
            "rho": {t: {k: v for k, v in r.items() if not k.startswith("_") and k not in ("A", "F")}
                    for t, r in res.items()},
            "contrasts": con}
        log(f"  pooled: {res['pooled']['rho']:.3f} {res['pooled']['ci']} ({time.time() - t0:.0f}s)")
    pd.DataFrame(rows).to_csv(out / "rho.csv", index=False)
    pd.DataFrame(crow).to_csv(out / "contrasts.csv", index=False)
    S["seconds"] = time.time() - t0
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    if tmp_root is not None:
        shutil.rmtree(tmp_root, ignore_errors=True)
    return S


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, np.integer):
        return int(o)
    if isinstance(o, np.floating):
        return float(o)
    if isinstance(o, np.ndarray):
        return o.tolist()
    return o


def _ci(c) -> str:
    return f"[{c[0]:.3f}, {c[1]:.3f}]"


def markdown(S: dict) -> str:
    L = ["# Research repositories against Mathlib in rho_wp, Mathlib in both step orders", "",
         f"{S['source_note']}. Mathlib: `data/repro/pilot_steps.parquet` and `pilot_judge_labels.parquet`, "
         f"{S['mathlib']['tactic_proofs']} proofs with 8 or more kept tactics and two or more "
         f"consensus-labelled steps in trace order (the fixed Mathlib set); "
         f"author order equals the trace in {S['mathlib']['share_proofs_author_equals_trace']:.1%} of proofs. "
         f"Nested parents dropped: {S['mathlib'].get('nested_share_trace', float('nan')):.1%} of Mathlib steps in "
         f"trace order, {S['mathlib'].get('nested_share_author', float('nan')):.1%} in author order. "
         f"In author order with all steps kept, consecutive consensus-labelled steps whose first step is a nested "
         f"parent switch area at rate {S['mathlib']['author_same_steps_pairs']['switch_rate_from_nested_parent']:.3f} "
         f"({S['mathlib']['author_same_steps_pairs']['pairs_from_nested_parent']} pairs), other consecutive pairs at "
         f"{S['mathlib']['author_same_steps_pairs']['switch_rate_other']:.3f}. "
         f"{S['n_boot']} proof resamples, seed {S['seed']}. Of the six repositories, missing: "
         f"{', '.join(S['absent']) or 'none'} (the Riemann hypothesis repository has StepFun labels only and is "
         f"not part of this comparison).", ""]
    for lab, d in S["labellings"].items():
        L += [f"## Labelling `{lab}`", "",
              "| table | proofs | adjacent matched | rho_wp | / Mathlib trace | / Mathlib author (extractor rule) |",
              "|---|---|---|---|---|---|"]
        for t, r in d["rho"].items():
            c1 = d["contrasts"].get(f"{t}|trace")
            c2 = d["contrasts"].get(f"{t}|author_extractor")
            s1 = f"{c1['ratio']:.3f} {_ci(c1['ratio_ci'])}" if c1 else "1"
            s2 = f"{c2['ratio']:.3f} {_ci(c2['ratio_ci'])}" if c2 else "1"
            L.append(f"| {VIEW_NAMES.get(t, PC.NAMES.get(t, POOL_NAMES.get(t, t)))} | {r.get('proofs')} | "
                     f"{r.get('adjacent_matched')} | {r['rho']:.3f} {_ci(r['ci'])} | {s1} | {s2} |")
        L.append("")
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--cases-root", default=None,
                    help="folder holding cases/<project> and pfr/ (default: data/repro/case_labels/results, else "
                         "read archive/mac-results with git show)")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--n-boot", type=int, default=N_BOOT)
    ap.add_argument("--seed", type=int, default=SEED)
    a = ap.parse_args(argv)
    run(a.steps, a.labels, a.out, a.cases_root, n_boot=a.n_boot, seed=a.seed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
