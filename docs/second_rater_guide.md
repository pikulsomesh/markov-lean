---
title: "Area of each goal: rater guide"
---

Thank you for helping. This guide explains everything you need, assuming you have never seen the Lean proof language.
Please read Parts 1 to 4 before you start; Parts 5 to 8 are there to look things up.

**In short:** you open one file in your web browser, read 200 short mathematical goals one at a time, and for each one pick
the area of mathematics it is about (a two-digit code from the Mathematics Subject Classification, MSC 2020). Your answers are
saved in the browser as you go, so you can stop and come back whenever you like. At the end you download one results file and
email it back.

| | |
|---|---|
| **What you need** | A laptop or desktop with Chrome, Edge, Firefox or Safari. No internet connection, no account, nothing to install. |
| **Time** | Plan for about 2 to 3 hours in total, in as many sittings as you like. Most goals take well under a minute once you are used to the notation; a few long ones take longer. There is no target time. |
| **What you send back** | One file called `second-rater-<your code>.json` (for example `second-rater-R2.json`). |
| **Your rater code** | The short code you were given with this kit, for example `R2`. Please do not use your name anywhere. |

# Part 1. Open the page

1. **Unzip the kit first.** On Windows, right-click the zip file and choose **Extract All**, then open the new folder. On a Mac,
   double-click the zip file; a folder appears next to it. Do not open the page from inside the zip: Windows would run it from a
   temporary folder and your answers could be lost.
2. **Leave the folder where it is** until you have sent your results. If you move or rename the file `labelling-page.html`,
   some browsers treat it as a new page and will not find your saved answers (you can still recover them; see Part 7).
3. **Double-click `labelling-page.html`.** It opens in your default browser. If it opens in something else (a text editor),
   right-click it, choose **Open with**, and pick Chrome, Edge, Firefox or Safari.
4. **Use a normal window, not a private or incognito window.** Private windows forget everything when they close. Use the same
   browser every time you come back.

# Part 2. Reading a Lean goal

The goals come from proofs written in Lean, a language in which every step of a proof is checked by a computer. A proof
proceeds step by step; before each step, Lean shows the **goal**: what is known and what is left to prove. You will see one
such goal at a time, taken from the middle of a proof. Here is a made-up example:

```
p : ℕ
hp : Nat.Prime p
a : ZMod p
ha : a ≠ 0
⊢ a ^ (p - 1) = 1
```

- **Every line above the `⊢` is a hypothesis**: an object or a fact that is available. Read `name : thing` as "name is a thing".
  `p : ℕ` says "p is a natural number"; `hp : Nat.Prime p` says "hp is the fact that p is prime"; `a : ZMod p` says "a is an
  integer modulo p"; `ha : a ≠ 0` is the fact that a is non-zero. The names (`hp`, `ha`) are just labels.
- **The line that starts with `⊢` is the target**: what is left to prove. Here: a^(p−1) = 1. This is Fermat's little theorem,
  so the area is **11 Number theory**.
- Some goals have **several targets**, each with its own block of hypotheses. Label the goal as a whole; usually the first
  target is the one being worked on.
- A first line such as `case intro.h` or `case pos` only names a sub-case of the proof. Ignore it.
- Very long goals were cut in the middle; you will then see a line `... [truncated] ...`. Label what you can see.

## Notation you will meet

You do not need to understand every symbol. The point is to recognise which area of mathematics the objects belong to.

