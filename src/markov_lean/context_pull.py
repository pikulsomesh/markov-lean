"""Context pull: does a labeller give the same goal the area of the proof around it?

``python -m markov_lean.context_pull [--labels ...] [--steps ...] [--out ...]``

The two Claude judges label every sampled step of a proof in one request, so a judge reads each goal
with the rest of the proof in view. If that view pulls a goal's label toward the area of the
surrounding proof, labels form runs for a reason that has nothing to do with the goals, which is one
way the within-proof order effect could arise. This module measures that pull where the goal text is
held fixed: the same goal *target* (the statement after the turnstile, without the hypotheses above
it) appears in several Mathlib proofs whose surroundings lie in different areas.

Definitions (every quantity in the report uses these):

* **Target** of a step: the focused (first) goal of its ``state_before``, from its turnstile line to
  the end of the goal block, with the turnstile and runs of white space removed. Targets shorter
  than ``--min-chars`` characters (default 16) are left out, because short ones (``False``,
  ``a = b``) say little about the area.
* **Shared target**: a target that occurs in two or more proofs among the judged steps. A **cell** is
  one (target, proof) pair; a proof can hold the target at several steps.
* **Context** of a proof, three measures (an MSC 2020 two-digit code, or none):
  ``file`` the area of the proof's Mathlib file (``configs/premise_msc.yaml``, glue folders kept),
  which involves no judge; ``rest`` the most common consensus label among the proof's other
  labelled steps (steps holding the target in question are left out; ties give none);
  ``proof`` the proof-level label (``step = -1``) where both judges agree.
* **Share** ``s(p, a)``: in cell ``(t, p)``, the share of a labeller's labels that equal area ``a``.
* **Pull** at target ``t``: over each context area ``a`` held by at least one cell of ``t`` when the
  cells of ``t`` hold two or more different contexts, the mean share of ``a`` in cells whose
  context is ``a`` minus the mean share of ``a`` in cells whose context is another area; then the
  mean over those areas. The headline pull is the mean over targets (each target weighs the same).
  If a labeller's answer depended only on the target, every cell of a target would have the same
  shares and the pull would be 0, whatever the areas. The pull is in percentage points.
* **Own share** and **other share**: the mean share of a cell's own context area, and of the other
  context areas present at its target.
* **Agreement**: for two cells of the same target in different proofs, the chance that a label drawn
  from one equals a label drawn from the other, ``sum_a s(p, a) s(q, a)``, averaged over pairs with
  different contexts and, separately, pairs with the same context.

Labellers: Haiku and Sonnet step labels, their consensus (steps where they agree, so a selected
subset), the paper's goal-only classifier (``LinearSVC`` on the tokens of one whole goal state,
hypotheses included, trained on consensus labels and cross-fitted by Mathlib file so a model never
saw the step's file; it reads no other step, so any pull it shows comes from the hypotheses and the
rest of that one state), and the judge-free goal-constants labeller (the area of the declarations a
goal mentions). Optional extra label files add other judges; a file with two runs of one judge, such
as the Step judge batched and one goal per call (``#batched``, ``#one_goal_bare``), is compared on the
cells both runs labelled.

Uncertainty: 95% percentile intervals from 2,000 bootstrap resamples of targets (the plan's unit),
and, as a check, of connected components of the bipartite target-proof graph (targets that share a
proof resampled together). Differences between labellers use the same resamples on the targets both
labelled.
"""
from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import numpy as np
import pandas as pd

from .bridges import read_table
HAIKU, SONNET = "claude-haiku-5-5", "claude-sonnet-5-5"

DEFAULT_LABELS = "data/repro/pilot_judge_labels.parquet"
DEFAULT_STEPS = "data/repro/pilot_steps.parquet"
DEFAULT_CONSTANTS = "results/goal-constants/pilot_labels.parquet"
DEFAULT_OUT = "results/robustness/context_pull"
DEFAULT_FIGURES = "paper/figures"
KEY = ["proof_id", "step"]
CONTEXTS = ("file", "rest", "proof")
CONTEXT_NAME = {"file": "Mathlib file area (judge-free)", "rest": "other steps' consensus area",
                "proof": "proof-level consensus label"}
