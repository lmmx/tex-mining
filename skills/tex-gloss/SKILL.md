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

Run the CLI as `scripts/texmine` (relative to this skill), or `texmine` if installed.
All state goes into `.texmine/<doc-stem>/` next to the document.

## 1. Scan and lint (no inference)

```bash
scripts/texmine scan  post.md
scripts/texmine lint  post.md
```

`scan` reports spans, symbol families, and how many need annotation. If it reports
**parse errors**, show them to the user: those spans will be left untouched, which is
safe, but the TeX may be wrong. `lint` lists notation issues: the same letter in two
fonts, confusables like `E_o`/`E_0`, used-before-defined, overloaded symbols. Pass these on
to the author as clarity feedback. They are often the most useful output.

## 2. Plan

```bash
scripts/texmine plan post.md
```

This writes `jobs/F*.json` (stage 1: symbol families) and `jobs/E*.json` (stage 2:
equations and sub-expressions). Each line says whether a job is **isolated** or a
**batch**. Re-running after edits re-plans only what changed (content hashes).

## 3. Annotate stage 1, respecting isolation

For each `F` job, get its prompt with `scripts/texmine prompt post.md F001`. The prompt is
self-contained: send it as is and write the model's JSON reply to
`.texmine/<stem>/results/F001.json`.

- **Isolated jobs must run in a fresh context**: a new subagent / worker / conversation
  that has seen nothing else. Isolation is the point: these symbols are ambiguous
  (overloaded, colliding fonts), and context from other symbols contaminates them.
- **Batch jobs** may share one worker, and may run in parallel with each other.
- If you are the only worker available, do the batches yourself, but still give each
  isolated job its own fresh call if your harness allows it.
- Automated alternative: `scripts/texmine run post.md --exec '<llm cli that reads a prompt on
  stdin>' --stage 1 --parallel 4` (e.g. `claude -p`, `gemini -p`, `llm -m <model>`).

Then merge:

```bash
scripts/texmine merge post.md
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
scripts/texmine render post.md --display tooltip,legend      # → post.annotated.md
scripts/texmine verify post.md --pixels                      # needs Node: (cd js && npm install)
```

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

## 6. Evaluate faithfulness

```bash
scripts/texmine eval post.md          # grounding in the text, plus gold checks if post's folder has gold.json
```

Read the "least grounded" list. These glosses use the most words that occur nowhere in the
document, which is often a sign of textbook meaning imported over the author's own. Fix or
justify each one before publishing. A `gold.json` (format in `src/texmine/evaluate.py`) turns
your judgement about a document into a regression test.

## Quality bar for your annotations (when you are the worker)

- `gloss`: what it *is*, a noun phrase in the document's terms, ≤ 90 chars.
- `intent`: why it's there and where it matters, ≤ 220 chars. This is the
  "global relevance" that makes the tooltip worth having. Name sections.
- Prefer the document's own definition (the ranked `definitions` evidence) over what you
  know from elsewhere. If the text never defines it, say `confidence: "low"`.
- Use `template` when scripts carry meaning
  (`"probability of moving from {sub.0} to {sub.1} in {sup.0} steps"`): one template
  covers every occurrence.
- Split senses only when the document really reuses notation, and scope them by section.

See `references/schema.md` for the result formats and `references/integration.md` for
site setups (client-side auto-render, build-time KaTeX, MathJax).
