---
name: tex-gloss
description: Make every symbol, sub-expression and equation in a KaTeX/TeX document explorable. Hovering or focusing it shows what it is, its intent (its role in the whole argument), and where it was introduced. Use when asked to annotate, gloss, explain or add tooltips to the notation or equations of a Markdown/HTML document with math ($…$, $$…$$, $`…`$, ```math, \(…\), \[…\]), to add a notation table or "where …" legends, or to lint mathematical notation. Cataloguing is deterministic (the bundled `texmine` CLI); inference is used only for meaning, in jobs batched or isolated per a deterministic plan.
---

# tex-gloss

You annotate the notation of one document. A program does everything mechanical:
finding math, parsing it, deciding what a symbol is, counting, locating definitions,
standard notation, batching, validation and rendering. **You do only the reading.** Never
annotate by eyeballing the document yourself, and never re-derive what the catalogue
already says.

Install the CLI with `pip install tex-mining` (or from a wheel or checkout) and run `texmine`;
check with `texmine --version`. If you installed it into a virtualenv, activate it or put its
`bin/` on `PATH`. `scripts/texmine` (relative to this skill) is a fallback for skills used inside
a checkout: it prefers a checkout's `src/`, then `texmine` on `PATH`, and only then fetches the
latest GitHub source through `uvx` (it says so on stderr). The examples below write `texmine`.
All state goes into `.texmine/<doc-stem>/` next to the document; outputs go next to the
document too, unless you pass `-o`.

## 1. Scan and lint (no inference)

```bash
texmine scan  post.md
texmine lint  post.md
```

`scan` reports spans, symbol families, and how many need annotation. If it reports
**parse errors**, show them to the user: those spans will be left untouched, which is
safe, but the TeX may be wrong. `lint` lists notation issues: the same letter in two
fonts, confusables like `E_o`/`E_0`, used-before-defined, overloaded symbols. Pass these on
to the author as clarity feedback. They are often the most useful output.

Lint and the plan's flags are heuristics. They can miss a deliberate overload (a second
"let $\pi$ also denote …" in a later section) and can warn about related symbols that are not
collisions (`p` and `\tilde p`). Read the document's own words before you act on either.

## 2. Plan

```bash
texmine plan post.md
```

This writes `jobs/F*.json` (stage 1: symbol families) and `jobs/E*.json` (stage 2:
equations and sub-expressions). Each line says whether a job is **isolated** or a
**batch**. Re-running after edits re-plans only what changed (content hashes).

## 3. Annotate stage 1, respecting isolation

For each `F` job, get its prompt with `texmine prompt post.md F001`. The prompt is
self-contained: send it as is and write the model's JSON reply to
`.texmine/<stem>/results/F001.json`.

- **Isolated jobs must run in a fresh context**: a new subagent / worker / conversation
  that has seen nothing else. Isolation is the point: these symbols are ambiguous
  (overloaded, colliding fonts), and context from other symbols contaminates them.
- **Batch jobs** may share one worker, and may run in parallel with each other.
- If you are the only worker available, do the batches yourself, but still give each
  isolated job its own fresh call if your harness allows it. If it does not, prefer
  `texmine run --exec` (below), which starts a fresh process per job. If you answer isolated jobs
  in your own context anyway, say so in each result's `agent` field and in your report.
- Automated alternative: `texmine run post.md --exec '<llm cli that reads a prompt on
  stdin>' --stage 1 --parallel 4` (e.g. `claude -p`, `gemini -p`, `llm -m <model>`).

Then merge:

```bash
texmine merge post.md
```

Errors are actionable (`ERROR F003 [\pi] senses[0].gloss: 140 chars, hard limit 180…`).
Only items that validate are merged. Send the error lines back to the worker that wrote
that result, with the original prompt, and merge again. Don't hand-edit results to
silence errors.

## 4. Annotate stage 2 (equations), then merge

Stage 2 prompts embed the stage-1 glosses, so `prompt` refuses until stage 1 is merged.
These are batched per section; run them the same way, write `results/E*.json`, and `merge`.

## 5. Render and verify

```bash
texmine render post.md --display tooltip,legend      # → post.annotated.md
texmine setup-js                                     # once: needs Node and npm
texmine verify post.md --pixels
```

Both `verify` and `verify --pixels` render with KaTeX, so they need Node and a KaTeX install.
`texmine setup-js` installs the pinned KaTeX once, into `~/.cache/texmine/js` (in a checkout,
`cd js && npm install` does the same).

`--display` is any combination of `tooltip` (hover/focus/tap, with a symbol › sub-expression ›
equation breadcrumb), `margin` (equation glosses as sidenotes), `legend` ("where $x$ is …"
under display equations) and `nomenclature` (a notation table; put
`<div id="texmine-nomenclature"></div>` where it should go). `--mentions` also wraps
prose mentions such as "the graph G". `--assets link --assets-url /static` references
`texmine.{css,js}` instead of inlining them.

**The site must let KaTeX accept `\htmlData`:**
`trust: (ctx) => ctx.command === '\\htmlData', strict: 'ignore'` (allowlist this one command,
not `trust: true`). If you can't change the site's KaTeX options, see
`references/integration.md`.

`verify` checks that stripping the annotations gives back the source byte for byte, that
the span structure is unchanged, that every annotated span renders, and (with
`--pixels`) that each one is pixel-identical to the original. Report its result to the user.
A pixel failure means the deterministic rewrite changed how a span looks: it is a texmine bug,
not a fault in your annotations, so don't edit results to hide it. Report the span id and its TeX.

## 6. Evaluate faithfulness

```bash
texmine eval post.md          # grounding in the text, plus gold checks if post's folder has gold.json
```

Read the "least grounded" list. These glosses use the most words that occur nowhere in the
document, which is often a sign of textbook meaning imported over the author's own. Fix or
justify each one before publishing. Standard notation that the text never names (a Laplacian
$\Delta$, an identity $I$) has to import a word, so that is a justification. Record it in your
report and set `confidence` to `"medium"` or `"low"`; `eval` has no field for it. A `gold.json`
next to the document turns your judgement about it into a regression test: see
`references/schema.md` for its format.

## Quality bar for your annotations (when you are the worker)

- `gloss`: what it *is*, a noun phrase in the document's terms, ≤ 90 chars.
- `intent`: why it's there and where it matters, ≤ 220 chars. This is the
  "global relevance" that makes the tooltip worth having. Name sections by their heading
  ("the Langevin section"): the prompt's § indices are internal (§1 is usually the title), so
  they don't match the document's own numbering. Use the indices only in `scope`.
- Prefer the document's own definition over what you know from elsewhere. The ranked
  `definitions` evidence is a hint, not a verdict: the top entry can be a later use, so check
  the `contexts` too before you set `defined_at`. If the text never defines it, say `confidence: "low"`.
- Use `template` when scripts carry meaning
  (`"probability of moving from {sub.0} to {sub.1} in {sup.0} steps"`): one template
  covers every occurrence.
- Split senses only when the document really reuses notation, and scope them by section. A
  second definition can appear only in an item's `contexts` (not its `definitions`), so read
  them all. Senses can only be told apart by section: two senses in one section can't both
  render correctly, so say so in your report.
- In stage 2, a symbol with several senses is listed with all of them, joined by `|`. Use
  the sense whose scope covers the equation's section.

See `references/schema.md` for the result formats and `references/integration.md` for
site setups (client-side auto-render, build-time KaTeX, MathJax).