LABELLER_NAME = {"haiku": "Haiku", "sonnet": "Sonnet", "consensus": "consensus (both agree)",
                 "classifier": "goal-only classifier", "constants": "goal-constants (judge-free)",
                 "constants_target": "goal-constants, target only (check: 0 by design)"}


# --------------------------------------------------------------------------- targets


def focused_target(state) -> str:
    """Target of the first goal block of a LeanDojo state, turnstile and extra white space removed."""
    if not isinstance(state, str):
        return ""
    t = state.strip()
    if not t or t == "no goals":
        return ""
    for block in t.split("\n\n"):
        lines = block.split("\n")
        k = next((i for i, line in enumerate(lines) if line.startswith("⊢")), None)
        if k is not None:
            body = "\n".join(lines[k:])[1:]
            return re.sub(r"\s+", " ", body).strip()
    return ""


def full_state_key(state) -> str:
    """The whole first goal block (hypotheses and target), white space normalised."""
    if not isinstance(state, str):
        return ""
    t = state.strip()
    if not t or t == "no goals":
        return ""
    for block in t.split("\n\n"):
        if any(line.startswith("⊢") for line in block.split("\n")):
            return re.sub(r"\s+", " ", block).strip()
    return ""


# --------------------------------------------------------------------------- loading


def load(labels: str, steps: str, constants: str | None, log=print) -> pd.DataFrame:
    """Judged steps with both judges' labels, consensus, file and proof-level contexts and targets."""
    st = read_table(steps)[["proof_id", "step", "file_path", "state_before"]].copy()
    st["proof_id"] = st.proof_id.astype(str)
    st["step"] = pd.to_numeric(st.step).astype("int64")
    st = st.drop_duplicates(KEY)
    raw = read_table(labels)
    raw = raw.assign(proof_id=raw.proof_id.astype(str), step=pd.to_numeric(raw.step).astype("int64"),
                     msc=raw.msc.astype(str).str.zfill(2), judge=raw.judge.astype(str))
    lab = {}
    for name, j in (("haiku", HAIKU), ("sonnet", SONNET)):
        d = raw[raw.judge == j].drop_duplicates(KEY)
        lab[name] = d[d.step >= 0][KEY + ["msc"]].rename(columns={"msc": name})
        lab[f"proof_{name}"] = d[d.step < 0][["proof_id", "msc"]].rename(columns={"msc": f"proof_{name}"})
    st = st.merge(lab["haiku"], on=KEY, how="left").merge(lab["sonnet"], on=KEY, how="left")
    st = st[st.haiku.notna() | st.sonnet.notna()].copy()
    st["consensus"] = st.haiku.where(st.haiku == st.sonnet)
    pr = lab["proof_haiku"].merge(lab["proof_sonnet"], on="proof_id", how="outer")
    pr["ctx_proof"] = pr.proof_haiku.where(pr.proof_haiku == pr.proof_sonnet)
    st = st.merge(pr[["proof_id", "ctx_proof"]], on="proof_id", how="left")
    from .premise_areas import AreaMap

    amap = AreaMap.load()
    files = st.drop_duplicates("proof_id").set_index("proof_id").file_path
    st["ctx_file"] = st.proof_id.map(files.map(lambda f: amap.area(f, glue=True) if isinstance(f, str) else None))
    if constants and Path(constants).exists():
        c = read_table(constants)[["proof_id", "step", "const_main", "const_target"]].copy()
        c = c.assign(proof_id=c.proof_id.astype(str), step=pd.to_numeric(c.step).astype("int64"))
        for src, dst in (("const_main", "constants"), ("const_target", "constants_target")):
            c[dst] = [str(v).zfill(2) if isinstance(v, str) and v.strip() else None for v in c[src]]
        st = st.merge(c[KEY + ["constants", "constants_target"]], on=KEY, how="left")
    else:
        st["constants"] = st["constants_target"] = None
    st["target"] = st.state_before.map(focused_target)
    st["full_state"] = st.state_before.map(full_state_key)
    log(f"{len(st):,} judged steps in {st.proof_id.nunique():,} proofs; consensus on {st.consensus.notna().sum():,}")
    return st.sort_values(KEY).reset_index(drop=True)