| You see | It means |
|---|---|
| `ℕ`, `ℤ`, `ℚ`, `ℝ`, `ℂ` | natural numbers (starting at 0), integers, rationals, reals, complex numbers |
| `Fin n` | the numbers 0, 1, …, n−1 |
| `α β ι : Type u_1`, `X : Type*` | arbitrary types; read "let α, β, ι be sets" |
| `inst✝ : Group G`, `[Group G]` | "G is a group". These lines give an object its structure (group, ring, topological space, measure space, normed space...). The `✝` only means the hypothesis has no name of its own; ignore it |
| `f : α → β` | f is a function from α to β; `f x` means f(x) |
| `fun x => x ^ 2` | the function x ↦ x² |
| `↑x`, `⇑f` | x (or f) viewed in a bigger type, e.g. a natural number viewed as a real number. Ignore the arrow |
| `∀ x ∈ s, P x`, `∃ x, P x` | for all x in s, P(x); there exists x with P(x) |
| `¬`, `∧`, `∨`, `→`, `↔` | not, and, or, implies, if and only if |
| `Set α`, `Finset α` | a subset of α; a finite subset of α |
| `s ∩ t`, `s ∪ t`, `sᶜ`, `∅`, `s ⊆ t` | intersection, union, complement, empty set, subset |
| `↥s` | the subset s viewed as a type of its own |
| `∑ i in s, f i`, `∏ i in s, f i` (also written with `∈`) | sum and product over i in s |
| `a ∣ b`, `a % b`, `Nat.Prime p` | a divides b, remainder, p is prime |
| `ZMod n`, `R[X]`, `Polynomial R` | integers mod n; polynomials with coefficients in R |
| `Ideal R`, `Submodule R M`, `Matrix m n R` | an ideal of R, a submodule, a matrix |
| `x⁻¹`, `Rˣ`, `G ⧸ H` | inverse; units of R; quotient of G by H |
| `•` | scalar multiplication, as in c·v |
| `‖x‖`, `dist x y`, `⟪x, y⟫_ℝ` | norm, distance, inner product |
| `𝓝 x`, `Tendsto f atTop (𝓝 a)`, `∀ᶠ` | neighbourhoods of x; f(n) → a as n → ∞; "eventually" |
| `deriv f x`, `HasDerivAt f f' x` | derivative of f at x; f has derivative f' at x |
| `μ : Measure α`, `∫ x, f x ∂μ`, `∀ᵐ x ∂μ` | a measure; the integral of f with respect to μ; "for almost every x" |
| `ℙ`, `𝔼` | probability, expectation |
| `X ⟶ Y`, `F ⥤ G`, `≫`, `≅` | morphism, functor, composition of morphisms, isomorphism (category theory) |
| `≃`, `→+*`, `→ₗ[R]` | bijection (equivalence), ring homomorphism, R-linear map |
| `⋯` | a proof term Lean has hidden; ignore it |
| `:=` inside a hypothesis | a local definition: the name stands for the expression after `:=` |

If a name is unfamiliar, read it as English: `IsCompact s` (s is compact), `Continuous f`, `MeasurableSet s`,
`LinearIndependent ℝ b`, `IsPrimitiveRoot ζ n`. The words in the names are usually enough to place the goal.

# Part 3. What you are choosing

For each goal you pick **one** two-digit class of the Mathematics Subject Classification (MSC 2020): for example
11 Number theory, 54 General topology, 28 Measure and integration. The page lists all 63 classes; the 25 that are common in
this material come first. You can also mark an answer **unsure**, or choose **can't tell**.

## The rules

These are the same rules everyone labelling these goals has used. Please follow them exactly.

1. **Label the goal, not the proof.** You will not see the theorem. Ask: "if this goal were stated as a short lemma on its own,
   which MSC two-digit area would a working mathematician file it under?"
2. **Use the hypotheses too.** The types and structures above `⊢` often decide the area: `[NormedSpace 𝕜 E]` points to
   functional analysis, `[MeasurableSpace α]` and `μ : Measure α` to measure theory, `(p : ℕ) [Fact p.Prime]` to number theory,
   `[Group G]` to group theory, `[TopologicalSpace X]` to general topology. If the hypotheses and the `⊢` line point to different
   areas, go by what the `⊢` line is about.
3. **Do not guess the whole proof's subject.** A goal like `⊢ 0 < 2` inside what looks like an analysis setting is still
   elementary arithmetic; give the area the goal itself is about (the hypotheses can tell you which).
4. **Always pick the closest area.** If it is a guess, or two areas fit about equally well, press **Unsure** and pick the one
   you lean to. Unsure answers still count.
5. **Can't tell only for goals with no mathematical content**, such as `⊢ True` or a goal that is nothing but a renamed
   variable. Use it rarely.
6. **Proof-language words do not matter.** Words like `simp`, `ring` or `omega` name proof steps and say nothing about the area.
7. **Be consistent.** If two goals look alike, give them the same area. Use the **Recent** chips for areas you keep using.
8. **Work alone and do not look up the answers.** Do not search the goals online, do not ask an AI tool, and do not compare
   answers with other raters until everyone has sent their file.
9. **Take the time a careful label needs.** There is no target time.

Codes you will probably use most: 03 logic, 05 combinatorics, 06 order and lattices, 11 number theory, 12 fields and
polynomials, 13 commutative algebra, 14 algebraic geometry, 15 linear algebra, 16 associative rings, 18 category theory,
20 group theory, 22 topological groups, 26 real functions, 28 measure and integration, 30 complex functions, 40 sequences and
series, 46 functional analysis, 47 operator theory, 51 geometry, 52 convex geometry, 54 general topology, 55 algebraic
topology, 57 manifolds, 60 probability, 68 computer science.

# Part 4. Worked examples

These are made up for this guide; none of them is among your 200 goals.

**Example 1: a clear case.**

```
X : Type u_1
inst✝ : TopologicalSpace X
s t : Set X
hs : IsOpen s
ht : IsOpen t
⊢ IsOpen (s ∩ t)
```

X is a topological space, s and t are open sets, and the target is that their intersection is open. Answer: **54 General
topology**. Type `5` `4`.

