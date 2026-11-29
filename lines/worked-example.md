---
title: Worked examples that show the skills earning their keep
status: open
priority: 2
kind: eval
needs: shell, node
needs_owner: 
paths: examples/random-walks/
done_when: the random-walks example's full state, demo and screenshots are committed and pass texmine verify --pixels and texmine eval with its gold set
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


- [x] results for every job, by isolated workers
- [x] demo HTML and screenshots
- [x] gold set + eval passing (38/38)
- [ ] legend: bound variables (`u`, `v` as summation indices) clutter "where …" lines; use the catalog's bound-variable tagging to omit them
- [ ] say in the skills when fan-out pays: a fresh worker costs ~65k tokens of harness overhead against a 2–3k token prompt (isolated jobs, or large documents)

### 2026-11-29 | claude-code | pass

Ran the tex-gloss skill as written. Two real defects surfaced and were fixed, each with a
regression test. First, `strip_annotations` mistook TeX's `\{` and authors' own group braces
for its own: braces we add are now tagged `tm-b=1`. Second, the pixel-parity harness compared
renders at different sub-pixel offsets: both now render into one integer-aligned stage. The
generated legend now defers to the author's own "where …" sentence.

### 2026-11-29 | claude-code@72049b9d | note

done_when frozen as the random-walks example (now met; set to review after the two threads above). Dense-notation examples are a separate line: dense-notation-example.