def add_classifier(st: pd.DataFrame, seed: int, log=print) -> pd.DataFrame:
    """The paper's goal-only classifier for every judged step (trained on consensus rows, cross-fitted by file)."""
    from .context_free import count_matrix, crossfit, file_folds, full_tokens

    texts = st.state_before.fillna("").astype(str).tolist()
    X = count_matrix(texts, full_tokens)
    codes, names = pd.factorize(st.consensus.fillna("").astype(str))
    y = np.where(st.consensus.notna().to_numpy(), codes, -1)
    fold = file_folds(st.file_path.fillna("").astype(str).to_numpy(), 5, seed)
    pred = crossfit(X, y, fold, seed=seed)
    ok = y >= 0
    log(f"  goal-only classifier accuracy on consensus steps {(pred[ok] == y[ok]).mean():.3f}")
    lab = np.full(len(y), None, dtype=object)
    lab[pred >= 0] = np.asarray(names, dtype=object)[pred[pred >= 0]]
    return st.assign(classifier=lab)


def add_extra(st: pd.DataFrame, path: str, log=print) -> list[str]:
    """Merge every judge of an extra label file as a labeller column ``x:<judge>``; returns the new columns."""
    d = read_table(path)
    d = d.assign(proof_id=d.proof_id.astype(str), step=pd.to_numeric(d.step).astype("int64"))
    d = d[d.step >= 0]
    cols = []
    for j, g in d.groupby(d.judge.astype(str)):
        col = f"x:{j}"
        g = g.drop_duplicates(KEY)[KEY + ["msc"]].rename(columns={"msc": col})
        g[col] = g[col].astype(str).str.zfill(2)
        st[col] = st[KEY].merge(g, on=KEY, how="left")[col].to_numpy()
        cols.append(col)
        log(f"  {col}: {st[col].notna().sum():,} judged steps")
    return cols


# --------------------------------------------------------------------------- shared targets and contexts


def shared(st: pd.DataFrame, key: str, min_chars: int) -> pd.DataFrame:
    """Steps whose ``key`` text (target or whole state) occurs in two or more proofs."""
    d = st[st[key].str.len() >= min_chars]
    n = d.groupby(key).proof_id.nunique()
    d = d[d[key].isin(n[n >= 2].index)].copy()
    d["tid"] = pd.factorize(d[key])[0]
    return d


def rest_context(st: pd.DataFrame, sh: pd.DataFrame, key: str) -> pd.Series:
    """Leave-this-target-out most common consensus area of each (target, proof) cell (ties: none)."""
    cons = st.dropna(subset=["consensus"])
    counts = cons.groupby(["proof_id", "consensus"]).size()
    own = sh.dropna(subset=["consensus"]).groupby(["tid", "proof_id", "consensus"]).size()
    out = {}
    for (tid, pid), _ in sh.groupby(["tid", "proof_id"]):
        c = counts.loc[pid].copy() if pid in counts.index.get_level_values(0) else pd.Series(dtype=float)
        if (tid, pid) in own.index.droplevel(2):
            sub = own.loc[(tid, pid)]
            c = c.sub(sub, fill_value=0)
        c = c[c > 0].sort_values(ascending=False)
        if len(c) == 0 or (len(c) > 1 and c.iloc[0] == c.iloc[1]):
            out[(tid, pid)] = None
        else:
            out[(tid, pid)] = c.index[0]
    return pd.Series(out, dtype=object)


# --------------------------------------------------------------------------- per-target statistics


def target_stats(sh: pd.DataFrame, lab: str, ctx: pd.Series) -> pd.DataFrame:
    """One row per target with two or more contexts among the cells ``lab`` labelled.

    ``ctx`` maps (tid, proof_id) to a context area (or None)."""
    d = sh[["tid", "proof_id", lab]].dropna(subset=[lab])
    if d.empty:
        return pd.DataFrame()
    shares = d.groupby(["tid", "proof_id"])[lab].value_counts(normalize=True)
    rows = []
    for tid, g in shares.groupby(level=0):
        cells = {}
        for (_, pid, a), v in g.items():
            cells.setdefault(pid, {})[a] = v
        cx = {p: ctx.get((tid, p)) for p in cells}
        cx = {p: c for p, c in cx.items() if isinstance(c, str)}
        areas = sorted(set(cx.values()))
        if len(areas) < 2:
            continue
        diffs = []
        for a in areas:
            inn = [cells[p].get(a, 0.0) for p, c in cx.items() if c == a]
            out = [cells[p].get(a, 0.0) for p, c in cx.items() if c != a]
            diffs.append(np.mean(inn) - np.mean(out))
        own = np.mean([cells[p].get(c, 0.0) for p, c in cx.items()])
        oth = np.mean([np.mean([cells[p].get(a, 0.0) for a in areas if a != c]) for p, c in cx.items()])
        ps = list(cx)
        agr_d, agr_s = [], []
        for i in range(len(ps)):
            for j in range(i + 1, len(ps)):
                si, sj = cells[ps[i]], cells[ps[j]]
                v = sum(si[a] * sj.get(a, 0.0) for a in si)
                (agr_s if cx[ps[i]] == cx[ps[j]] else agr_d).append(v)
        rows.append({"tid": tid, "pull": float(np.mean(diffs)), "own": float(own), "other": float(oth),
                     "agree_diff": float(np.mean(agr_d)), "agree_same": float(np.mean(agr_s)) if agr_s else np.nan,
                     "cells": len(cx), "areas": len(areas), "steps": int(d[d.tid == tid].shape[0])})
    return pd.DataFrame(rows)


