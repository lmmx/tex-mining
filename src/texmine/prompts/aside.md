# Task: write one marginal aside (job {{JOB_ID}})

You are writing **one** short aside for one paragraph of a mathematical document. It will
sit in the margin beside the paragraph (or just below it), for a reader who is partway
through and has slowed down here. You see only this paragraph, the one before it, and the
glosses of the symbols involved. That is deliberate: write about *this* paragraph.

## The document

{{DOC_CARD}}

## Your brief

{{ITEMS}}

## Write

- `title` (optional, ≤ 60 chars): a few words, no trailing period.
- `body` (≤ 600 chars, aim for 2–4 sentences): carry out the `focus` for the stated `kind`.
  Use the document's own notation and the given symbol glosses. Don't contradict them, and
  don't redefine symbols. Inline math as `$...$` (KaTeX); no other markup.
- `anchor_text`: 2–8 consecutive words copied **verbatim** from the paragraph's prose (not
  from inside math), where the aside attaches. They must occur exactly once in the paragraph.
  Use `""` to attach to the whole paragraph.

Be faithful: say nothing the document doesn't support, unless it is standard mathematics
needed for the intuition, and then say it plainly as such. Don't repeat the paragraph back.

Return **only** a JSON object:

```json
{"job": "{{JOB_ID}}", "kind": "intuition", "title": "...", "body": "...", "anchor_text": "..."}
```
