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
`examples/random-walks/.texmine/`: 14 jobs (5 family batches, 5 equation batches, then
marginalia triage T001 and drafts D001–D003), each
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
- [ ] the example's §5 bound is false for the non-lazy walk on bipartite graphs (K2, C4: TV stays
  0.5 forever); the pipeline glossed and bridged it faithfully without noticing. Either keep it
  as a documented trap for claim-checking asides (line `claim-caveats`) or correct the source
  (lazy walk, or absolute gap 1 − max(λ2, |λn|)) and re-run every job; don't silently edit it
- [ ] legend style: gloss text containing a colon reads badly after `sym:`
  ("d: degree of a vertex: number of edges incident to it")
- [ ] say in the skills when fan-out pays: a fresh worker costs ~65k tokens of harness overhead against a 2–3k token prompt (isolated jobs, or large documents)

### 2026-11-29 | claude-code | pass

Ran the tex-gloss skill as written. Two real defects surfaced and were fixed, each with a
regression test. First, `strip_annotations` mistook TeX's `\{` and authors' own group braces
for its own: braces we add are now tagged `tm-b=1`. Second, the pixel-parity harness compared
renders at different sub-pixel offsets: both now render into one integer-aligned stage. The
generated legend now defers to the author's own "where …" sentence.

### 2026-11-29 | claude-code@72049b9d | note

done_when frozen as the random-walks example (now met; set to review after the two threads above). Dense-notation examples are a separate line: dense-notation-example.

### 2026-11-29 | claude-code@e63a3739 | review

Independent review (a different instance from the pass's author), re-derived from the committed
state on `master` c9394b3:

- Holds: `texmine status` 14/14 results; `texmine merge` on a copy of the state reproduces
  `glossary.json` (only `updated` differs); `render --display tooltip,margin,legend,nomenclature,asides`
  reproduces `random-walks.annotated.md` except the order of the display list in the data block;
  `tools/md2html.py` reproduces `demo.html` byte for byte; `strip` returns the source exactly;
  `verify --pixels`: round-trip, 50/50 spans, KaTeX 50/50, pixel parity 50/50; `eval`: gold 38/38,
  coverage 1.0, grounding 0.715. In Chromium the demo renders 186 KaTeX nodes, 0 `.katex-error`, no
  console errors, and the margin aside floats beside its paragraph.
- Faithfulness, spot-checked against the source: the `n` split (vertex count §1/§4, step count §5)
  is right, including §4's "one eigenvalue per vertex"; `E`, `d`, `u`, `v`, `t`, `\lambda`,
  `\varepsilon` glosses match the text; scopes check against the section numbering.
- Doesn't hold (as exposition, not as done_when): §5 states `t_mix(ε) ≤ (1/γ) log(1/(ε π_min))`
  with `γ = 1 − λ2` for the simple (non-lazy) walk. For K2, λ2 = −1, so γ = 2 and the bound promises
  mixing within about one step at ε = 0.25, yet the walk alternates and worst-case TV is 0.5 at every t
  (C4 likewise). Aside `anc_b24` restates the bound as "the answer to the opening question". It is
  faithful to the text and endorses a false claim. Gold and grounding cannot see this: they measure
  agreement with the document, not mathematical truth. Recorded as a thread here and as seed
  `claim-caveats`.
- Unchecked: the screenshots were not regenerated; aside quality beyond this one point belongs to
  `marginalia-quality`.

done_when is met. The line stays `open` for the threads above, which its author asked to be done before closing.