# --------------------------------------------------------------------------- bootstrap


def components(sh: pd.DataFrame) -> pd.Series:
    """Connected component of each target in the bipartite target-proof graph."""
    parent: dict = {}

    def find(x):
        while parent.setdefault(x, x) != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    for tid, pid in sh[["tid", "proof_id"]].drop_duplicates().itertuples(index=False):
        a, b = find(("t", tid)), find(("p", pid))
        if a != b:
            parent[a] = b
    tids = sh.tid.unique()
    return pd.Series([find(("t", t)) for t in tids], index=tids)


class Resampler:
    """Bootstrap weights over targets, or over target-proof components, shared by every statistic."""

    def __init__(self, tids: np.ndarray, comp: pd.Series | None, n_boot: int, seed: int):
        rng = np.random.default_rng(seed)
        self.tids = np.asarray(tids)
        if comp is None:
            idx = np.arange(len(self.tids))
            self.W = np.stack([np.bincount(rng.integers(0, len(idx), len(idx)), minlength=len(idx))
                               for _ in range(n_boot)]).astype(float)
        else:
            cid, uniq = pd.factorize(comp.reindex(self.tids).to_numpy())
            draws = np.stack([np.bincount(rng.integers(0, len(uniq), len(uniq)), minlength=len(uniq))
                              for _ in range(n_boot)]).astype(float)
            self.W = draws[:, cid]
        self.pos = {t: i for i, t in enumerate(self.tids)}

    def mean_ci(self, tids, values) -> tuple[float, list[float]]:
        tids, values = np.asarray(tids), np.asarray(values, dtype=float)
        ok = ~np.isnan(values)
        tids, values = tids[ok], values[ok]
        if len(values) == 0:
            return float("nan"), [float("nan"), float("nan")]
        cols = np.array([self.pos[t] for t in tids])
        W = self.W[:, cols]
        den = W.sum(1)
        bs = (W @ values)[den > 0] / den[den > 0]
        return float(values.mean()), [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]


def summarise(ts: pd.DataFrame, R: Resampler) -> dict:
    out = {"targets": int(len(ts)), "cells": int(ts.cells.sum()) if len(ts) else 0,
           "steps": int(ts.steps.sum()) if len(ts) else 0}
    for k in ("pull", "own", "other", "agree_diff", "agree_same"):
        if len(ts):
            out[k], out[f"{k}_ci"] = R.mean_ci(ts.tid, ts[k])
    if len(ts):
        both = ts.dropna(subset=["agree_same"])
        out["agree_gap"], out["agree_gap_ci"] = R.mean_ci(both.tid, both.agree_same - both.agree_diff)
        out["agree_gap_targets"] = int(len(both))
    return out


def paired(a: pd.DataFrame, b: pd.DataFrame, R: Resampler, col: str = "pull") -> dict:
    m = a[["tid", col]].merge(b[["tid", col]], on="tid", suffixes=("_a", "_b"))
    if m.empty:
        return {"targets": 0}
    d, ci = R.mean_ci(m.tid, m[f"{col}_a"] - m[f"{col}_b"])
    va, cia = R.mean_ci(m.tid, m[f"{col}_a"])
    vb, cib = R.mean_ci(m.tid, m[f"{col}_b"])
    return {"targets": int(len(m)), "a": va, "a_ci": cia, "b": vb, "b_ci": cib, "diff": d, "diff_ci": ci}


