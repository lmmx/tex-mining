# Cold-start friction log: tex-gloss + tex-marginalia on `doc/score-diffusion.md`

Tester: a Claude Code subagent with no prior knowledge of texmine. I used only the two SKILL.md files,
their `references/`, `scripts/texmine` (read as a shell script), and `--help` output. I did not read the
repository or the installed package source. `C` is the sandbox root
(`<sandbox>`).
Package version: `texmine 0.1.0` (wheel in the venv).

Severity: **S1** blocks or silently corrupts the run, **S2** wrong or misleading result or guidance,
**S3** minor or cosmetic.

---

## 0. Harness limitation (not a skill bug, but it affects the test)

- **No Agent/Task tool in this harness.** The skill requires isolated jobs (F001–F004, T001, D001) to go to
  "a fresh context". I could not spawn subagents (a tool search found only TaskCreate/TaskList-style
  to-do tools, which cannot do this). **I answered every job myself, in one context**, with the isolated jobs
  done one at a time. So the isolation guarantee was **not** honoured in this run. Each result file has an
  `agent` field that says so. The skill's fallback line ("If you are the only worker available, do the batches
  yourself, but still give each isolated job its own fresh call if your harness allows it") covers this, but it
  doesn't say what to do *when the harness doesn't allow it*. For example: should the run be recorded as
  non-isolated, or should `run --exec` be used instead? I didn't try `run --exec 'claude -p'`, because a nested
  CLI wasn't in the brief.
  *Suggested fix:* add "If you cannot get a fresh context, say so in the result's `agent` field and in your
  report. Or use `texmine run --exec ...` with a headless CLI, which gives you a fresh context per job."

## 1. Running the CLI

### F1 (S1): `scripts/texmine` silently runs a different version, fetched from GitHub
- Step: tex-gloss SKILL.md, "Run the CLI as `scripts/texmine` (relative to this skill), or `texmine` if installed."
- Command: `skills/tex-gloss/scripts/texmine --help` (venv not activated)
- Expected: it uses the installed package, or fails with a clear message.
- What happened: the wrapper found no `src/` or `vendor/`, and `texmine` wasn't on PATH (the venv wasn't
  activated). So it fell through to `uvx --from git+https://github.com/lmmx/tex-mining texmine`, which
  **built and ran whatever is on GitHub HEAD** (commit 6553fb2…). It printed only:
  ```
  Building tex-mining @ git+https://github.com/lmmx/tex-mining@6553fb2e…
  Installed 1 package in 0.69ms
  ```
  That's a network fetch of unpinned code and a possible version mismatch with the wheel the user installed.
  On a machine without network access it would fail instead.
- How I got past it: `export PATH=$C/venv/bin:$PATH` and used `texmine` directly from then on.
- Suggested fix: in SKILL.md, prefer "`texmine` if installed (activate your venv)" over `scripts/texmine`. In the
  wrapper, print a line to stderr before the uvx fallback ("texmine not installed; running from GitHub via uvx")
  and pin the fallback to a tag that matches the skill version.

### F2 (S3): tex-marginalia's "Running the CLI" assumes a repo checkout
- Line: "run from the repo checkout with zero external dependencies: `PYTHONPATH=src python3 -m texmine`".
- A newcomer with a pip install has no `src/`. tex-gloss says to use `scripts/texmine`, but tex-marginalia has
  no `scripts/` folder. The two skills give different invocation advice.
- Suggested fix: use one sentence in both: "Use `texmine` (pip install tex-mining)".

## 2. Scan and lint

`texmine scan doc/score-diffusion.md`: OK. It reported "41 spans (5 display), 41 symbol families (28 need
annotation), 201 occurrences, 18 sub-expression candidates, 0 parse errors".

### F3 (S2): lint misses the document's deliberate overload (π)
- Command: `texmine lint doc/score-diffusion.md`
- §4 of the document says outright "Here $\pi$ reappears with a different meaning: let $\pi$ also denote the
  *permutation*…". Lint says **nothing about π**. Yet it does warn "`\tilde{x}` is defined in several sections:
  overloaded notation?", which is a false positive: x̃ is one object, only *mentioned* in definitional sentences
  twice.
