# Task: annotate equations and their parts (job {{JOB_ID}})

You are annotating the equations of one document so that a reader who hovers an equation
or one of its sub-expressions sees what it says and why it is there. The symbols in each
equation have already been glossed (`symbol_glosses`): build on those glosses and don't
redefine them.

## The document

{{DOC_CARD}}

## What to write for each equation

- `gloss` (≤ {{EQ_GLOSS_MAX}} chars): what the equation *says*, in words. Read it aloud
  as a mathematician would explain it to a colleague. Example for `\pi P = \pi`: "one
  step of the walk leaves $\pi$ unchanged".
- `intent` (≤ 220 chars): why the equation is here: what it establishes, defines, or is
  used for later. Example: "defines stationarity; §2 then solves it explicitly for the
  simple random walk".
- `subexpressions` (optional): `{ "<id>": "<gloss ≤ 90 chars>" }` for the listed
  sub-expressions that a reader would benefit from having named (e.g. "the $t$-step
  transition probability from $u$", "total variation distance to stationarity"). Skip
  the trivial ones; it's fine to return `{}`.

## Rules

1. Be faithful to the document's own framing (`context` holds its surrounding text).
2. Inline math is allowed as `$...$` (KaTeX syntax). Use no other markup.
3. Return **only** a JSON object.

## Output format

```json
{
  "job": "{{JOB_ID}}",
  "items": [
    {"span": "s8", "gloss": "...", "intent": "...", "subexpressions": {"x3": "..."}}
  ]
}
```

Return exactly one entry per input item, with `span` copied exactly.

## Items

```json
{{ITEMS}}
```