**Example 2: read what the objects are.**

```
G : Type u_1
inst✝¹ : Group G
inst✝ : Fintype G
H : Subgroup G
⊢ Fintype.card ↥H ∣ Fintype.card G
```

The target is a divisibility between two numbers, which at a glance looks like number theory. But read what the numbers are:
the order of a subgroup H and the order of the finite group G. The target is about groups (it is Lagrange's theorem).
Answer: **20 Group theory**.

**Example 3: two areas fit (unsure).**

```
f : ℝ → ℝ
hf : Continuous f
⊢ ∫ x in 0..1, f x ≤ ∫ x in 0..1, |f x|
```

An inequality between integrals of a continuous real function. Both 26 Real functions and 28 Measure and integration are
reasonable. Press **Unsure**, then pick the one you lean to.

**Example 4: no mathematical content (can't tell).**

```
⊢ True
```

There is nothing to classify. Press **Can't tell** (or the `-` key). This should be rare: a goal such as `⊢ 0 < 2` still has
content (rule 3).

# Part 5. Every screen of the page

## Screen 1: start

When you open the page you see a short welcome and up to three boxes:

- **Continue where you left off** (only if you have answers saved in this browser): one button per rater code, for example
  `Continue as R2 · 57 of 200 done`. Click it to carry on exactly where you stopped.
- **Start**: type your rater code (for example `R2`) and click **Start labelling** (or press Enter). Use 1 to 12 letters or
  digits. Capital and small letters are treated the same.
- **Moved to another browser or computer?**: a **Choose file** button for loading a results file you downloaded earlier (Part 7).

Each rater code gets its own fixed order of the 200 goals, so the order you see is not the order anyone else sees.

## Screen 2: labelling

```
+---------------------------------------------------------------------+
| Area of each goal  Rater R2  [=====-----]  57 / 200 answered        |
| ✓ saved in this browser   [Guide] [Download results] [Exit]         |
+-------------------------------------+-------------------------------+
| Goal 58 of 200 · b117               | [type 2 digits, or a word]    |
|                                     |  COMMON IN MATHLIB            |
| GOAL: LABEL THE AREA OF THIS        |  03 Mathematical logic ...    |
|  x : ℕ           <- hypotheses      |  05 Combinatorics  ...        |
|  hx : Nat.Prime x                   |  ALL OTHER CLASSES ...        |
|  ⊢ 2 ≤ x         <- target          +-------------------------------+
|                                     | No answer yet                 |
|                                     | [Unsure ?] [Can't tell -]     |
|                                     | [← [] [] →]                   |
|                                     | RECENT  11 Number theory ...  |
|                                     | NOTE (OPTIONAL) [           ] |
|                                     +-------------------------------+
|                                     | keyboard keys ...             |
|                                     | ALL GOALS (CLICK TO JUMP)     |
|                                     | ■■■■■■■■■■□□□□□□□□□□□□□□□□□□  |
+-------------------------------------+-------------------------------+
```

- **Top bar**: your rater code, a progress bar, the count `57 / 200 answered`, and `✓ saved in this browser` in green after
  each answer. If it ever says `NOT SAVED` in red, click **Download results** at once (Part 7). **Guide** shows the rules;
  **Download results** saves your results file (you can use it at any time, as often as you like); **Exit** goes back to the
  start screen (your answers stay saved).
- **Left**: the goal number in your order (`Goal 58 of 200`), the goal's code (`b117`, useful if you want to mention a goal in
  an email), and the goal itself. If you have already answered this goal, a badge on the right shows your answer.
- **Right, first box**: the **search box** (the cursor is already in it) and the list of the 63 MSC classes.
- **Right, second box**: your current answer for this goal; the buttons **Unsure ?**, **Can't tell -**, **← [** (previous goal)
  and **] →** (next goal); **Recent**, the codes you used lately (click one to use it again); and a **Note** box for anything odd
  (optional; type the note *before* you answer, or come back to the goal later).
- **Right, third box**: the keyboard keys, and a grid of 200 small squares, one per goal in your order: grey = no answer yet,
  blue = answered, amber = unsure, dark grey = can't tell. The square with an outline is the goal on screen. Click any square
  to jump to that goal.

## Giving an answer

Do **one** of these:

- **Type the two digits** of the class in the search box, for example `1` `1` for Number theory. The answer is saved and the
  next goal appears at once. No need to press Enter.
- **Or type a word** (for example `topo`, `measure`, `prob`, `group`), move with **↓ / ↑** and press **Enter**.
- **Or click** a line in the list, or a code under **Recent**.

To mark an answer **unsure**, press **?** (Shift + /) or click **Unsure ?** before you pick the class: the button turns amber,
then pick the class. You can also add or remove the unsure mark later: go back to the goal and press **?** again.

For **can't tell**, press **-** (minus) or click **Can't tell -**.