# --------------------------------------------------------------------------- run


def context_maps(st: pd.DataFrame, sh: pd.DataFrame, key: str) -> dict[str, pd.Series]:
    cells = sh[["tid", "proof_id"]].drop_duplicates()
    pf = st.drop_duplicates("proof_id").set_index("proof_id")
    out = {}
    for c in ("file", "proof"):
        v = [x if isinstance(x, str) else None for x in cells.proof_id.map(pf[f"ctx_{c}"])]
        out[c] = pd.Series(v, index=pd.MultiIndex.from_frame(cells), dtype=object)
    out["rest"] = rest_context(st, sh, key)
    return out


def analyse(st: pd.DataFrame, key: str, min_chars: int, labellers: list[str], pairs: list[tuple[str, str]], *,
            n_boot: int, seed: int, log=print) -> dict:
    sh = shared(st, key, min_chars)
    S = {"key": key, "min_chars": min_chars, "shared_targets": int(sh.tid.nunique()),
         "shared_steps": int(len(sh)), "shared_proofs": int(sh.proof_id.nunique())}
    comp = components(sh)
    S["components"] = int(comp.nunique())
    S["largest_component_targets"] = int(comp.value_counts().max()) if len(comp) else 0
    ctx = context_maps(st, sh, key)
    tids = np.sort(sh.tid.unique())
    R = {"target": Resampler(tids, None, n_boot, seed), "component": Resampler(tids, comp, n_boot, seed + 1)}
    res, per = {}, {}
    for c in CONTEXTS:
        nctx = sh[["tid", "proof_id"]].drop_duplicates()
        nctx = nctx.assign(c=[ctx[c].get((t, p)) for t, p in nctx.itertuples(index=False)])
        nctx = nctx[nctx.c.map(lambda x: isinstance(x, str))]
        k = nctx.groupby("tid").c.nunique()
        S[f"targets_two_contexts_{c}"] = int((k >= 2).sum())
        S[f"steps_two_contexts_{c}"] = int(sh[sh.tid.isin(k[k >= 2].index)].shape[0])
        for lab in labellers:
            ts = target_stats(sh, lab, ctx[c])
            per[(c, lab)] = ts
            res[f"{c}|{lab}"] = {u: summarise(ts, r) for u, r in R.items()}
        for a, b in pairs:
            if (c, a) in per and (c, b) in per and len(per[(c, a)]) and len(per[(c, b)]):
                res[f"{c}|{a}-{b}"] = {u: paired(per[(c, a)], per[(c, b)], r) for u, r in R.items()}
    S["results"] = res
    # where does the pull toward the judges' reading of the rest of the proof come from?  Split the rest-context
    # targets by whether the proofs' file areas differ too (content visibly differs) or not (same file area, or a
    # file area for only one of them: the judges read proofs of one library area differently)
    file_t = set(per[("file", labellers[0])].tid) if len(per.get(("file", labellers[0]), [])) else set()
    split = {}
    for name, keep in (("file areas differ too", lambda t: t in file_t), ("file areas do not differ", lambda t: t not in file_t)):
        block = {}
        for lab in labellers:
            ts = per[("rest", lab)]
            if len(ts):
                block[lab] = summarise(ts[ts.tid.map(keep)], R["target"])
        for a, b in pairs:
            ta, tb = per[("rest", a)], per[("rest", b)]
            if len(ta) and len(tb):
                block[f"{a}-{b}"] = paired(ta[ta.tid.map(keep)], tb[tb.tid.map(keep)], R["target"])
        split[name] = block
    S["rest_split"] = split
    log(f"  {key} (>= {min_chars} chars): {S['shared_targets']:,} shared, file-context targets "
        f"{S['targets_two_contexts_file']}, rest {S['targets_two_contexts_rest']}")
    return S, per


def pct(v) -> str:
    return "n.e." if v is None or (isinstance(v, float) and np.isnan(v)) else f"{100 * v:.1f}"


def ci_s(c) -> str:
    return "" if not c or any(np.isnan(x) for x in c) else f" [{100 * c[0]:.1f}, {100 * c[1]:.1f}]"


