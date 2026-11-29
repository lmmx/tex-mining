# Task: annotate mathematical symbols (job {{JOB_ID}})

You are annotating the notation of one document so that a reader who hovers a symbol is
reminded what it is and why it matters. Everything mechanical (finding symbols, counting,
locating, standard notation) has already been done by a program. Your job is the part
that requires reading.

{{ISOLATION}}

## The document

{{DOC_CARD}}

Section indices (use these numbers in `scope`):
{{SECTIONS}}

## What to write for each symbol

For each item, return one or more **senses**. Most symbols have one. Give several only if
the document really uses the same notation for different things in different places
(e.g. `n` for a count in §1 and a step index in §5).

Each sense has:

- `gloss` (≤ {{GLOSS_MAX}} chars): what the symbol *is*, as a noun phrase in the
  document's own terms. Example: "transition matrix of the simple random walk". No leading
  article is needed. No trailing period.
- `intent` (≤ {{INTENT_MAX}} chars): the symbol's **role in the argument as a whole**: why
  the author introduced it, what it is used to show, where it matters. This is the
  "global relevance" a reader loses track of. Example: "its powers describe where the
  walk is after t steps; its second eigenvalue sets the mixing rate (§4–5)". If the symbol
  is a throwaway (a bound summation index, a dummy variable), say so briefly.
- `scope`: `"all"`, or a list of section indices where this sense applies.
- `defined_at`: the span id (like `"s12"`) where the document defines it, or `null`.
- `template` (optional): a gloss pattern with slots, filled per occurrence by a program.
  Use it when scripts carry meaning. Slots: `{sub}` `{sup}` `{sub.0}` `{sub.1}` … (comma-
  or letter-split parts of the subscript), `{sup.0}` …, `{arg}` (the argument in `f(x)`).
  Example for `p^{(t)}_{uv}`: `"probability of going from {sub.0} to {sub.1} in {sup.0} steps"`.
  Only use slots that the listed `variants` actually have.

Optional per item:

- `variants`: `{ "<variant tex>": "<gloss>" }` for specific variants that need their own
  gloss and that a template can't express (e.g. `"\\pi_{\\min}": "smallest stationary probability"`).
- `confidence`: `"high"` if the document defines it explicitly, `"medium"` if clear from
  use, `"low"` if you are inferring.

## Rules

1. **Be faithful to this document.** Use its definitions (the `definitions` lines are the
   best evidence, ranked) and its vocabulary. Don't import a textbook meaning the text
   doesn't support. If the text never defines a symbol, infer from use and say
   `confidence: "low"`.
2. Inline math is allowed in `gloss`/`intent`/`template` as `$...$` (KaTeX syntax). Use no
   other markup.
3. The `flags` field describes what the program noticed (e.g. `font-collision`: the same
   letter appears in another font, so make sure your gloss distinguishes them;
   `ambiguous-superscript`: decide whether superscripts are powers or labels).
4. Don't restate the standard meaning of an operator unless the document uses it in a
   special way.
5. Return **only** a JSON object, with no prose before or after it.

## Output format

```json
{
  "job": "{{JOB_ID}}",
  "items": [
    {
      "key": "<item key, copied exactly>",
      "senses": [
        {"gloss": "...", "intent": "...", "scope": "all", "defined_at": "s3", "template": null}
      ],
      "variants": {},
      "confidence": "high"
    }
  ]
}
```

Return exactly one entry per input item, with `key` copied exactly.

## Items

```json
{{ITEMS}}
```
