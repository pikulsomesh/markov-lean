/* Shared helpers and charts for the paper website. Needs d3 v7 (assets/d3.min.js). */
(function () {
  "use strict";
  const S = {};
  window.Site = S;
  const css = (v) => getComputedStyle(document.documentElement).getPropertyValue(v).trim();
  S.css = css;
  S.base = document.documentElement.dataset.base || "";
  S.fmt = {
    r: (x) => (x == null || isNaN(x) ? "–" : (+x).toFixed(2)),
    r3: (x) => (x == null || isNaN(x) ? "–" : (+x).toFixed(3)),
    pct: (x, d = 1) => (x == null ? "–" : (100 * x).toFixed(d) + "%"),
    int: (x) => (x == null ? "–" : d3.format(",")(x)),
    signed: (x) => (x == null ? "–" : (x >= 0 ? "+" : "−") + Math.abs(x).toFixed(3)),
  };

  // ---------------------------------------------------------------- data
  const cache = {};
  S.json = (path) => (cache[path] ||= fetch(S.base + path).then((r) => {
    if (!r.ok) throw new Error(path + " " + r.status);
    return r.json();
  }));

  // ---------------------------------------------------------------- area colours
  // Hue says the family of fields, shade says the area inside it; text labels always name the area.
  const ORDER = {
    alg: ["11", "13", "14", "20", "15", "12", "22", "16", "18", "06", "08", "17", "19"],
    ana: ["46", "28", "26", "30", "42", "35", "40", "47", "33", "34", "41", "44", "37", "43", "31", "32", "39", "45", "49", "58", "65"],
    geo: ["54", "51", "53", "57", "55", "52"],
    dis: ["05", "03", "60", "68", "94", "62", "00", "90"],
  };
  const RAMP = { alg: 4, ana: 4, geo: 3, dis: 3 };
  S.FAMILY = { alg: "Algebra and number theory", ana: "Analysis", geo: "Geometry and topology",
               dis: "Combinatorics, probability, logic", oth: "Other areas" };
  S.familyOf = (code) => {
    for (const f in ORDER) if (ORDER[f].includes(code)) return f;
    return code === "other" ? "oth" : "dis";
  };
  /* Each chart colours its project's top areas from one categorical list (S.usePalette), so areas that
     share a family still look different; every other area is light gray. Labels always name the area. */
  S.pal = null;
  S.usePalette = (proj) => {
    if (S.pal && S.pal.slug === proj.slug) return;
    const codes = (proj.nodes || proj.occupancy).map((n) => n.code).filter((c) => c !== "other").slice(0, 8);
    S.pal = { slug: proj.slug, map: Object.fromEntries(codes.map((c, i) => [c, `--cat-${i + 1}`])) };
  };
  S.color = (code) => {
    if (S.pal) return css(S.pal.map[code] || "--oth");
    const f = S.familyOf(code);
    if (f === "oth") return css("--oth");
    const i = Math.max(0, ORDER[f].indexOf(code));
    return css(`--${f}-${(i % RAMP[f]) + 1}`);
  };
  S.areaName = {};
  S.chip = (code, col) => {
    const n = S.areaName[code] || code;
    return `<span class="chip"><span class="sw" style="background:${col || S.color(code)}"></span>${code === "other" ? "" : code + " "}${n}</span>`;
  };
  /* Colours for one proof: areas in the page's palette keep their colour; any other area in the proof takes a
     colour the page's palette leaves free, so a proof never shows two areas in the same gray. */
  S.cardColors = (steps) => {
    const out = {}, used = new Set(), areas = [...new Set(steps.map((s) => s.area))];
    areas.forEach((a) => { if (S.pal && S.pal.map[a]) { out[a] = css(S.pal.map[a]); used.add(S.pal.map[a]); } });
    const free = d3.range(1, 9).map((i) => `--cat-${i}`).filter((v) => !used.has(v)).reverse();
    // striped: an area outside the chart's top eight, so it is not mistaken for the area that owns this colour
    areas.forEach((a) => { if (!out[a]) { const c = free.length ? css(free.pop()) : css("--gray"); out[a] = `repeating-linear-gradient(135deg, ${c} 0 3px, ${css("--surface")} 3px 5px)`; } });
    return out;
  };
  S.registerAreas = (nodes) => nodes.forEach((n) => (S.areaName[n.code] = n.short));
  S.familyLegend = (el) => {
    el.innerHTML = Object.entries(S.FAMILY).filter(([f]) => f !== "oth").map(([f, name]) => {
      const n = RAMP[f];
      const sw = d3.range(n).map((i) => `<span class="sw" style="background:${css(`--${f}-${i + 1}`)};margin-right:1px"></span>`).join("");
      return `<span>${sw} ${name}</span>`;
    }).join("") + `<span><span class="sw" style="background:${css("--oth")}"></span> Other areas</span>`;
  };

  // ---------------------------------------------------------------- tooltip
  let tipEl;
  S.tip = (html, ev) => {
    tipEl ||= Object.assign(document.body.appendChild(document.createElement("div")), { className: "tip", role: "status" });
    if (!html) { tipEl.style.display = "none"; return; }
    tipEl.innerHTML = html; tipEl.style.display = "block";
    const x = ev.clientX ?? 0, y = ev.clientY ?? 0, w = tipEl.offsetWidth, h = tipEl.offsetHeight;
    tipEl.style.left = Math.min(window.innerWidth - w - 8, x + 14) + "px";
    tipEl.style.top = (y + h + 20 > window.innerHeight ? y - h - 10 : y + 14) + "px";
  };

  // ---------------------------------------------------------------- chord diagram
  /* Directed chord of switches between areas. Stays (same area next step) are left out of the circle and
     shown in the side panel. No numbers sit on the circle: hover or focus an arc to light its flows and read
     them in the panel; hover a ribbon for its count. The slider hides flows below a share of all switches. */
  S.chord = function (el, proj, opts = {}) {
    S.usePalette(proj);
    const nodes = proj.nodes, M = proj.matrix.map((r) => r.slice());
    S.registerAreas(nodes);
    const k = nodes.length;
    const stays = M.map((r, i) => r[i]);
    const outTot = M.map((r) => d3.sum(r));
    for (let i = 0; i < k; i++) M[i][i] = 0;
    const switches = d3.sum(M.flat());
    const narrow = el.clientWidth > 0 && el.clientWidth < 560;
    const size = opts.size || 520, padX = narrow ? 44 : 140, outerR = size / 2 - 34, innerR = outerR - 16;
    el.innerHTML = `
      <div class="ctrl"><label>Hide flows under <input type="range" min="0" max="5" step="0.25" value="${opts.min ?? 0.5}"> <b class="num minv"></b> of switches</label>
      <span class="meta">${d3.format(",")(switches)} switches between areas in ${d3.format(",")(proj.n_proofs)} proofs</span></div>
      <div class="chordgrid"><div class="chart"></div><div class="panel card" aria-live="polite"></div></div>
      <div class="legend fam" style="margin-top:8px"></div>`;
    const svgHost = el.querySelector(".chart"), panel = el.querySelector(".panel"), slider = el.querySelector("input");
    el.querySelector(".fam").remove();
    const svg = d3.select(svgHost).append("svg").attr("viewBox", [-size / 2 - padX, -size / 2, size + 2 * padX, size])
      .attr("role", "img").attr("aria-label", `Switches between areas in ${proj.name}`);
    const chords = d3.chordDirected().padAngle(10 / innerR).sortSubgroups(d3.descending).sortChords(d3.descending)(M);
    const arc = d3.arc().innerRadius(innerR).outerRadius(outerR);
    const ribbon = d3.ribbonArrow().radius(innerR - 1).padAngle(1 / innerR);
    const gR = svg.append("g").attr("fill-opacity", 0.5);
    const rib = gR.selectAll("path").data(chords).join("path").attr("class", "ribbon")
      .attr("d", ribbon).attr("fill", (d) => S.color(nodes[d.source.index].code))
      .on("mousemove", (ev, d) => S.tip(`${S.chip(nodes[d.source.index].code)} → ${S.chip(nodes[d.target.index].code)}<br>
          <b class="num">${d3.format(",")(d.source.value)}</b> moves, ${S.fmt.pct(d.source.value / switches)} of all switches`, ev))
      .on("mouseleave", () => S.tip(null));
    const g = svg.append("g").selectAll("g").data(chords.groups).join("g").attr("class", "arc").attr("tabindex", 0)
      .attr("role", "button").attr("aria-label", (d) => `${nodes[d.index].code} ${nodes[d.index].name}`);
    g.append("path").attr("d", arc).attr("fill", (d) => S.color(nodes[d.index].code)).attr("stroke", css("--surface"));
    // horizontal labels outside the ring, anchored away from the circle so they never cross it
    g.append("text").each(function (d) { d.angle = (d.startAngle + d.endAngle) / 2; })
      .attr("class", "label").attr("dy", "0.35em").style("font-size", narrow ? "26px" : "15px")
      .attr("x", (d) => Math.sin(d.angle) * (outerR + 8)).attr("y", (d) => -Math.cos(d.angle) * (outerR + 8) + (Math.abs(Math.cos(d.angle)) > 0.9 ? -Math.sign(Math.cos(d.angle)) * 4 : 0))
      .attr("text-anchor", (d) => (Math.abs(Math.sin(d.angle)) < 0.15 ? "middle" : Math.sin(d.angle) > 0 ? "start" : "end"))
      .text((d) => (d.endAngle - d.startAngle > 0.06 ? (nodes[d.index].code === "other" ? (narrow ? "…" : "Other areas") : narrow ? nodes[d.index].code : `${nodes[d.index].code} ${nodes[d.index].short}`) : ""));
    let pinned = null;
    const show = (i) => {
      const min = (+slider.value / 100) * switches;
      rib.attr("display", (d) => (d.source.value < min ? "none" : null))
        .attr("fill-opacity", (d) => (i == null ? 0.5 : d.source.index === i || d.target.index === i ? 0.88 : 0.05));
      g.attr("opacity", (d) => (i == null || d.index === i || M[i][d.index] || M[d.index][i] ? 1 : 0.35));
      el.querySelector(".minv").textContent = slider.value + "%";
      panel.innerHTML = i == null ? overview() : detail(i);
    };
    const row = (code, v, tot) => `<li>${`<span class="sw" style="background:${S.color(code)}"></span>`}
      <span>${code === "other" ? "Other areas" : code + " " + S.areaName[code]}<div class="bar" style="width:${Math.max(2, (100 * v) / tot)}%;background:${S.color(code)}"></div></span>
      <span class="num">${S.fmt.pct(v / tot)}</span></li>`;
    function overview() {
      const fl = [], oth = nodes.findIndex((n) => n.code === "other");
      for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) if (M[i][j] && i !== oth && j !== oth) fl.push([i, j, M[i][j]]);
      fl.sort((a, b) => b[2] - a[2]);
      const nm = (i) => `${nodes[i].code} ${S.areaName[nodes[i].code] || nodes[i].short}`;
      return `<h4>Most common switches</h4><p class="meta" style="margin:0 0 6px">Share of all ${d3.format(",")(switches)} switches between areas. Hover, tab to or click an area on the circle to see only its flows.</p>
        <ol class="flows">${fl.slice(0, 8).map(([i, j, v]) => `<li><span class="pair"><span class="sw" style="background:${S.color(nodes[i].code)}"></span><span class="sw" style="background:${S.color(nodes[j].code)}"></span></span><span>${nm(i)} <span class="meta">→</span> ${nm(j)}</span><span class="num">${S.fmt.pct(v / switches)}</span></li>`).join("")}</ol>
        ${oth >= 0 ? `<p class="meta" style="margin-top:6px">"Other" gathers the smaller areas; its flows are left out of this list.</p>` : ""}`;
    }
    function detail(i) {
      const n = nodes[i];
      const out = d3.range(k).filter((j) => M[i][j]).sort((a, b) => M[i][b] - M[i][a]);
      const inn = d3.range(k).filter((j) => M[j][i]).sort((a, b) => M[b][i] - M[a][i]);
      const so = d3.sum(out, (j) => M[i][j]), si = d3.sum(inn, (j) => M[j][i]);
      return `<h4>${S.chip(n.code)}</h4>
        <p class="meta" style="margin:2px 0 8px">${n.name}. A step here is followed by another step here <b class="num">${S.fmt.pct(stays[i] / outTot[i])}</b> of the time.</p>
        <h4 style="font-size:14px">When it switches, the next step is in</h4><ol>${out.slice(0, 6).map((j) => row(nodes[j].code, M[i][j], so)).join("")}</ol>
        <h4 style="font-size:14px;margin-top:10px">Switches into it come from</h4><ol>${inn.slice(0, 6).map((j) => row(nodes[j].code, M[j][i], si)).join("")}</ol>
        <p class="meta" style="margin-top:8px">${pinned != null ? "Pinned. Click the area again or press Escape to release." : "Click to pin."}</p>`;
    }
    g.on("mouseenter focus", (ev, d) => { if (pinned == null) show(d.index); })
      .on("mouseleave blur", () => { if (pinned == null) show(null); })
      .on("click keydown", (ev, d) => {
        if (ev.type === "keydown" && !["Enter", " "].includes(ev.key)) { if (ev.key === "Escape") { pinned = null; show(null); } return; }
        ev.preventDefault(); pinned = pinned === d.index ? null : d.index; show(pinned ?? d.index);
      });
    slider.addEventListener("input", () => show(pinned));
    show(null);
  };

  // ---------------------------------------------------------------- transition matrix
  S.matrix = function (el, proj) {
    S.usePalette(proj);
    const nodes = proj.nodes, M = proj.matrix, k = nodes.length;
    S.registerAreas(nodes);
    const rowSum = M.map((r) => d3.sum(r));
    const P = M.map((r, i) => r.map((v) => (rowSum[i] ? v / rowSum[i] : 0)));
    const cell = 40, left = 150, top = 110, W = left + cell * k + 10, H = top + cell * k + 10;
    // Staying put dominates every row, so the diagonal is drawn plain and the colour scale spans the switches only.
    const maxOff = d3.max(P.flatMap((r, i) => r.filter((v, j) => j !== i))) || 0.1;
    const color = d3.scaleLinear().domain([0, maxOff / 3, (2 * maxOff) / 3, maxOff]).range([css("--seq-0"), css("--seq-1"), css("--seq-2"), css("--seq-3")]).clamp(true);
    el.innerHTML = `<div class="chart"></div>`;
    const svg = d3.select(el.firstChild).append("svg").attr("viewBox", [0, 0, W, H]).style("max-width", W + "px")
      .attr("role", "img").attr("aria-label", `Where the next step goes, by area, in ${proj.name}`);
    const lab = (n) => (n.code === "other" ? "Other" : `${n.code} ${n.short}`);
    svg.append("g").selectAll("text").data(nodes).join("text").attr("class", "label-sm").attr("x", left - 8)
      .attr("y", (d, i) => top + i * cell + cell / 2).attr("dy", "0.35em").attr("text-anchor", "end").text(lab);
    svg.append("g").selectAll("text").data(nodes).join("text").attr("class", "label-sm")
      .attr("transform", (d, i) => `translate(${left + i * cell + cell / 2},${top - 8}) rotate(-45)`).text(lab);
    svg.append("text").attr("class", "label-sm").attr("x", 4).attr("y", 14).text("Rows: area of a step. Columns: area of the next step.");
    const cells = [];
    for (let i = 0; i < k; i++) for (let j = 0; j < k; j++) cells.push({ i, j, p: P[i][j], n: M[i][j] });
    const gc = svg.append("g").selectAll("g").data(cells).join("g").attr("transform", (d) => `translate(${left + d.j * cell},${top + d.i * cell})`);
    gc.append("rect").attr("width", cell - 2).attr("height", cell - 2).attr("rx", 2).attr("fill", (d) => (d.i === d.j ? css("--surface") : color(d.p)))
      .attr("stroke", (d) => (d.i === d.j ? css("--gray-light") : "none")).attr("stroke-width", 1)
      .on("mousemove", (ev, d) => S.tip(`${S.chip(nodes[d.i].code)} → ${S.chip(nodes[d.j].code)}<br><b class="num">${S.fmt.pct(d.p)}</b> of next steps (${d3.format(",")(d.n)} moves)`, ev))
      .on("mouseleave", () => S.tip(null));
    gc.filter((d) => d.p >= Math.min(0.05, maxOff / 2) || d.i === d.j).append("text").attr("x", (cell - 2) / 2).attr("y", (cell - 2) / 2).attr("dy", "0.35em")
      .attr("text-anchor", "middle").style("font-size", "11px").style("pointer-events", "none")
      .style("fill", (d) => (d.i !== d.j && d.p > (2 * maxOff) / 3 ? "#fff" : d.i === d.j ? css("--text-muted") : css("--text"))).text((d) => Math.round(100 * d.p));
  };
  S.matrixTable = function (el, proj) {
    const nodes = proj.nodes, M = proj.matrix;
    const rs = M.map((r) => d3.sum(r));
    el.innerHTML = `<div class="scroll"><table class="data"><thead><tr><th>From \\ to</th>${nodes.map((n) => `<th class="n">${n.code === "other" ? "Other" : n.code}</th>`).join("")}<th class="n">moves</th></tr></thead><tbody>${
      M.map((r, i) => `<tr><th>${nodes[i].code === "other" ? "Other" : nodes[i].code + " " + nodes[i].short}</th>${r.map((v) => `<td class="n">${rs[i] ? (100 * v / rs[i]).toFixed(1) : "–"}</td>`).join("")}<td class="n">${d3.format(",")(rs[i])}</td></tr>`).join("")
    }</tbody></table></div><p class="meta">Percent of next steps, each row sums to 100.</p>`;
  };

  // ---------------------------------------------------------------- occupancy bars
  S.occupancy = function (el, proj, n = 10) {
    S.usePalette(proj);
    S.registerAreas(proj.occupancy.map((o) => ({ code: o.code, short: o.short })));
    const rows = proj.occupancy.slice(0, n);
    const W = 460, rowH = 22, left = 170, H = rows.length * rowH + 24;
    const x = d3.scaleLinear().domain([0, d3.max(rows, (d) => d.share)]).nice().range([left, W - 50]);
    el.innerHTML = `<div class="chart"></div>`;
    const svg = d3.select(el.firstChild).append("svg").attr("viewBox", [0, 0, W, H]).style("max-width", W + "px")
      .attr("role", "img").attr("aria-label", "Share of labelled steps by area");
    const g = svg.selectAll("g").data(rows).join("g").attr("transform", (d, i) => `translate(0,${i * rowH})`);
    g.append("text").attr("class", "label-sm").attr("x", left - 6).attr("y", rowH / 2).attr("dy", "0.35em").attr("text-anchor", "end").text((d) => `${d.code} ${d.short}`);
    g.append("rect").attr("x", left).attr("y", 4).attr("height", rowH - 8).attr("width", (d) => x(d.share) - left).attr("fill", (d) => S.color(d.code));
    g.append("text").attr("class", "label-sm num").attr("x", (d) => x(d.share) + 4).attr("y", rowH / 2).attr("dy", "0.35em").text((d) => S.fmt.pct(d.share));
  };

  // ---------------------------------------------------------------- interval (forest) plot
  /* rows: [{label, est, lo, hi, role, group, note, highlight}] ; role in result|baseline|control|secondary|context */
  const ROLE = { result: ["--red", "circle"], baseline: ["--blue", "square"], control: ["--gray-dark", "diamond"],
                 secondary: ["--red-light", "triangle"], context: ["--gray", "triangle"] };
  S.ROLE = ROLE;
  S.symbol = (role) => d3.symbol().type({ circle: d3.symbolCircle, square: d3.symbolSquare, diamond: d3.symbolDiamond, triangle: d3.symbolTriangle }[ROLE[role][1]]);
  S.forest = function (el, rows, o = {}) {
    const W = o.width || 640, left = o.left || 210, right = o.right || 70, rowH = o.rowH || 30, top = 28;
    const H = top + rows.length * rowH + 46;
    const vals = rows.flatMap((r) => [r.lo ?? r.est, r.hi ?? r.est]).concat(o.domainExtra || []);
    const x = d3.scaleLinear().domain(o.domain || d3.extent(vals)).nice().range([left, W - right]);
    el.innerHTML = `<div class="chart"></div>`;
    const svg = d3.select(el.firstChild).append("svg").attr("viewBox", [0, 0, W, H]).style("max-width", W + "px")
      .attr("role", "img").attr("aria-label", o.aria || "Estimates with 95% intervals");
    svg.append("g").attr("class", "axis").attr("transform", `translate(0,${H - 40})`).call(d3.axisBottom(x).ticks(6));
    svg.append("g").attr("class", "grid").selectAll("line").data(x.ticks(6)).join("line").attr("x1", x).attr("x2", x).attr("y1", top - 6).attr("y2", H - 40);
    if (o.band) svg.append("rect").attr("x", x(o.band[0])).attr("width", x(o.band[1]) - x(o.band[0])).attr("y", top - 6).attr("height", H - 34 - top)
      .attr("fill", css("--blue-tint")).attr("opacity", 0.9);
    if (o.ref != null) {
      svg.append("line").attr("class", "ref").attr("x1", x(o.ref)).attr("x2", x(o.ref)).attr("y1", top - 10).attr("y2", H - 40);
      svg.append("text").attr("class", "label-sm").attr("x", x(o.ref)).attr("y", top - 14).attr("text-anchor", "middle").text(o.refLabel || "");
    }
    if (o.bandLabel) svg.append("text").attr("class", "label-sm").attr("x", x(o.band[1]) + 4).attr("y", top + 4).text(o.bandLabel);
    if (o.xlabel) svg.append("text").attr("class", "label-sm").attr("x", (left + W - right) / 2).attr("y", H - 4).attr("text-anchor", "middle").text(o.xlabel);
    const g = svg.append("g").selectAll("g").data(rows).join("g").attr("transform", (d, i) => `translate(0,${top + i * rowH + rowH / 2})`);
    g.filter((d) => d.group).append("text").attr("x", 0).attr("y", -rowH / 2 + 2).attr("class", "label-sm").style("font-weight", 600).text((d) => d.group);
    g.append("text").attr("class", "label").attr("x", left - 10).attr("dy", "0.35em").attr("text-anchor", "end")
      .style("font-weight", (d) => (d.highlight ? 600 : null)).text((d) => d.label);
    g.filter((d) => d.lo != null).append("line").attr("x1", (d) => x(d.lo)).attr("x2", (d) => x(d.hi))
      .attr("stroke", (d) => css(ROLE[d.role || "result"][0])).attr("stroke-width", 2);
    g.append("path").attr("transform", (d) => `translate(${x(d.est)},0)`).attr("d", (d) => S.symbol(d.role || "result").size(d.highlight ? 110 : 70)())
      .attr("fill", (d) => (d.hollow ? css("--surface") : css(ROLE[d.role || "result"][0])))
      .attr("stroke", (d) => css(ROLE[d.role || "result"][0])).attr("stroke-width", 1.5);
    g.append("text").attr("class", "label-sm num").attr("x", W - right + 8).attr("dy", "0.35em")
      .text((d) => (o.signed ? S.fmt.signed(d.est) : d.est.toFixed(o.digits ?? 2)) + (d.lo != null && o.showCI ? "" : ""));
    g.on("mousemove", (ev, d) => S.tip(`<b>${d.label}</b><br>${o.signed ? S.fmt.signed(d.est) : d.est.toFixed(3)}${d.lo != null ? ` [${d.lo.toFixed(3)}, ${d.hi.toFixed(3)}]` : " (interval not copied yet)"}${d.note ? "<br>" + d.note : ""}`, ev))
      .on("mouseleave", () => S.tip(null));
  };
  S.forestTable = (el, rows, o = {}) => {
    el.innerHTML = `<div class="scroll"><table class="data"><thead><tr><th>${o.head || "Estimate"}</th><th class="n">value</th><th class="n">95% interval</th><th>note</th></tr></thead><tbody>${
      rows.map((r) => `<tr><td>${r.group ? r.group + ": " : ""}${r.label}</td><td class="n">${o.signed ? S.fmt.signed(r.est) : r.est.toFixed(3)}</td><td class="n">${r.lo != null ? `${r.lo.toFixed(3)} to ${r.hi.toFixed(3)}` : "–"}</td><td>${r.note || ""}</td></tr>`).join("")
    }</tbody></table></div>`;
  };
  /* figure with a chart / table toggle */
  S.toggle = (host, drawChart, drawTable) => {
    host.innerHTML = `<div class="ctrl"><span class="seg" role="group" aria-label="View"><button aria-pressed="true" data-v="c">Chart</button><button aria-pressed="false" data-v="t">Table</button></span></div><div class="body"></div>`;
    const body = host.querySelector(".body");
    const set = (v) => { host.querySelectorAll(".seg button").forEach((b) => b.setAttribute("aria-pressed", b.dataset.v === v)); (v === "c" ? drawChart : drawTable)(body); };
    host.querySelectorAll(".seg button").forEach((b) => b.addEventListener("click", () => set(b.dataset.v)));
    set("c");
  };

  // ---------------------------------------------------------------- proofs
  const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  S.esc = esc;
  S.runs = (steps) => {
    const r = [];
    steps.forEach((s) => { if (!r.length || r[r.length - 1].area !== s.area) r.push({ area: s.area, n: 1 }); else r[r.length - 1].n++; });
    return r;
  };
  S.proofCard = (p, o = {}) => {
    const runs = S.runs(p.steps), C = S.cardColors(p.steps);
    const strip = p.steps.map((s, i) => `<span title="step ${s.i}: ${s.area} ${esc(S.areaName[s.area] || "")}" class="${i && p.steps[i - 1].area !== s.area ? "sw" : ""}" style="background:${C[s.area]}"></span>`).join("");
    const path = runs.map((r) => `${S.chip(r.area, C[r.area])}<span class="meta"> ×${r.n}</span>`).join(" → ");
    const hasText = p.steps.some((s) => s.tactic);
    return `<article class="proof"><div class="head"><span class="name">${esc(p.theorem || p.id)}</span>
      <span class="meta">${p.steps.length} labelled steps · ${runs.length - 1} switch${runs.length === 2 ? "" : "es"}</span></div>
      ${p.file ? `<div class="meta mono">${esc(p.file)}</div>` : ""}
      <div class="strip" aria-hidden="true">${strip}</div><div class="runs">${path}</div>
      ${hasText ? `<details ${o.open ? "open" : ""}><summary>Show the steps${p.steps.some((s) => s.goal) ? " and goals" : ""}</summary><table class="stepsTable"><tbody>${
        p.steps.map((s, i) => `<tr class="${i && p.steps[i - 1].area !== s.area ? "switch" : ""}"><td class="k">${s.i}</td><td class="a">${S.chip(s.area, C[s.area])}</td><td><pre>${esc(s.tactic)}</pre>${s.goal ? `<pre class="goal">${esc(s.goal)}</pre>` : ""}</td></tr>`).join("")
      }</tbody></table><p class="meta">A thick line marks a step whose area differs from the step before. Striped colours mark areas outside the charts' top eight.</p></details>` : ""}
    </article>`;
  };
  S.proofBrowser = (el, proj, o = {}) => {
    S.usePalette(proj);
    const areas = [...new Set(proj.examples.flatMap((p) => p.steps.map((s) => s.area)))].sort();
    el.innerHTML = `<div class="filters"><input type="search" placeholder="Search theorem or file" aria-label="Search theorem or file">
      <label>Visits <select class="a1"><option value="">any area</option>${areas.map((a) => `<option value="${a}">${a} ${esc(S.areaName[a] || "")}</option>`).join("")}</select></label>
      <label>and <select class="a2"><option value="">any area</option>${areas.map((a) => `<option value="${a}">${a} ${esc(S.areaName[a] || "")}</option>`).join("")}</select></label>
      <label>Switches <select class="nsw"><option value="">any</option><option value="1">1</option><option value="2">2</option><option value="3">3 or more</option></select></label>
      <span class="meta count"></span></div><div class="proofs"></div><div class="btns"><button class="btn small more">Show more</button></div>`;
    const list = el.querySelector(".proofs"), more = el.querySelector(".more");
    let shown = o.n || 8, cur = [];
    const apply = () => {
      const q = el.querySelector("input").value.toLowerCase(), a1 = el.querySelector(".a1").value, a2 = el.querySelector(".a2").value, ns = el.querySelector(".nsw").value;
      cur = proj.examples.filter((p) => {
        const r = S.runs(p.steps).length - 1, set = new Set(p.steps.map((s) => s.area));
        return (!q || (p.theorem || p.id).toLowerCase().includes(q) || (p.file || "").toLowerCase().includes(q)) &&
          (!a1 || set.has(a1)) && (!a2 || set.has(a2)) && (!ns || (ns === "3" ? r >= 3 : r === +ns));
      });
      list.innerHTML = cur.slice(0, shown).map((p) => S.proofCard(p)).join("") || `<p class="meta">No example proof matches.</p>`;
      el.querySelector(".count").textContent = `${cur.length} of ${proj.examples.length} example proofs`;
      more.style.display = cur.length > shown ? "" : "none";
    };
    el.querySelectorAll("input,select").forEach((x) => x.addEventListener("input", () => { shown = o.n || 8; apply(); }));
    more.addEventListener("click", () => { shown += 8; apply(); });
    apply();
  };

  // ---------------------------------------------------------------- label source line
  S.labelNote = (proj) => proj.labels.kind === "judge"
    ? `<span class="badge">Labels: ${esc(proj.labels.label)}</span>`
    : `<span class="badge" title="The judges' step labels for this project are on their way; this view uses the areas of the lemmas each step cites, which show much weaker order (see Method).">Labels: ${esc(proj.labels.label)}</span>`;
})();
/* Fill <span data-n="path.to.value" data-f="ci|r|r3|pct|int|signed|ci3"> from docs/data/numbers.json (quoted block). */
(function () {
  const S = window.Site;
  S.get = (obj, path) => path.split(".").reduce((o, k) => (o == null ? o : o[k]), obj);
  S.fillNumbers = (q) => {
    document.querySelectorAll("[data-n]").forEach((el) => {
      const v = S.get(q, el.dataset.n), f = el.dataset.f || "r";
      if (v == null) return;
      if (f === "ci") el.textContent = `${(+v[0]).toFixed(2)} [${(+v[1]).toFixed(2)}, ${(+v[2]).toFixed(2)}]`;
      else if (f === "cipct") el.textContent = `${v[0]}% [${v[1]}, ${v[2]}]`;
      else if (f === "est") el.textContent = (+v[0]).toFixed(2);
      else if (f === "int") el.textContent = S.fmt.int(v);
      else if (f === "raw") el.textContent = v;
      else el.textContent = S.fmt[f] ? S.fmt[f](v) : v;
    });
  };
  S.ready = (fn) => (document.readyState === "loading" ? document.addEventListener("DOMContentLoaded", fn) : fn());
  S.short = (c) => (c === "other" ? "Other" : S.areaName[c] || c);
  S.onNumbers = (fn) => S.ready(() => S.json("data/numbers.json").then((n) => {
    Object.entries(n.areas || {}).forEach(([c, a]) => { if (!S.areaName[c]) S.areaName[c] = a.short; });
    S.fillNumbers(n.quoted); fn && fn(n);
  }));
  S.caseRows = (projects, q, highlight) => {
    // switch ratio against a shuffle, per project and labeller (Claude judges, Step judge, premise folders)
    const rows = [];
    projects.forEach((p) => {
      const r = (q.cases[p.slug] || {});
      if (r.claude) rows.push({ label: `${p.name} · Claude`, est: r.claude.ratio, role: "result", note: r.claude.note, slug: p.slug, highlight: p.slug === highlight });
      if (r.step) rows.push({ label: `${p.name} · Step`, est: r.step.ratio, lo: r.step.lo, hi: r.step.hi, role: "baseline", note: r.step.note, slug: p.slug, highlight: p.slug === highlight });
    });
    return rows;
  };
})();