- The font collision `\mathcal{L}` vs `L` was flagged correctly (lines 31 and 39).
- Lint noise: `p` vs `\tilde{p}` and `x` vs `\tilde{x}` are reported as "shares its letter … different objects?".
  An accent isn't a font, and decorated letters are almost always intentionally related. That makes 4 of the
  9 warnings noise.
- `\eta` is reported as "used 4× with no detectable definition", but the text says "with step size $\eta$". The
  detector missed an appositive *after* the noun ("step size η"), although it does catch "noise level σ"
  (appositive-before).
- Expected: an "overloaded" warning for π, because the text even says "with a different meaning".
- Suggested fix (engine): treat "let X also denote", "X reappears", "with a different meaning" and a second
  `let`/`denote` definition of the same symbol in a later section as overload evidence. Demote the
  accent-vs-plain warnings to `info`. (Skill text: say that lint is heuristic and can miss overloads.)

### F4 (S3): `d` conflates dimension and the differential
- The catalogue puts `d` in $\mathbb{R}^d$ (dimension) and the `d` in $dX_t$, $dt$, $dW_t$ in one family.
  The F005 prompt only shows this in the contexts. I split it into two section-scoped senses. That works here
  only because the two uses fall in different sections. `anchors` later used this false identity for a
  "long-recall-gap" signal (`d` "recalled" from Setup into Langevin dynamics).
- Suggested fix (engine): recognise `d` immediately followed by a variable inside an SDE or integral as an
  operator, not an identifier.

## 3. Plan

`texmine plan` wrote 13 jobs: F001–F004 isolated (`p`, `x`, `\sigma`, `\tilde{x}`), F005–F009 batches,
E001–E004 batches.

### F5 (S1 for faithfulness): the truly overloaded symbol π is *not* isolated
- SKILL.md says isolated jobs are "ambiguous (overloaded, colliding fonts), and context from other symbols
  contaminates them". But the plan isolated the four highest-frequency symbols. π, the one deliberately
  overloaded symbol, went into **batch F006** with 7 other symbols and **no flag**. In F006, π's
  `definitions` list has only s18 ("where π is a distribution over noise levels"). The second definition
  ("let π also denote the permutation", s34) appears only under `contexts`. A hurried worker would write one
  sense.
- `\mathcal{L}` (F006) and `L` (F008) both carry `font-collision` flags, but neither is isolated. That's
  arguably fine, since they are in different batches.
- I handled π correctly (two senses, scope [4] and [5], `defined_at` s18 and s34) only because I read the
  context line. The skill didn't lead me there.
- Suggested fix: the planner should isolate any family with a second `let/denote` definition in another
  section. The prompt should list *all* definitional sentences under `definitions`. The skill text should say:
  "Isolation is decided by heuristics. Read every `contexts` line for phrases like 'a different meaning'."

### F6 (S3): plan output says "1 jobs" while listing 14
- After `texmine plan --stages 3` (and again with `--stages 4`), it printed the full table of 14 or 15 jobs, then
  `1 jobs, ~23871 prompt tokens`. I guess "1" means "1 new job", but it reads as a contradiction.
- Suggested fix: "1 new job (14 total)".

## 4. Stage 1 prompts and results

### F7 (S2): section numbering differs from the document's own numbering
- Prompts give "Section indices (use these numbers in `scope`)": §0 preamble, **§1 = the H1 title**,
  §2 = "1. Setup", …, §5 = "4. Langevin dynamics". So the document's section 4 is index 5. The quality bar
  says "`intent` … Name sections". If a worker writes "§4" in an intent, a reader sees the *document's* §4
  (Langevin) while the worker meant the training objective (index 4). That is a silent off-by-one in the visible
  text.
- How I got past it: I used integer indices only in `scope`, and named sections by their title in intents
  ("'Langevin dynamics'").
- Suggested fix: in the prompt, "In `intent`, name sections by title, not by § index (the indices are internal
  and don't match the document's numbering)". Better still, don't count the H1 title as a section.

