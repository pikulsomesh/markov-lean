# Labelling 200 goals on the Mac Mini: step-by-step guide

You will label the area of mathematics of 200 Lean goals, one at a time, in a page that runs only on your Mac.
The page shows **only the goal**: no theorem name, no statement, no tactic and none of the judges' labels.
Every answer is saved the moment you give it, so you can stop and come back as often as you like.

What you need: the Mac Mini, Terminal, a web browser (Safari or Chrome), and the GitHub login you already use
to push from the Mac. No Python packages, no API keys and no internet connection while labelling.

Nothing else in the project runs on the Mac during this.

---

## Part 1. Get the labelling kit (once)

### Step 1. Open Terminal

Press **Cmd + Space**, type `Terminal`, press **Return**. A window opens with a prompt that ends in `%`, for example:

```
somesh@Mac-mini ~ %
```

You type each command below after the `%` and press **Return**.

### Step 2. Download the kit into your home folder

Copy and paste this whole line, then press **Return**:

```bash
git clone --depth 1 -b claude/blind-step-labels https://github.com/pikulsomesh/markov-lean.git ~/markov-lean-blind
```

What you should see (the numbers will differ):

```
Cloning into '/Users/somesh/markov-lean-blind'...
remote: Enumerating objects: ...
Receiving objects: 100% ...
Resolving deltas: 100% ...
```

This makes a new folder `markov-lean-blind` in your home folder. It does not touch your existing `markov-lean`
folder or its edits. It is in your home folder rather than `/tmp` on purpose: macOS empties `/tmp` when the Mac
restarts, and your labels would go with it.

If you see `fatal: destination path ... already exists`, you already have the kit: skip to Step 3.

### Step 3. Go into the kit folder

```bash
cd ~/markov-lean-blind
```

The prompt now ends in `markov-lean-blind %`.

### Step 4. Check that Python 3 is there

```bash
python3 --version
```

You should see something like `Python 3.9.6` or higher. Any Python 3 works. If instead a window pops up asking to
install the "command line developer tools", click **Install**, wait for it to finish, then run the command again.

---

## Part 2. Label

### Step 5. Start the page

In the same Terminal window (prompt ending in `markov-lean-blind %`):

```bash
python3 scripts/blind_labels.py
```

Terminal prints:

```
Labelling page: http://127.0.0.1:8766/
0 of 200 goals labelled (0 can't tell, 0 unsure).
Leave this Terminal window open while you label. Press Ctrl-C here to stop; every answer is already saved.
```

Your browser opens the page by itself after a second. If it does not, copy the address
`http://127.0.0.1:8766/` from Terminal into the browser's address bar. (If the first line says
`Port 8766 is busy, trying the next one.`, use the address printed on the `Labelling page:` line, for example
`http://127.0.0.1:8767/`.)

**Leave this Terminal window open** the whole time you label. You can minimise it.

### Step 6. Know the page

The page has a bar across the top, a large panel on the left and a column of three panels on the right.

```
+----------------------------------------------------------------------------------------------+
| Area of each goal (goal text only)  [=====-----]  12 / 200 labelled  40 s per step ...  saved [Guide] |
+-----------------------------------------------------------+----------------------------------+
| Step 13 of 200 · b013                        labelled 11  | [ type 2 digits, or a word     ] |
|                                                           |  Common in Mathlib               |
| GOAL BEFORE THIS STEP: LABEL THIS                         |  03 Mathematical logic ...       |
|  x : ℕ                       <- hypotheses (grey)         |  05 Combinatorics                |
|  hx : Nat.Prime x                                         |  ...                             |
|  ⊢ 2 ≤ x                     <- target (highlighted)      |  All other classes               |
|                                                           |  00 General ...                  |
| HOW TO LABEL (short rules, same as Part 4 below)          +----------------------------------+
|                                                           | No label yet                     |
|                                                           | [Unsure ?] [Can't tell -] [← [] [] →] |
|                                                           | RECENT  11 Number theory  26 ... |
|                                                           | NOTE (OPTIONAL) [              ] |
|                                                           +----------------------------------+
|                                                           | keyboard keys ...                |
|                                                           | ALL ITEMS (CLICK TO JUMP)        |
|                                                           | ■■■■■■■■■■■■□□□□□□□□□□□□□□□□□□  |
+-----------------------------------------------------------+----------------------------------+
```

