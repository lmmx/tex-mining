# Task: choose where marginal asides would help (job {{JOB_ID}})

A program has ranked the paragraphs of a mathematical document where a reader is most
likely to stall: a symbol reappearing long after its definition, several new symbols at
once, a dense equation, an overloaded letter, a logical pivot. Each candidate lists the
signals that fired. **Choose at most {{BUDGET}} of them** for a short aside in the margin.
Choose fewer if fewer deserve one: an aside nobody needed is a cost to the reader.

## The document

{{DOC_CARD}}

## How to choose

- Pick a candidate only if an aside adds something the author's prose does **not**
  already say right there. A paragraph that already explains itself is a bad pick,
  however high its score.
- Prefer spread: no two picks within {{SPACING}} paragraphs of each other.
- Kinds: `intuition` (the picture behind a formula), `formal-unpack` (what a dense expression
  says, piece by piece), `recall` (a reminder of a symbol defined far back), `bridge` (how this
  step connects to the goal or to an earlier result), `historical` (where a result or term
  comes from, only if the document itself names it), `caveat` (a pitfall: overloaded
  notation, an easily missed assumption).
- `placement`: `margin` (default: a sidenote), `inline` (a short block below the paragraph,
  for asides that must be read in order), `details` (collapsed by default, for long unpacking).
- `focus`: one sentence on what *this* aside should do for the reader. A separate writer will
  see only that paragraph, its predecessor and your `focus`, so make it specific.

Return **only** a JSON object:

```json
{"job": "{{JOB_ID}}",
 "rationale": "one or two sentences on what you left out and why",
 "selected": [
   {"anchor": "anc_b20", "kind": "intuition", "placement": "margin",
    "focus": "explain why small Dirichlet energy over a cut means a bottleneck"}
 ]}
```

## Candidates (ranked by the program)

```json
{{ITEMS}}
```