### F8 (S3): `scope` format had to be guessed
- schema.md: "`scope`: `"all"` or a list of section indices (as printed in the prompt)". The prompt prints `§4`.
  Integer or the string "§4"? I used integers `[4]` and merge accepted them. Say "integers, e.g. `[4, 5]`".

### F9 (S3): the ranked `definitions` evidence is sometimes wrong
- For `\sigma` (F003), the top-ranked definition is s14, tagged `component-of:s` (Tweedie's
  $s_\sigma = (D_\sigma - \tilde x)/\sigma^2$). The real definition, "Fix a noise level σ > 0" (s7), is ranked
  second. For `x` (F002), the top "definition" is $x_{k+1} = …$ (the Langevin update), not "x ∼ p".
  The skill says "Prefer the document's own definition (the ranked `definitions` evidence)", so trusting the
  ranking blindly would give wrong `defined_at` values.
- Suggested fix: rank `let`/appositive patterns above `math=`/`component-of`, or tell the worker that the
  ranking is a hint.

### F10 (S3): no guidance on how a template treats unsubscripted occurrences
- For `x` (plain in §2–4, `x_k` in §5) I wrote a sense-level template "Langevin iterate after step {sub}". I had
  to infer from schema.md ("else the filled template (if every slot can be filled), else the plain gloss") that
  plain `x` falls back to the gloss. It worked, but the prompt itself doesn't say this.

### Merge
- `texmine merge`: `glossary: 28 annotated families, 0 equations`. No errors or warnings on the first try.
  `merge-report.json` is written but not mentioned in the skill.
- **F11 (S3):** after a T or D result, `merge` prints only the glossary line, with no "triage merged" or "1 aside
  merged". I couldn't tell from the output whether T001 or D001 were accepted. (They were: they appear in the
  render.)

## 5. Stage 2 (equations)

### F12 (S2): stage-2 `symbol_glosses` show every sense, not the one for the span's section
- In E001 (section Setup), `p` is glossed as "target density … | conditional density of the noisy point given the
  clean point", and `x` as "clean data point drawn from $p$ | Langevin iterate". The §4/§5 senses leak into §2
  equations. That is the kind of cross-sense contamination isolation is meant to prevent, and it makes the
  equation worker choose.
- The D001 marginalia prompt (§4) picked a single sense, but the wrong one for `p`. In that paragraph `p`
  appears only as $p(\tilde x \mid x)$, whose §4 sense is "conditional density", yet D001 shows "target
  density…". The renderer's per-occurrence choice was correct (o119 → conditional density), so the bug is only in
  how the prompts are built.
- Suggested fix: resolve `symbol_glosses` per span section, the same way the renderer does.

### F13 (S3): some useful equations aren't stage-2 items
- `\sigma_1 > \sigma_2 > \dots > \sigma_N` (s31, the annealing schedule) and `\sigma_i^2/\eta` (s41, the
  mixing-time scaling) get no equation job, though both carry meaning. There's no skill guidance on adding them.

`merge` after E001–E004: `28 annotated families, 15 equations`, with no errors.

## 6. Render

`texmine render doc/score-diffusion.md --display tooltip,legend`: OK, "41 spans rewritten, 117 symbol
occurrences wrapped → doc/score-diffusion.annotated.md". It also printed the KaTeX `trust` reminder.

- **F14 (S3):** output is written next to the source document by default (`doc/…annotated.md`). That's
  documented, but worth saying "use `-o` to write elsewhere" in SKILL.md, given "don't touch the source dir"
  setups.
- **Overload check (good):** in the rendered payload, π at s18 (§4) gets "distribution over noise levels" and π at
  s34 and s35 (§5) get "permutation ordering a batch of chains". `\mathcal{L}` and `L` get distinct glosses that
  name each other. So *if* the worker writes the senses, the machinery applies them correctly. Caveat: this
  depends on the overload falling at a section boundary. Nothing in the schema can express two senses within one
  section.

## 7. Verify

### F15 (S1): plain `verify` needs Node too, and fails with a traceback
- SKILL.md: "`scripts/texmine verify post.md --pixels   # needs Node: (cd js && npm install)`". That implies
  *plain* verify is pure Python and only `--pixels` needs Node.
