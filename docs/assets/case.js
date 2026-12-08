/* One case-study page: reads window.CASE.slug and draws from docs/data. */
(function () {
  const S = window.Site;
  const PAGE = { rh: "riemann-hypothesis", navier_stokes: "navier-stokes", euler: "euler", sphere_packing: "sphere-packing", pnt: "pnt", carleson: "carleson", pfr: "pfr" };
  S.PAGE = PAGE;
  const AUTH = { ai: "AI-written", human: "Human-written", mixed: "Human with AI" };
  S.onNumbers((n) => {
    const q = n.quoted, slug = window.CASE.slug, rep = q.cases[slug] || {};
    Promise.all([S.json("data/projects.json"), S.json(`data/projects/${slug}.json`)]).then(([projects, p]) => {
      document.getElementById("case-badges").innerHTML = `<span class="badge">${AUTH[p.authorship]}</span> <span class="badge">${S.esc(p.field)}</span> ${S.labelNote(p)}`;
      const rho = rep.step && rep.step.rho_wp;
      const tiles = [
        ["Proofs labelled", S.fmt.int(p.n_proofs), `${S.fmt.int(p.n_steps)} labelled steps`],
        ["Change area at least once", S.fmt.pct(p.share_with_switch, 0), "of labelled proofs with two or more steps"],
        ["Switch ratio against a shuffle", `${p.ratio.toFixed(2)} <small>[${p.ratio_lo.toFixed(2)}, ${p.ratio_hi.toFixed(2)}]</small>`, `${p.switch_rate.toFixed(3)} switches per move against ${p.shuffle_rate.toFixed(3)} after a shuffle`],
      ];
      if (rho) tiles.push(["Matched within-proof ratio", `${rho[0].toFixed(2)}${rho.length > 2 ? ` <small>[${rho[1].toFixed(2)}, ${rho[2].toFixed(2)}]</small>` : ""}`, "neighbours against equally similar far steps, as in the Mathlib headline"]);
      else if (rep.claude) tiles.push(["Under the Claude judges", rep.claude.ratio.toFixed(2), "switch ratio against a shuffle" + (rep.claude.note ? `, ${rep.claude.note}` : "")]);
      document.getElementById("case-tiles").innerHTML = tiles.map(([q1, b, t]) => `<div class="tile"><div class="q">${q1}</div><div class="big">${b}</div><p>${t}</p></div>`).join("");

      S.occupancy(document.getElementById("case-occ"), p, 9);
      S.chord(document.getElementById("case-chord"), p, { min: 0.5 });
      S.toggle(document.getElementById("case-matrix"), (el) => S.matrix(el, p), (el) => S.matrixTable(el, p));
      document.getElementById("case-paths").innerHTML = p.top_paths.slice(0, 8).map((t) => `<li>${t.path.map((c) => S.chip(c)).join(' <span class="meta">→</span> ')} <span class="meta num">${t.proofs} proofs</span></li>`).join("");

      const rows = [];
      projects.forEach((o) => {
        const r = q.cases[o.slug] || {}, hl = o.slug === slug;
        if (o.slug === "mathlib") return;
        if (o.labels.judge === "step") rows.push({ label: `${o.name} · Step`, est: o.ratio, lo: o.ratio_lo, hi: o.ratio_hi, role: "result", slug: o.slug, highlight: hl });
        if (r.claude) rows.push({ label: `${o.name} · Claude`, est: r.claude.ratio, role: "baseline", slug: o.slug, highlight: hl });
      });
      rows.push({ label: "Mathlib · Claude", est: q.cases.mathlib.claude.ratio, role: "context", slug: "mathlib" });
      S.toggle(document.getElementById("case-forest"), (el) => {
        S.forest(el, rows, { domain: [0.6, 1.05], ref: 1, refLabel: "random order", xlabel: "Switch ratio against a shuffle (lower = longer runs)", left: 230 });
        d3.select(el).selectAll("g g").style("cursor", (d) => (d && PAGE[d.slug] ? "pointer" : null))
          .style("opacity", (d) => (d && d.slug !== slug && d.slug !== "mathlib" ? 0.55 : 1))
          .on("click", (ev, d) => { if (PAGE[d.slug] && d.slug !== slug) location.href = `${PAGE[d.slug]}.html`; });
      }, (el) => S.forestTable(el, rows, { head: "Project · judge" }));

      S.proofBrowser(document.getElementById("case-proofs"), p, { n: 6 });

      // Annotated walkthroughs from the case-study export, when present.
      S.json(`data/walkthroughs/${slug}.json`).then((w) => {
        const list = Array.isArray(w) ? w : w.walkthroughs || w.proofs || [];
        if (!list.length) return;
        (list.flatMap((x) => x.steps || []).forEach((s) => s.area && !S.areaName[s.area] && (S.areaName[s.area] = s.area)));
        const sec = document.getElementById("case-walk");
        sec.hidden = false;
        sec.querySelector(".walks").innerHTML = list.map((x) => `<div class="walk card">
          ${x.title ? `<h3>${S.esc(x.title)}</h3>` : ""}${x.summary ? `<p>${S.esc(x.summary)}</p>` : ""}
          ${S.proofCard({ theorem: x.theorem, file: x.file, id: x.id || x.theorem, steps: (x.steps || []).map((s, i) => ({ i: s.i ?? s.step ?? i, area: s.area, tactic: s.tactic, goal: s.goal })) }, { open: true })}
          ${(x.steps || []).some((s) => s.note) ? `<ol class="notes">${x.steps.filter((s) => s.note).map((s) => `<li><b>Step ${s.i ?? s.step}.</b> ${S.esc(s.note)}</li>`).join("")}</ol>` : ""}</div>`).join("");
      }).catch(() => {});
    });
  });
})();
