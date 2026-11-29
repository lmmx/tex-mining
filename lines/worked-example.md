---
title: End-to-end worked example with real annotations and a published demo page
status: open
priority: 2
needs: shell, node
needs_owner:
---

## Question

Does the whole loop produce something a reader would want? Annotate
`examples/random-walks/random-walks.md` end to end (catalog → jobs → agent results → merge →
render), commit the results, and build a static demo page.

## Where it stands

Done end to end on `examples/random-walks/random-walks.md`. Its state is committed under
`examples/random-walks/.texmine/`: 10 jobs (5 family batches, 5 equation batches), each
answered by a fresh worker that saw only its prompt. Merged with 0 errors and 0 warnings:
22 annotated families and 11 equations. `verify --pixels`: round-trip exact, 50/50 spans render,
50/50 pixel-identical. Demo: `examples/random-walks/demo.html`; screenshots in
`examples/random-walks/screenshots/`.

Quality, read by hand: every gloss is grounded in the text. The overloaded `n` was split into
two scoped senses (vertex count §1/§4, step count §5) from the evidence alone. Templates were
used where scripts carry meaning (`p`, `X`, `d`, `\lambda`), and variant glosses for
`\pi_{\min}`, `\lambda_2`, `X_0`.

## Threads

- [x] results for every job, written by isolated workers per the plan
- [x] demo HTML with KaTeX + texmine.js; screenshots
- [ ] tokens: rendered prompts total ~18k tokens for 10 jobs (`jobs/index.json`). Each worker
      session cost ~67–70k tokens, almost all of it the harness's fixed overhead and not the
      prompt. For small docs, a single worker doing all batch jobs sequentially is far cheaper;
      the skill should say when fan-out pays (isolated jobs, or large docs).
- [ ] legend: bound variables (`u`, `v` as summation indices) clutter "where …" lines. Skip
      families whose intent marks them as dummies? (Needs a structured `dummy: true` field,
      not text matching; cf. fixture 015 bound-dummy-variables.)
- [ ] publish the demo somewhere viewable (GitHub Pages or an artifact)

### 2026-11-29 | claude-code | pass

Ran the tex-gloss skill as written. Two real defects surfaced and were fixed, each with a
regression test. First, `strip_annotations` mistook TeX's `\{` and authors' own group braces
for its own: braces we add are now tagged `tm-b=1`. Second, the pixel-parity harness compared
renders at different sub-pixel offsets: both now render into one integer-aligned stage. The
generated legend now defers to the author's own "where …" sentence.