- What happened: `texmine verify doc/score-diffusion.md` (no `--pixels`) printed two `ok` lines, then a **Python
  traceback** ending in
  `RuntimeError: Node and KaTeX are required: run \`texmine setup-js\` (or \`cd js && npm install\` in a checkout)`.
- `(cd js && npm install)` is impossible with a pip install, because there is no `js/` directory. The working
  command, `texmine setup-js`, appears only in the error message and `--help`, not in either SKILL.md.
- How I got past it: `texmine setup-js` (it took about 1 s, so the cache may have been warm) → "KaTeX installed
  for texmine at /root/.cache/texmine/js". Note that this writes outside the venv, into `~/.cache`. Not
  documented.
- Suggested fix: SKILL.md step 5: "`texmine setup-js` once (needs Node and npm; installs a pinned KaTeX into
  ~/.cache/texmine). Both `verify` and `verify --pixels` need it." Make the CLI print the one-line error without
  a traceback and exit non-zero.

### F16 (S1): pixel parity fails on `\dots`, an engine bug a user can't fix
- `texmine verify doc/score-diffusion.md --pixels`:
  ```
  ok   round-trip: stripping annotations restores the source exactly
  ok   span structure preserved (41 spans)
  ok   KaTeX renders 41/41 annotated spans
  FAIL pixels [s31]: [174.984375, 29.03125] vs [174.984375, 29.03125] {'size': False, 'pixels': 63, 'frac': 0.0049…}
  FAIL pixel parity 40/41
  ```
- s31 is `\sigma_1 > \sigma_2 > \dots > \sigma_N`. The annotated form wraps `\dots` itself:
  `\htmlData{tm-o=o182}{\dots}`. KaTeX's `\dots` chooses `\ldots` or `\cdots` from the *following* token, and
  inside a group it has none, so the dots render differently (same box size, 63 px differ). `\dots` wasn't in any
  job, so this comes from the deterministic wrapping. Nothing in the skill tells a user how to fix or suppress it.
  I left it failing and am reporting it as the skill instructs ("Report its result to the user").
- Suggested fix (engine): never wrap `\dots` (or rewrite it to the resolved `\cdots` or `\ldots` *inside* the
  wrap). Add `a > \dots > b` to the pixel-parity fixtures. Skill: say what to do with a pixel failure (for
  example, "report it; it's a texmine bug, not your annotation").
- The "`[w,h] vs [w,h]`" message is confusing when the sizes are equal. Say "same size, 63 px differ".

## 8. Eval

`texmine eval doc/score-diffusion.md`: mean grounding 0.639, coverage 1.0. Least grounded: `d` "differential",
`I` "identity matrix…", `\tilde p` "unnormalised version", `\Delta` "Laplacian", `z` intent, `\varepsilon` gloss.

- **F17 (S3):** most "imported" words are the standard names of undefined standard symbols (Laplacian,
  identity matrix). The document never names them, so a gloss *must* import a word. The skill says "Fix or justify
  each one", but gives no way to record a justification. I changed `\tilde p` to "$p$ before dividing by its
  normalising constant $Z$" (the document's own words) and justified the rest here: Δ, I and the differential
  `d` are standard and undefined in the text, and they are marked `confidence: low/medium`.
- **F18 (S3):** SKILL.md says the `gold.json` format is "in `src/texmine/evaluate.py`". That's a source file,
  which a pip-installed newcomer (and this test) can't or shouldn't read. Put the format in
  `references/schema.md`.

## 9. tex-marginalia (minimal path)

Ran: `anchors` → `plan --stages 3` → `prompt T001` → result → `merge` → `plan --stages 4` → `prompt D001` →
result → `merge` → `render --display tooltip,legend,asides` → `verify --pixels` (same single s31 failure) →
`render --display asides --aside-style markdown-admonition -o …admonition.md` → `strip` round-trip (OK for both
outputs).

- **F19 (S3):** `texmine anchors <document> -o .texmine/anchors.json`. The `-o` path is relative to the CWD, not to
  `.texmine/<stem>/` like everything else. I wrote to `doc/.texmine/anchors.json`. Is the `anchors` step even
  needed, given that `plan --stages 3` seems to recompute candidates? It worked without my telling `plan` where
  anchors.json was. Unclear.
