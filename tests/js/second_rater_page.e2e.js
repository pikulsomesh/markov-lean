// End-to-end check of the second-rater page in jsdom (not part of pytest: needs Node and `npm install jsdom`).
//   python scripts/build_rater_kit.py --out /tmp/kit --no-guide
//   mkdir -p /tmp/out && node tests/js/second_rater_page.e2e.js /tmp/kit/second-rater-kit/labelling-page.html /tmp/out
const fs = require("fs");
const { JSDOM } = require("jsdom");
const html = fs.readFileSync(process.argv[2], "utf8");
const outDir = process.argv[3];
const assert = (c, m) => { if (!c) { console.error("FAIL:", m); process.exit(1); } else console.log("ok:", m); };

function open(saved) {
  const dom = new JSDOM(html, { runScripts: "dangerously", url: "http://localhost/labelling-page.html", pretendToBeVisual: true,
    beforeParse(w) {
      if (saved) for (const [k, v] of Object.entries(saved)) w.localStorage.setItem(k, v);
      w.URL.createObjectURL = () => "blob:x"; w.URL.revokeObjectURL = () => {};
      w.HTMLAnchorElement.prototype.click = function () { w.__downloads = (w.__downloads || []).concat(this.download); };
      w.confirm = () => true;
    } });
  return dom.window;
}
const typeQ = (w, v) => { const q = w.document.getElementById("q"); q.value = v; q.dispatchEvent(new w.Event("input")); };
const key = (w, el, k) => el.dispatchEvent(new w.KeyboardEvent("keydown", { key: k, bubbles: true }));
const $ = (w, id) => w.document.getElementById(id);
const dump = (w) => { const o = {}; for (let i = 0; i < w.localStorage.length; i++) { const k = w.localStorage.key(i); o[k] = w.localStorage.getItem(k); } return o; };

// 1. first visit
let w = open(null);
assert(!$(w, "startScreen").hidden && $(w, "labelScreen").hidden, "start screen shows first");
assert($(w, "continueCard").hidden, "no continue box on first visit");
assert($(w, "storageBanner").hidden, "storage works, no red banner");
$(w, "codeInput").value = "bad code!"; $(w, "startBtn").click();
assert(!$(w, "codeErr").hidden, "invalid rater code is refused");
$(w, "codeInput").value = " r1 "; $(w, "startBtn").click();
assert(!$(w, "labelScreen").hidden, "label screen after start");
assert($(w, "who").textContent === "Rater R1", "code normalised to R1");
assert($(w, "count").textContent === "0 / 200 answered", "progress 0 / 200");
const first = $(w, "itemno").textContent; console.log("   first goal:", first);
assert($(w, "goal").textContent.includes("⊢"), "goal text with ⊢ shown");
assert($(w, "list").querySelectorAll(".code[data-code]").length === 63, "63 MSC classes listed");

// 2. answers
typeQ(w, "11");
assert($(w, "count").textContent === "1 / 200 answered", "typing 11 answers and advances");
assert($(w, "save").textContent.includes("saved"), "saved indicator");
typeQ(w, "?"); assert($(w, "unsureBtn").classList.contains("on"), "? turns unsure on");
typeQ(w, "54");
typeQ(w, "-");
typeQ(w, "general topo"); key(w, $(w, "q"), "Enter");
$(w, "list").querySelector('.code[data-code="28"]').dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
assert($(w, "count").textContent === "5 / 200 answered", "five answers by digits, unsure, can't tell, word+Enter, click");
let st = JSON.parse(Object.values(dump(w))[0]).raters.R1;
const ord = st.order, L = st.labels;
assert(L[ord[0]].msc === "11" && !L[ord[0]].unsure, "goal 1 = 11");
assert(L[ord[1]].msc === "54" && L[ord[1]].unsure === 1, "goal 2 = 54 unsure");
assert(L[ord[2]].cant_tell === 1, "goal 3 = can't tell");
assert(L[ord[3]].msc === "54", "goal 4 = 54 from the words general topo");
assert(L[ord[4]].msc === "28", "goal 5 = 28 by click");