def markdown(S: dict) -> str:
    M = S["main"]
    L = ["# Context pull: the same goal target in proofs of different areas", "",
         f"Inputs: `{S['labels']}`, `{S['steps']}`, `{S['constants']}`"
         + "".join(f", `{e}`" for e in S["extra"]) + f". {S['n_judged']:,} judged steps of {S['n_proofs']:,} proofs. "
         f"{S['n_boot']} bootstrap resamples, seed {S['seed']}. No API call.", "",
         "Pull = within a target, the share of an area among labels of proofs whose context is that area, minus its "
         "share among proofs whose context is another area, averaged over the areas present and then over targets "
         "(each target weighs the same). A labeller that answers from the target alone has pull 0. All numbers are "
         "percentage points, with 95% intervals from resampling targets. Definitions are in the module docstring "
         "(`src/markov_lean/context_pull.py`).", "",
         "## Shared targets", "",
         f"- Targets of {M['min_chars']}+ characters on judged steps that occur in 2+ proofs: {M['shared_targets']:,} "
         f"({M['shared_steps']:,} steps, {M['shared_proofs']:,} proofs).",
         f"- With two or more different contexts among their proofs: file area {M['targets_two_contexts_file']:,} "
         f"targets ({M['steps_two_contexts_file']:,} steps); other steps' consensus area "
         f"{M['targets_two_contexts_rest']:,} ({M['steps_two_contexts_rest']:,}); proof-level label "
         f"{M['targets_two_contexts_proof']:,} ({M['steps_two_contexts_proof']:,}).",
         f"- Target-proof graph: {M['components']:,} connected components; the largest holds "
         f"{M['largest_component_targets']} targets.", ""]
    for c in CONTEXTS:
        L += [f"## Context: {CONTEXT_NAME[c]}", "",
              "| labeller | targets | steps | pull [CI] | own share [CI] | other share [CI] | agreement, different contexts [CI] | pull CI by components |",
              "|---|---|---|---|---|---|---|---|"]
        for lab in S["labellers"]:
            r = M["results"].get(f"{c}|{lab}")
            if not r or not r["target"].get("targets"):
                continue
            t, k = r["target"], r["component"]
            L.append(f"| {S['names'].get(lab, lab)} | {t['targets']} | {t['steps']} | {pct(t['pull'])}{ci_s(t['pull_ci'])} | "
                     f"{pct(t['own'])}{ci_s(t['own_ci'])} | {pct(t['other'])}{ci_s(t['other_ci'])} | "
                     f"{pct(t['agree_diff'])}{ci_s(t['agree_diff_ci'])} | {ci_s(k['pull_ci']).strip()} |")
        L += ["", "Paired differences in pull (same targets, same resamples):", "",
              "| comparison | targets | pull a [CI] | pull b [CI] | a minus b [CI] |", "|---|---|---|---|---|"]
        for a, b in S["pairs"]:
            r = M["results"].get(f"{c}|{a}-{b}")
            if not r or not r["target"].get("targets"):
                continue
            t = r["target"]
            L.append(f"| {S['names'].get(a, a)} minus {S['names'].get(b, b)} | {t['targets']} | {pct(t['a'])}{ci_s(t['a_ci'])} | "
                     f"{pct(t['b'])}{ci_s(t['b_ci'])} | {pct(t['diff'])}{ci_s(t['diff_ci'])} |")
        L.append("")
    if M.get("rest_split"):
        L += ["## Where the pull toward the other steps' area comes from", "",
              "The targets with two or more other-steps contexts, split by whether the proofs' Mathlib file areas differ "
              "too (the goal content visibly differs) or not (same file area, or a file area for only one proof: the "
              "judges read proofs of one library area differently).", "",
              "| labeller | subset | targets | pull [CI] | minus goal-only classifier [CI] |", "|---|---|---|---|---|"]
        for name, block in M["rest_split"].items():
            for lab in S["labellers"]:
                t = block.get(lab)
                if not t or not t.get("targets"):
                    continue
                d = block.get(f"{lab}-classifier", {})
                dd = f"{pct(d['diff'])}{ci_s(d['diff_ci'])}" if d.get("targets") else ""
                L.append(f"| {S['names'].get(lab, lab)} | {name} | {t['targets']} | {pct(t['pull'])}{ci_s(t['pull_ci'])} | {dd} |")
        L.append("")
    L += ["## Agreement on the same target: proofs in the same context against different contexts", "",
          "Targets that have both kinds of pair (file-area context). Agreement is the chance that a label drawn from one "
          "proof's cell equals one drawn from the other's.", "",
          "| labeller | targets | same context minus different contexts [CI] |", "|---|---|---|"]
    for lab in S["labellers"]:
        r = M["results"].get(f"file|{lab}")
        if r and r["target"].get("agree_gap_targets"):
            t = r["target"]
            L.append(f"| {S['names'].get(lab, lab)} | {t['agree_gap_targets']} | {pct(t['agree_gap'])}{ci_s(t['agree_gap_ci'])} |")
    L += ["", "## Sensitivity", ""]
    for name, V in S["sensitivity"].items():
        L += [f"### {name}", "",
              f"Shared: {V['shared_targets']:,} targets ({V['shared_steps']:,} steps); with two or more file-area "
              f"contexts {V['targets_two_contexts_file']}, with two or more rest contexts {V['targets_two_contexts_rest']}.", "",
              "| labeller | context | targets | pull [CI] |", "|---|---|---|---|"]
        for c in ("file", "rest"):
            for lab in S["labellers"]:
                r = V["results"].get(f"{c}|{lab}")
                if r and r["target"].get("targets"):
                    t = r["target"]
                    L.append(f"| {S['names'].get(lab, lab)} | {c} | {t['targets']} | {pct(t['pull'])}{ci_s(t['pull_ci'])} |")
        L.append("")
    return "\n".join(L) + "\n"


