# Ideas, open questions, and roadmap

Append freely. Mark an item `[taken: <agent/branch>]` when you start on it.

## Mining

- **Prose mentions.** Authors often name roman-font symbols in prose ("the graph G",
  "the set T") as well as in math. `catalog` detects candidates; rendering them is opt-in
  (`--prose-mentions`). Hard cases: "A" and "I" as words, sentence-initial capitals,
  roman numerals in lists.
- **Sense splitting.** Currently we pass mined definition sentences and section spread to
  the model and let it propose senses with scopes. Could we pre-split deterministically
  when two high-scoring definition sentences in different sections disagree?
- **Structural definitions** like `G = (V, E)`: we could give tuple components a
  deterministic "component of G" relation and pass it as context.
- **Confusables lint**: `E_o`/`E_0`, `l`/`1`, `\epsilon`/`\varepsilon` mixed in one document,
  `\leq`/`\leqslant` mixed.
- **Co-occurrence clustering** as the batching key instead of the section of first use
  (see design §4 [open]).
- **Multilingual definition patterns.** en/fr/de are seeded; contributions welcome.

## Rendering

- Static (no-JS) legends and nomenclature emitted into the source document, so they
  survive RSS, print and reader mode.
- Breadcrumb navigation: symbol ⊂ sub-expression ⊂ equation, with keyboard stepping
  (`[` / `]`).
- "Jump to definition" plus a back-stack, like an IDE's go-to-definition.
- A reading-progress-aware mode that shows glosses only for symbols the reader hasn't
  seen in the last N screens.
- MathJax `\data{}` backend: implemented but untested.

## Evaluation

- `tests/fixtures/eval/`: synthetic documents with *gold* glosses for a few symbols. Score
  model output for faithfulness (does it match the document's own definition?) and
  hallucination (does it cite things absent from the text?). Could be LLM-judged, but the
  judge prompt should be isolated per item.
- Measure tokens per annotated symbol under different batching policies.

## Packaging

- `tools/bundle_skills.py`: vendor `src/texmine` into each skill folder to produce
  self-contained zips for platforms that upload skills (claude.ai, etc.).