// 3. go back and change; toggle unsure on an existing answer
typeQ(w, "["); typeQ(w, "[");          // back to goal 4
assert($(w, "itemno").textContent.startsWith("Goal 4 of 200"), "[ goes back");
typeQ(w, "?");                          // toggles unsure on the saved answer
st = JSON.parse(Object.values(dump(w))[0]).raters.R1;
assert(st.labels[ord[3]].unsure === 1, "? on an answered goal marks it unsure");
typeQ(w, "13");                         // change the answer
st = JSON.parse(Object.values(dump(w))[0]).raters.R1;
assert(st.labels[ord[3]].msc === "13" && st.labels[ord[3]].unsure === 1, "changing an answer replaces it and keeps its unsure mark");
assert(!$(w, "unsureBtn").classList.contains("on"), "unsure is off again on the next new goal");
assert($(w, "count").textContent === "5 / 200 answered", "count unchanged after edit");
$(w, "dots").querySelectorAll("span")[1].dispatchEvent(new w.MouseEvent("click", { bubbles: true }));
assert($(w, "itemno").textContent.startsWith("Goal 2 of 200"), "grid square jumps to goal 2");
assert($(w, "badge").textContent.includes("54 (unsure)"), "badge shows saved answer");
$(w, "guideBtn").click(); assert(!$(w, "overlay").hidden && !$(w, "guidePanel").hidden, "guide opens");
key(w, w.document, "Escape"); assert($(w, "overlay").hidden, "Esc closes guide");
fs.writeFileSync(outDir + "/order_R1.json", JSON.stringify(ord));

// 4. reload: same storage, new page
const saved = dump(w);
w = open(saved);
assert(!$(w, "continueCard").hidden && $(w, "continueList").textContent.includes("Continue as R1 · 5 of 200 done"), "reload offers Continue as R1 · 5 of 200");
$(w, "continueList").querySelector("button").click();
assert($(w, "count").textContent === "5 / 200 answered", "answers survive reload");
assert($(w, "itemno").textContent.startsWith("Goal 6 of 200"), "resumes at first unanswered goal (6)");

// 5. partial export
$(w, "exportBtn").click();
assert((w.__downloads || []).includes("second-rater-R1.json"), "download named second-rater-R1.json");
const part = JSON.parse(w.__lastExport);
assert(part.n_answered === 5 && part.complete === false && part.rater === "R1", "partial export has 5 answers");
fs.writeFileSync(outDir + "/partial-R1.json", w.__lastExport);

// 6. finish all 200 with a spread of codes
const codes = ["05", "11", "13", "20", "26", "28", "46", "54", "60", "18"];
for (let i = 0; i < 300 && $(w, "donePanel").hidden; i++) typeQ(w, codes[i % codes.length]);
assert(!$(w, "donePanel").hidden, "done panel after the last answer");
assert($(w, "count").textContent === "200 / 200 answered", "200 / 200");
$(w, "doneExportBtn").click();
const full = JSON.parse(w.__lastExport);
assert(full.complete && full.n_answered === 200 && full.labels.length === 200, "complete export");
fs.writeFileSync(outDir + "/second-rater-R1.json", w.__lastExport);
assert($(w, "backupBanner").hidden, "no backup reminder when complete");

// 7. backup reminder at 40 for a second rater, and exit/switch
$(w, "exitBtn").click(); $(w, "codeInput").value = "R2"; $(w, "startBtn").click();
for (let i = 0; i < 40; i++) typeQ(w, "11");
assert(!$(w, "backupBanner").hidden, "backup reminder after 40 answers");
w.document.getElementById("backupNow").click();
assert($(w, "backupBanner").hidden, "reminder hides after a backup");
const st2 = JSON.parse(Object.values(dump(w))[0]);
assert(Object.keys(st2.raters).sort().join() === "R1,R2", "two raters kept apart in one browser");
assert(JSON.stringify(st2.raters.R1.order) !== JSON.stringify(st2.raters.R2.order), "different order per rater");

// 8. import into an empty browser
w = open(null);
const res = w.eval(`importData(${JSON.stringify(part)})`);
assert(res.ok && res.n === 5, "import of a downloaded file restores 5 answers");
$(w, "continueList").querySelector("button") || w.eval("showStart()");
w.eval("showStart()");
assert($(w, "continueList").textContent.includes("Continue as R1 · 5 of 200 done"), "imported rater can continue");
const bad = w.eval(`importData(${JSON.stringify({ ...part, kit_id: "000000000000" })})`);
assert(!bad.ok, "file from another kit is refused");

// 9. copy fallback
w.eval("begin('R1')"); w.eval("showCopy()");
assert($(w, "copyBox").value.includes('"rater": "R1"'), "copy-as-text fallback shows the results");
console.log("ALL PASSED");