def draw(S: dict, out: Path, figures) -> None:
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D

    from . import style

    M = S["main"]["results"]
    labs = [lab for lab in S["fig_labellers"] if M.get(f"file|{lab}", {}).get("target", {}).get("targets")]
    short = {"haiku": "Haiku", "sonnet": "Sonnet", "consensus": "consensus", "classifier": "goal-only\nclassifier",
             "constants": "goal\nconstants"}
    role = {"haiku": "result", "sonnet": "result", "consensus": "secondary", "classifier": "control",
            "constants": "context"}
    y = np.arange(len(labs))[::-1]

    def point(ax, r, yy, lab, filled):
        if not r or not r.get("targets"):
            return
        col, mk = style.ROLE[role.get(lab, "baseline")]
        v, ci = 100 * r["pull"], [100 * x for x in r["pull_ci"]]
        ax.errorbar(v, yy, xerr=[[v - ci[0]], [ci[1] - v]], fmt=mk, color=col, ms=5, capsize=2,
                    mfc=col if filled else "white")

    legend_handles = [Line2D([], [], marker="o", color=style.COLORS["gray_dark"], ls=""),
                      Line2D([], [], marker="o", color=style.COLORS["gray_dark"], mfc="white", ls="")]
    with style.context():
        fig, axes = plt.subplots(1, 2, figsize=(style.TEXT_WIDTH, 2.7), layout="constrained", sharey=True)
        ax = axes[0]
        for k, lab in enumerate(labs):
            point(ax, M.get(f"file|{lab}", {}).get("target"), y[k] + 0.15, lab, True)
            point(ax, M.get(f"rest|{lab}", {}).get("target"), y[k] - 0.15, lab, False)
        ax.axvline(0, **style.REFERENCE_LINE)
        ax.set_yticks(y, [short.get(lab, lab) for lab in labs])
        ax.set_xlabel("pull toward the proof's area (points)")
        ax.legend(legend_handles, ["context: file area", "other steps"], frameon=False, loc="lower center",
                  bbox_to_anchor=(0.5, 0.98), ncol=2, handletextpad=0.2, columnspacing=1.0, borderaxespad=0.0)
        ax = axes[1]
        split = S["main"].get("rest_split", {})
        names = list(split)
        for k, lab in enumerate(labs):
            for dy, name, filled in ((0.15, names[0], True), (-0.15, names[1], False)):
                point(ax, split[name].get(lab), y[k] + dy, lab, filled)
        ax.axvline(0, **style.REFERENCE_LINE)
        ax.set_xlabel("pull toward other steps' area (points)")
        ax.legend(legend_handles, ["file areas differ", "do not differ"], frameon=False, loc="lower center",
                  bbox_to_anchor=(0.5, 0.98), ncol=2, handletextpad=0.2, columnspacing=1.0, borderaxespad=0.0)
        style.panel_labels(axes, xs=[-0.36, -0.06], y=1.02)
    style.save(fig, out / "context_pull")
    style.check(fig, out / "context_pull")
    if figures:
        style.save(fig, Path(figures) / "fig_context_pull", png=False)
    plt.close(fig)


