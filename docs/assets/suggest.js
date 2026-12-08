/* "Try it": the saturation and next-area tool, run in the browser from assets/suggest_model.json.
   The same arithmetic as markov_lean.suggest_tool.Suggester (Python); no server and no API call. */
(function () {
  "use strict";
  const S = window.Site;
  const $ = (id) => document.getElementById(id);
  let M = null;

  // ---------------------------------------------------------------- area tagger: TF-IDF + softmax
  function tagger(m) {
    const t = m.tagger, rx = new RegExp(t.token, "g"), k = m.areas.length, extra = t.full_vocab_norm || {};
    return (text) => {
      const counts = new Map();
      for (const w of (text || "").toLowerCase().match(rx) || []) counts.set(w, (counts.get(w) || 0) + 1);
      const z = t.bias.slice(), vals = [];
      let norm = 0;
      for (const [w, n] of counts) {
        const tf = 1 + Math.log(n);
        if (Object.prototype.hasOwnProperty.call(t.terms, w)) {
          const j = t.terms[w], v = tf * t.idf[j];
          vals.push([j, v]); norm += v * v;
        } else if (Object.prototype.hasOwnProperty.call(extra, w)) norm += (tf * extra[w]) ** 2;
      }
      norm = Math.sqrt(norm) || 1;
      for (const [j, v] of vals) for (const [c, wt] of t.weights[j]) z[c] += wt * v / norm;
      const mx = Math.max(...z), p = z.map((x) => Math.exp(x - mx)), s = p.reduce((a, b) => a + b, 0);
      return p.map((x) => x / s).slice(0, k);
    };
  }

  // ---------------------------------------------------------------- home-and-excursion filter
  const zeros = (k, D) => Array.from({ length: k }, () => new Float64Array(D));
  const total = (A) => A.reduce((s, r) => s + r.reduce((a, b) => a + b, 0), 0);
  const scale = (A) => { const s = total(A); A.forEach((r) => r.forEach((_, d) => (r[d] /= s))); return A; };

  function filter(m2) {
    const { k, D, lam, ret, hop, phiH, phiE, pi, Q, H, glob } = m2;
    const stayExc = ret.map((r, d) => 1 - r - hop[d]);
    const start = (x0) => {
      const A = zeros(k, D);
      for (let h = 0; h < k; h++) A[h][0] = glob[h] * (h === x0 ? pi : (1 - pi) * Q[h][x0]);
      return scale(A);
    };
    const step = (al, a, b) => {
      const ns = zeros(k, D);
      if (a === b) {
        for (let h = 0; h < k; h++) for (let d = 0; d < D; d++) {
          const w = h === a ? 1 - lam[d] : stayExc[d], v = al[h][d] * w;
          ns[h][Math.min(d + 1, D - 1)] += v;
        }
        return scale(ns);
      }
      let L = 0, R = 0;
      for (let d = 0; d < D; d++) { L += al[a][d] * lam[d]; R += al[b][d] * ret[d]; }
      L *= Q[a][b];
      let hm = 0;
      for (let h = 0; h < k; h++) {
        if (h === a || h === b) continue;
        const u = H[a][b] / Math.max(1 - H[a][h], 1e-12);
        for (let d = 0; d < D; d++) {
          const v = al[h][d] * hop[d] * u;
          hm += v;
          ns[h][Math.min(d + 1, D - 1)] += (1 - phiE) * v;
        }
      }
      ns[b][0] += phiH * L + R + phiE * hm;
      ns[a][0] += (1 - phiH) * L;
      return scale(ns);
    };
    const pred = (al, a) => {
      const p = new Float64Array(k);
      let homeLam = 0, homeStay = 0, homeExc = 0, allExc = 0, Ssum = 0;
      const G = new Float64Array(k), Rv = new Float64Array(k);
      for (let d = 0; d < D; d++) { homeLam += al[a][d] * lam[d]; homeStay += al[a][d] * (1 - lam[d]); homeExc += al[a][d] * stayExc[d]; }
      for (let h = 0; h < k; h++) for (let d = 0; d < D; d++) { allExc += al[h][d] * stayExc[d]; if (h !== a) { Rv[h] += al[h][d] * ret[d]; G[h] += al[h][d] * hop[d]; } }
      const den = H[a].map((x) => Math.max(1 - x, 1e-12));
      for (let h = 0; h < k; h++) Ssum += G[h] / den[h];
      for (let h = 0; h < k; h++) p[h] = homeLam * Q[a][h] + Rv[h] + H[a][h] * (Ssum - G[h] / den[h]);
      p[a] = homeStay + allExc - homeExc;
      return p;
    };
    const readout = (al, cur) => {
      const home = al.map((r) => r.reduce((x, y) => x + y, 0));
      let pAway = 0, tAway = 0, pRet = 0;
      for (let h = 0; h < k; h++) if (h !== cur) for (let d = 0; d < D; d++) { pAway += al[h][d]; tAway += al[h][d] * (d + 1); pRet += al[h][d] * ret[d]; }
      return { home, p_excursion: pAway, time_away: tAway / Math.max(pAway, 1e-12), p_return_next: pRet / Math.max(pAway, 1e-12) };
    };
    return { start, step, pred, readout };
  }

  // ---------------------------------------------------------------- pooling, stall score
  const logit = (p) => { p = Math.min(Math.max(p, 1e-6), 1 - 1e-6); return Math.log(p / (1 - p)); };
  const dest = (p, cur) => { const d = Array.from(p, (x) => Math.max(x, 1e-12)); d[cur] = 0; const s = d.reduce((a, b) => a + b, 0); return d.map((x) => x / s); };
  function pool(cur, pSeq, pText, w) {
    const sSeq = 1 - pSeq[cur] / pSeq.reduce((a, b) => a + b, 0), sText = 1 - pText[cur];
    const s = 1 / (1 + Math.exp(-(w.switch_coef[0] * logit(sSeq) + w.switch_coef[1] * logit(sText) + w.switch_intercept)));
    const ds = dest(pSeq, cur), dt = dest(pText, cur);
    const z = ds.map((x, i) => (x === 0 ? -Infinity : w.a * Math.log(Math.max(x, 1e-12)) + w.b * Math.log(Math.max(dt[i], 1e-12))));
    const mx = Math.max(...z.filter(isFinite)), q = z.map((x) => (isFinite(x) ? Math.exp(x - mx) : 0)), qs = q.reduce((a, b) => a + b, 0);
    const p = q.map((x) => (s * x) / qs);
    p[cur] = 1 - s;
    return p;
  }

  const TURNSTILE = "⊢";
  function shape(t) {
    t = t || "";
    const goals = t.split(TURNSTILE).length - 1;
    const hyps = t.split("\n").filter((l) => l.includes(" : ") && !l.trimStart().startsWith(TURNSTILE)).length;
    return [t.length, goals, hyps];
  }
  function pathFeatures(goals, tags, reads) {
    const L = goals.map(shape), [ln, ng, nh] = L[L.length - 1], root = L[0], par = L.length > 1 ? L[L.length - 2] : L[0];
    const f = { log_depth: Math.log1p(goals.length - 1), log_len: Math.log1p(ln), log_len_vs_root: Math.log1p(ln) - Math.log1p(root[0]),
      log_len_vs_parent: Math.log1p(ln) - Math.log1p(par[0]), n_goals: Math.min(ng, 6), log_hyps: Math.log1p(nh),
      goals_vs_root: ng - root[1], no_goals: ng === 0 ? 1 : 0 };
    const am = tags.map((p) => p.indexOf(Math.max(...p))), ra = am[0], cur = tags[tags.length - 1];
    let off = 0;
    for (let i = am.length - 1; i >= 0 && am[i] !== ra; i--) off++;
    const ro = reads[reads.length - 1];
    Object.assign(f, { off_root_area: am[am.length - 1] !== ra ? 1 : 0, time_off_root: Math.log1p(off), p_excursion: ro.p_excursion,
      p_return_next: ro.p_return_next, tag_entropy: -cur.reduce((s, x) => s + x * Math.log(Math.max(x, 1e-12)), 0), tag_root_area: cur[ra] });
    return f;
  }
  const lr = (m, f) => 1 / (1 + Math.exp(-(m.intercept + m.features.reduce((s, n, i) => s + (m.coef[i] * (f[n] - m.mean[i])) / m.scale[i], 0))));

  // ---------------------------------------------------------------- run
  function run(goals) {
    const A = M.areas, tag = M._tag, F = M._filter;
    const tags = goals.map(tag), th = M.switch_threshold || 0, xs = [];
    // the area changes only when the tagger is at least switch_threshold sure (as in the evaluation)
    tags.forEach((p, t) => { const x = p.indexOf(Math.max(...p)); xs.push(t && p[x] < th ? xs[t - 1] : x); });
    const al = [F.start(xs[0])];
    for (let t = 0; t + 1 < xs.length; t++) al.push(F.step(al[t], xs[t], xs[t + 1]));
    const reads = al.map((a, t) => F.readout(a, xs[t]));
    const cur = xs[xs.length - 1], last = al[al.length - 1];
    const p = pool(cur, F.pred(last, cur), tags[tags.length - 1], M.pooling);
    const order = [...p.keys()].filter((i) => i !== cur).sort((i, j) => p[j] - p[i]).slice(0, 3);
    const lem = M.lemmas || {};
    const lemmas = (b) => (lem.pair || {})[`${A[cur]}>${A[b]}`] || (lem.dest || {})[A[b]] || (lem.area || {})[A[b]] || [];
    const r = reads[reads.length - 1], home = r.home.indexOf(Math.max(...r.home));
    return {
      steps: goals.map((g, t) => ({ area: A[xs[t]], p: tags[t][xs[t]], home: A[reads[t].home.indexOf(Math.max(...reads[t].home))] })),
      cur: A[cur], home: A[home], p_home: r.home[home], p_excursion: r.p_excursion, p_return_next: r.p_return_next,
      p_switch: 1 - p[cur], stall: M.stall && M.stall.features ? lr(M.stall, pathFeatures(goals, tags, reads)) : null,
      next: order.map((b) => ({ area: A[b], p: p[b], lemmas: lemmas(b).map((x) => x[0]), examples: (M.examples || {})[`${A[cur]}>${A[b]}`] || [] })),
    };
  }

  // exposed for the parity test (tests/test_suggest_tool.py runs this file under node)
  S.Suggest = { load: (m) => { M = m; M._tag = tagger(m); M._filter = filter(m.m2); return M; }, run: (goals) => run(goals) };
  if (typeof document === "undefined") return;

  // ---------------------------------------------------------------- page
  const split = (text) => {
    const parts = /^\s*-{3,}\s*$/m.test(text) ? text.split(/^\s*-{3,}\s*$/m) : text.split(/\n\s*\n/);
    return parts.map((x) => x.trim()).filter(Boolean);
  };
  const pct = (x) => S.fmt.pct(x, 0);
  const esc = (x) => S.esc(String(x));

  function show(out, demo) {
    const el = $("sg-out");
    const sat = out.stall == null ? "" : `<div class="tile"><div class="q">Looks like a dead branch</div><div class="big">${pct(out.stall)}</div>
      <p>How much the last goal resembles goals that a prover expanded and never closed (search trees on competition problems). A hint, not a verdict.</p></div>`;
    const away = out.cur !== out.home;
    el.innerHTML = `
      <div class="tiles">
        <div class="tile"><div class="q">Current area</div><div>${S.chip(out.cur)}</div><p>From the last goal's text.</p></div>
        <div class="tile"><div class="q">Home area</div><div>${S.chip(out.home)}</div><p>${pct(out.p_home)} sure. ${away ? `You look ${pct(out.p_excursion)} likely to be on a detour; ${pct(out.p_return_next)} chance the next step goes back home.` : "The proof looks like it is still at home."}</p></div>
        <div class="tile"><div class="q">Next step leaves the area</div><div class="big">${pct(out.p_switch)}</div><p>Mathlib proofs switch area at about 1 step in 10.</p></div>
        ${sat}
      </div>
      <h3>Where proofs like this went next</h3>
      <ol class="sg-next">${out.next.map((n) => `<li><div>${S.chip(n.area)} <span class="num meta">${pct(n.p)} of the next step</span></div>
        ${n.lemmas.length ? `<p class="meta">Lemmas cited right after past moves into this area: ${n.lemmas.slice(0, 6).map((x) => `<code>${esc(x)}</code>`).join(", ")}</p>` : ""}
        ${n.examples.length ? `<p class="meta">Mathlib proofs that made this move for good: ${n.examples.map((x) => `<code>${esc(x[0])}</code>`).join(", ")}</p>` : ""}</li>`).join("")}</ol>
      ${demo ? `<p class="note">This example proof's actual next step was in ${S.chip(demo.next_area)}.</p>` : ""}
      <h3>Step by step</h3>
      <table class="sg-steps"><thead><tr><th>Goal</th><th>Area</th><th>Sure</th><th>Home</th></tr></thead>
      <tbody>${out.steps.map((s, i) => `<tr><td class="num">${i + 1}</td><td>${S.chip(s.area)}</td><td class="num">${pct(s.p)}</td><td>${S.chip(s.home)}</td></tr>`).join("")}</tbody></table>`;
  }

  function go(demo) {
    const goals = split($("sg-in").value);
    if (!goals.length) { $("sg-out").innerHTML = `<p class="meta">Paste at least one goal state.</p>`; return; }
    show(run(goals), demo);
  }

  S.ready(() => {
    S.json("assets/suggest_model.json").then((m) => {
      S.Suggest.load(m);
      Object.assign(S.areaName, m.area_names || {});
      const demos = m.demos || [];
      $("sg-demos").innerHTML = demos.map((d, i) => `<button class="btn small" data-i="${i}">${esc(d.theorem.split(".").slice(-1)[0])}</button>`).join(" ");
      $("sg-demos").addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        const d = demos[+b.dataset.i];
        $("sg-in").value = d.goals.join("\n---\n");
        go(d);
      });
      $("sg-run").addEventListener("click", () => go(null));
      $("sg-run").removeAttribute("aria-disabled");
      $("sg-status").textContent = `Model loaded: ${m.areas.length} areas, fitted on ${S.fmt.int(m.n_proofs || 0)} Mathlib proofs.`;
    }).catch((e) => { $("sg-status").textContent = "Could not load the model: " + e.message; });
  });
})();