After each answer the next goal *without* an answer appears.

## Going back and changing an answer

Press **[** (or click **← [**) to go back one goal, **]** (or **] →**) to go forward, or click a square in the grid. Then give
the new answer; it replaces the old one. The **Unsure** button shows whether the new answer will be marked unsure; press
**?** to switch it before you answer.

## The yellow backup reminder

Every 40 answers a yellow bar suggests downloading a backup copy. Your answers are already saved in the browser; the backup is
only extra safety. Click **Download a backup**. Later downloads simply replace it (your browser may add `(1)` to the name; that
is fine, send the newest one).

## The guide window

**Guide** (or Ctrl+G) opens the rules from Part 3. Close it with **Close**, the Esc key, or a click outside it.

## Screen 3: done

When every goal has an answer, the goal panel is replaced by **All 200 goals have an answer. Thank you!** and a large button,
**Download my results file**. Click it. You can still click any square to change an answer; then download again.

# Part 6. Sending your results back

1. Click **Download my results file** (or **Download results** in the top bar). The file `second-rater-R2.json` (with your
   code) goes to your **Downloads** folder. Some browsers ask where to save it; any place is fine.
2. Reply to the email that brought you this kit and **attach that file**. Do not open or edit it first.
3. If the download does not work, click **download not working?** next to the button: the page shows your results as text.
   Select all of it, copy it, and paste it into the email instead.

The file holds only your rater code, the order you saw, and your answers with their time stamps and notes. It holds no name
and nothing about your computer.

# Part 7. If something goes wrong

- **The page opened but shows no goals, or only text.** Open `labelling-page.html` with a browser (right-click, **Open with**).
- **A red bar says the browser is not letting the page save.** You are probably in a private window. Close it, open the file
  in a normal window and start again. If you must carry on, click **Download results** often.
- **My saved answers are gone** (new browser, moved file, cleared history). On the start screen, use **Moved to another browser
  or computer?** and choose the newest results file you downloaded. The page carries on from there. This is why the backup
  reminder is there.
- **I chose the wrong class.** Go back with **[** and choose again.
- **I typed the wrong rater code.** Click **Exit** and start again with the right code. Tell us in your email if you answered
  any goals under the wrong code.
- **Two people share one computer.** That is fine: each rater code is saved separately. Use your own code each time.
- **A goal is very long.** Scroll inside the goal box. Long goals were cut in the middle (`... [truncated] ...`).
- **The symbols look like empty boxes.** Your browser is missing a font. Try another browser (Chrome or Edge on Windows,
  Safari or Chrome on a Mac usually show them all).

# Part 8. All 63 classes

The search box finds them by number or by word. For reference:

00 General and overarching topics; collections · 01 History and biography · 03 Mathematical logic and foundations ·
05 Combinatorics · 06 Order, lattices, ordered algebraic structures · 08 General algebraic systems · 11 Number theory ·
12 Field theory and polynomials · 13 Commutative algebra · 14 Algebraic geometry · 15 Linear and multilinear algebra; matrix
theory · 16 Associative rings and algebras · 17 Nonassociative rings and algebras · 18 Category theory; homological algebra ·
19 K-theory · 20 Group theory and generalizations · 22 Topological groups, Lie groups · 26 Real functions · 28 Measure and
integration · 30 Functions of a complex variable · 31 Potential theory · 32 Several complex variables and analytic spaces ·
33 Special functions · 34 Ordinary differential equations · 35 Partial differential equations · 37 Dynamical systems and ergodic
theory · 39 Difference and functional equations · 40 Sequences, series, summability · 41 Approximations and expansions ·
42 Harmonic analysis on Euclidean spaces · 43 Abstract harmonic analysis · 44 Integral transforms, operational calculus ·
45 Integral equations · 46 Functional analysis · 47 Operator theory · 49 Calculus of variations and optimal control;
optimization · 51 Geometry · 52 Convex and discrete geometry · 53 Differential geometry · 54 General topology · 55 Algebraic
topology · 57 Manifolds and cell complexes · 58 Global analysis, analysis on manifolds · 60 Probability theory and stochastic
processes · 62 Statistics · 65 Numerical analysis · 68 Computer science · 70 Mechanics of particles and systems · 74 Mechanics
of deformable solids · 76 Fluid mechanics · 78 Optics, electromagnetic theory · 80 Classical thermodynamics, heat transfer ·
81 Quantum theory · 82 Statistical mechanics, structure of matter · 83 Relativity and gravitational theory · 85 Astronomy and
astrophysics · 86 Geophysics · 90 Operations research, mathematical programming · 91 Game theory, economics, finance, and other
social and behavioral sciences · 92 Biology and other natural sciences · 93 Systems theory; control · 94 Information and
communication theory, circuits · 97 Mathematics education