def _jsonable(o):
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating, float)):
        return None if np.isnan(o) else float(o)
    return o


def run(labels=DEFAULT_LABELS, steps=DEFAULT_STEPS, constants=DEFAULT_CONSTANTS, out=DEFAULT_OUT,
        figures=DEFAULT_FIGURES, extra: list[str] | None = None, *, min_chars: int = 16, n_boot: int = 2000,
        seed: int = 0, classifier: bool = True, log=print) -> dict:
    t0 = time.time()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    st = load(labels, steps, constants, log)
    labellers = ["haiku", "sonnet", "consensus"]
    if classifier:
        st = add_classifier(st, seed, log)
        labellers.append("classifier")
    if st.constants.notna().any():
        labellers += ["constants", "constants_target"]
    pairs = [("haiku", "classifier"), ("sonnet", "classifier"), ("consensus", "classifier"), ("haiku", "constants"),
             ("sonnet", "constants"), ("classifier", "constants"), ("haiku", "sonnet")]
    names = dict(LABELLER_NAME)
    for e in extra or []:
        cols = add_extra(st, e, log)
        labellers += cols
        for c in cols:
            names[c] = c[2:].replace("nim/", "")
        batched = [c for c in cols if c.endswith("#batched")]
        for c in cols:
            if batched and c not in batched:
                pairs.append((batched[0], c))
    pairs = [(a, b) for a, b in pairs if a in labellers and b in labellers]
    S = {"labels": str(labels), "steps": str(steps), "constants": str(constants), "extra": list(extra or []),
         "n_judged": int(len(st)), "n_proofs": int(st.proof_id.nunique()), "n_boot": n_boot, "seed": seed,
         "labellers": labellers, "pairs": pairs, "names": names,
         "fig_labellers": [x for x in ("haiku", "sonnet", "consensus", "classifier", "constants") if x in labellers]}
    S["main"], per = analyse(st, "target", min_chars, labellers, pairs, n_boot=n_boot, seed=seed, log=log)
    S["sensitivity"] = {}
    S["sensitivity"]["Targets of 40+ characters"], _ = analyse(st, "target", 40, labellers, [], n_boot=n_boot,
                                                               seed=seed, log=log)
    S["sensitivity"]["Identical whole goal (hypotheses and target)"], _ = analyse(
        st, "full_state", min_chars, labellers, [], n_boot=n_boot, seed=seed, log=log)
    rows = []
    for (c, lab), ts in per.items():
        if len(ts):
            rows.append(ts.assign(context=c, labeller=lab))
    if rows:
        pd.concat(rows).to_csv(out / "per_target.csv", index=False, float_format="%.4f")
    sh = shared(st, "target", min_chars)
    sh[["tid", "proof_id", "step", "target", "ctx_file", "ctx_proof"] + labellers].to_csv(
        out / "shared_steps.csv.gz", index=False)
    S["seconds"] = round(time.time() - t0, 1)
    (out / "summary.json").write_text(json.dumps(_jsonable(S), indent=1))
    (out / "REPORT.md").write_text(markdown(S))
    try:
        draw(S, out, figures)
    except ImportError as e:  # figures are optional (``pip install .[figures]``)
        log(f"  no figure: {e}")
    log(f"done in {S['seconds']} s -> {out}")
    return S


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--labels", default=DEFAULT_LABELS)
    ap.add_argument("--steps", default=DEFAULT_STEPS)
    ap.add_argument("--constants", default=DEFAULT_CONSTANTS)
    ap.add_argument("--extra", action="append", default=[], help="another label file (proof_id, step, judge, msc)")
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--figures", default=DEFAULT_FIGURES, help="'' for no paper figure")
    ap.add_argument("--min-chars", type=int, default=16)
    ap.add_argument("--n-boot", type=int, default=2000)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--no-classifier", action="store_true")
    a = ap.parse_args(argv)
    run(a.labels, a.steps, a.constants, a.out, a.figures or None, a.extra, min_chars=a.min_chars, n_boot=a.n_boot,
        seed=a.seed, classifier=not a.no_classifier)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