- **F20 (S2): the overload paragraph is not an anchor candidate.** The 7 candidates include the
  "Note $\mathcal{L}$ is a loss…" paragraph (ambiguity-boundary), but **not** the "Here π reappears with a
  different meaning" paragraph, because π carries no flag (see F3 and F5). A `caveat` aside there is the most
  obvious one for this document. With a budget of 1 (247 words / 350), I chose a `bridge` on the training
  objective, but the triage worker can't even see the π option.
- **F21 (S3): taxonomy names don't match the SKILL or prompt names.** `references/aside-taxonomy.md` uses
  `aside_type`, `long_recall_gap`, `structural_or_inferential_pivot`, `overloading_boundary`. SKILL.md and the
  prompt use `kind`, `long-recall-gap`, `inferential-pivot`, `ambiguity-boundary`.
- **F22 (S2): `markdown-admonition` output is not "portable GitHub Markdown".** With `--display asides` only, the
  output still wraps every symbol in `\htmlData{…}` (GitHub's math renderer won't accept it) and appends a
  `<script>`/`<style>` payload (stripped by GitHub). The bridge aside rendered as `> [!IMPORTANT]`, while the SKILL
  table promises `NOTE / TIP / WARNING`. Suggested fix: when the display is only `asides` with
  `markdown-admonition`, emit no `\htmlData` and no assets.
- **F23 (S3):** "43 spans rewritten" after adding asides, while the document has 41 spans. I assume the aside's
  own math is counted, but verify then says "41 spans", which is confusing.

## 10. Things the skill didn't tell me that I needed

1. That `texmine setup-js` exists and is needed for any `verify` (F15).
2. That the venv must be on PATH, or `scripts/texmine` goes to the network (F1).
3. That § indices aren't the document's section numbers (F7).
4. That isolation and flags are heuristic and missed the real overload (F5, F20).
5. What to do on a pixel-parity failure caused by the tool itself (F16).
6. How to record an eval justification (F17).

## 11. Outcome summary

| step | result |
|---|---|
| scan | completed (0 parse errors) |
| lint | completed (missed the π overload; noisy) |
| plan (stages 1–2) | completed (13 jobs; π not isolated) |
| stage 1 (F001–F009) | completed by me; **isolation not honoured** (no subagent tool); merged clean |
| stage 2 (E001–E004) | completed; merged clean (15 equations) |
| render | completed (tooltip,legend; then tooltip,legend,asides; and an admonition variant) |
| verify (round-trip, structure, KaTeX) | completed after `texmine setup-js`; all ok |
| verify --pixels | **ran, FAILED 40/41**: s31 `\dots` wrapping (engine bug, F16) |
| eval | completed (grounding 0.639, coverage 1.0) |
| marginalia (anchors, T001, D001, render, strip) | completed; 1 bridge aside |

How the two planted traps were handled:
- **π overload:** handled correctly (2 section-scoped senses, s18 and s34; the render resolves them per occurrence).
  It was handled *despite* the tool: lint, plan isolation and anchors all missed it.
- **`\mathcal{L}` vs `L` font collision:** flagged by lint and in both prompts (`font-collision`,
  `same_letter_other_fonts`). Both glosses name the other symbol ("calligraphic L" / "plain L"). The skill did
  lead me to handle this one.

## Output files

- `$C/doc/score-diffusion.annotated.md`: tooltip, legend and asides render (the last render).
- `$C/doc/score-diffusion.admonition.md`: asides as Markdown admonitions.
- `$C/doc/.texmine/score-diffusion/`: `catalog.json`, `glossary.json`, `merge-report.json`, `jobs/*.json`
  (F001–F009, E001–E004, T001, D001, index.json), `results/*.json` (the same 15 jobs).
- `$C/doc/.texmine/anchors.json`
- `$C/prompts/*.txt`: the exact prompts used for each job.
- `$C/friction-log.md`: this file.
- Outside the sandbox: `/root/.cache/texmine/js` (KaTeX installed by `setup-js`).
- The source `$C/doc/score-diffusion.md` was not modified (`strip` of both outputs is byte-identical to it).