- **Top bar, left to right:** the page title; a progress bar; the count `N / 200 labelled`; your pace; the word
  `saved` in green after each answer (or `NOT SAVED to the file` in red, see Part 6); a **Guide** button that
  shows or hides the labelling rules.
- **Left panel:** the step number (`Step 13 of 200`) and the item code (`b013`). If you have already labelled
  this goal, a small badge on the right says what you gave. Below is the **goal**: the lines above the line that
  starts with `⊢` are the hypotheses (variables, types and facts available); the line starting with `⊢` is what is
  left to prove. Under the goal is the **How to label** box.
- **Right column, first panel:** the **search box** (the cursor is already in it) and under it the list of
  MSC 2020 two-digit areas. The list starts with the areas common in Mathlib, then all the others.
- **Right column, second panel:** your current answer for this goal (`No label yet` until you answer); four
  buttons: **Unsure ?**, **Can't tell -**, **← [** (previous goal) and **] →** (next goal); **Recent**, the
  codes you used lately (click one to use it again); and a **Note** box for anything odd (optional).
- **Right column, third panel:** the keyboard keys, and a grid of 200 small squares, one per goal: grey = not
  yet labelled, coloured = labelled, amber = unsure, dark grey = can't tell. The square with an outline is the
  goal on screen. Click any square to jump to that goal.

### Step 7. Give an answer

For each goal, read the hypotheses and the `⊢` line, decide the area (Part 4), then do **one** of these:

- **Type the two digits** of the area in the search box, for example `1` `1` for Number theory. The answer is
  saved and the next goal appears at once. No need to press Return.
- **Or type a word** (for example `topo`, `measure`, `prob`), use **↓ / ↑** to highlight a line, press **Return**.
- **Or click** a line in the list, or a code under **Recent**.

To mark an answer **unsure**, press **?** (Shift + /) or click **Unsure ?** *before* you pick the area: the button turns
on, then type the two digits. To mark a goal **can't tell**, press **-** (minus) or click **Can't tell -**.

After each answer the top bar shows `saved` in green, the count goes up by one and the next unlabelled goal appears.

### Step 8. Go back and change an answer

Press **[** (or click **← [**) to go back one goal; press **]** (or **] →**) to go forward. Or click a square in
the grid. Then give the new answer as in Step 7; it replaces the old one. To change only the unsure mark of an
answer you already gave, go to that goal and press **?** (or click **Unsure ?**).

### Step 9. Stop for now

Any time: click into the Terminal window and press **Control + C**. Terminal prints, for example:

```
Stopped. 57 of 200 goals labelled (0 can't tell, 4 unsure).
```

Close the browser tab. Everything you answered is in the file `data/expert/blind/labels.csv`.

### Step 10. Come back later

Open Terminal and type:

```bash
cd ~/markov-lean-blind
python3 scripts/blind_labels.py
```

The page opens at the first goal you have not labelled.

### Step 11. Check whether you are finished

With the page closed, in Terminal (in `~/markov-lean-blind`):

```bash
python3 scripts/blind_labels.py status
```

When everything is done it prints:

```
200 of 200 goals labelled (… can't tell, … unsure).  All done: run `python3 scripts/blind_labels.py push`.
```

The page also says **All done.** in the right column when the last goal is answered.

---

## Part 3. Send the labels back

### Step 12. Push

Stop the page first (Control + C), then in `~/markov-lean-blind`:

```bash
python3 scripts/blind_labels.py push
```

It prints the status line, then:

```
pushed to expert-labels-blind: data/expert/blind/labels.csv
```

This uses the same script you use to hand over Mac files: it makes a temporary clone in `/tmp`, puts
`labels.csv` on the branch `expert-labels-blind` and pushes it. Your kit folder is not changed. You can push
part-way through as a backup and push again at the end; each push adds a new commit to the same branch.

Then tell me it's pushed. The analysis runs as soon as the file is on the branch.

---

## Part 4. Labelling rules (please read once before you start)

1. **Label the goal, not the proof.** You will not see the theorem. Ask: "if this goal were stated as a short
   lemma on its own, which MSC two-digit area would a working mathematician file it under?"
2. **Use the hypotheses too.** The types and structures above `⊢` often decide the area: `[NormedSpace 𝕜 E]`
   points to functional analysis, `[MeasurableSpace α]` and `μ : Measure α` to measure theory, `(p : ℕ)
   [Fact p.Prime]` to number theory, `[Group G]` to group theory, `[TopologicalSpace X]` to general topology.
   If the hypotheses and the `⊢` line point to different areas, go by what the `⊢` line is about.
3. **Do not guess the whole proof's subject.** A goal like `⊢ 0 < 2` inside what looks like an analysis setting is
   still elementary arithmetic; give the area the goal itself is about (the hypotheses can tell you which).
4. **Always pick the closest area.** If it is a guess, or two areas fit about equally well, press **?** first
   (unsure), then pick the one you lean to. Unsure answers still count; they are analysed both with and without.
5. **Can't tell only for goals with no mathematical content**, such as `⊢ True` or a goal that is nothing but a
   renamed variable. Use it rarely.
6. **The tactic does not matter.** You are not shown it, and words like `simp`, `ring` or `omega` say nothing about
   the area anyway.
7. **Be consistent.** If two goals look alike, give them the same area. Use the **Recent** chips for areas you
   keep using.
8. **Do not look up the answers.** Don't search for the hypotheses online and don't open the files in
   `data/expert/blind/` other than through the page: `design.csv` there contains the judges' labels.
9. **Take the time a careful label needs.** There is no target time.

Codes you will probably use most: 03 logic, 05 combinatorics, 06 order and lattices, 11 number theory, 12 fields
and polynomials, 13 commutative algebra, 14 algebraic geometry, 15 linear algebra, 16 associative rings,
18 category theory, 20 group theory, 22 topological groups, 26 real functions, 28 measure and integration,
30 complex functions, 40 sequences and series, 46 functional analysis, 47 operator theory, 51 geometry,
52 convex geometry, 54 general topology, 55 algebraic topology, 57 manifolds, 60 probability, 68 computer science.
The full list of 63 is in the page.

---

## Part 5. What the 200 goals are (for context; it does not change how you label)

They are the two ends of 100 consecutive step pairs from the pilot proofs: 50 pairs where the two judges agreed
that the area **changes** between the steps, and 50 pairs where they agreed it **stays**. The page mixes them in a
random order and never shows which is which. Your labels give, for each kind of pair, how often you also see a
change, and from that a corrected share of steps that change area, with 95% intervals. Your labelling time is not
used in the paper.

---

## Part 6. What to do if…

- **Terminal says `Port 8766 is busy, trying the next one.`** Nothing to do: use the address on the
  `Labelling page:` line. If it says `No free port between 8766 and 8775`, an old copy of the page is still
  running: find its Terminal window and press Control + C there, or restart Terminal, then start again.
- **The browser did not open.** Copy the `http://127.0.0.1:...` address from Terminal into the browser.
- **The page shows a red banner** ("This page needs its little local server" or "Could not reach the local
  server"). The Terminal window was closed or stopped. Do Step 10 again and reload the page (Cmd + R). Any
  answers given while the server was down were kept in the browser and are sent to the file when you reload.
- **The top bar says `NOT SAVED to the file` in red.** Same as above: restart the page (Step 10) and reload.
- **`python3: command not found`, or a window asking to install developer tools.** Click **Install** in that
  window, wait, then run the command again.
- **`git clone` asks for a username and password.** The kit is public, so this should not happen; check the
  command was pasted whole.
- **`push` fails with `Permission denied`, `Authentication failed` or `could not read Username`.** It uses the
  same GitHub login as your usual Mac hand-overs. Try once more; if it still fails, send me the last few lines
  Terminal printed. Your labels are safe in `~/markov-lean-blind/data/expert/blind/labels.csv` whatever happens.
- **`push` says `nothing new to push`.** The branch already has these exact labels.
- **You clicked the wrong area.** Press **[** to go back and give the right one; it replaces the old answer.
- **The goal is very long.** Scroll the left panel; long goals were cut at the same length the judges saw.
- **You want to start over completely.** Stop the page, then delete `data/expert/blind/labels.csv` in the kit
  folder (`rm data/expert/blind/labels.csv`) and clear the browser's copy by opening the page and pressing
  Cmd + Option + I, then typing `localStorage.clear()` in the Console. Only do this if you really mean it.
