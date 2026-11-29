# Result formats

Validated by `texmine merge` (`src/texmine/merge.py`). Hard limits are 2× the soft limits;
going over a soft limit is a warning.

## Stage 1: `results/F###.json`

```json
{
  "job": "F001",
  "agent": "optional free text: which model/worker wrote this",
  "items": [
    {
      "key": "p",
      "senses": [
        {
          "gloss": "t-step transition probability",
          "intent": "tracks how the walk's position spreads; the mixing-time section asks when it stops depending on the start",
          "scope": "all",
          "defined_at": "s12",
          "template": "probability of moving from {sub.0} to {sub.1} in {sup.0} steps"
        }
      ],
      "variants": {"p_{u\\cdot}^{(t)}": "distribution of the walk after t steps from u"},
      "confidence": "high"
    }
  ]
}
```

| field | rule |
|---|---|
| `key` | copied exactly from the job item; one entry per item, no extras |
| `senses` | ≥ 1; at most one with `scope: "all"` |
| `gloss` | ≤ 90 chars; `$…$` must balance and parse |
| `intent` | ≤ 220 chars |
| `scope` | `"all"` or a list of integer section indices as printed in the prompt, e.g. `[4, 5]` (not `"§4"`) |
| `defined_at` | a span id that contains this symbol, or `null` |
| `template` | slots `{sub}` `{sup}` `{sub.N}` `{sup.N}` `{arg}` `{base}`, only those the symbol's variants have |
| `variants` | keys should be variants listed in the item (unknown ones are warned) |
| `confidence` | `high` / `medium` / `low` |

## Stage 2: `results/E###.json`

```json
{
  "job": "E001",
  "items": [
    {"span": "s18", "gloss": "one step of the walk leaves $\\pi$ unchanged",
     "intent": "defines stationarity; solved explicitly in the next display",
     "subexpressions": {"x4": "probability of the walk being at $v$"}}
  ]
}
```

`subexpressions` keys must be ids listed in that item's `subexpressions`.

## How occurrences get their text

For each wrapped occurrence the renderer picks the sense whose `scope` contains the
occurrence's section (else the `"all"` sense). It then uses the variant gloss if one is
given, else the filled template (if every slot can be filled), else the plain gloss. A
deterministic suffix is added for operation superscripts: "(inverse)", "(transpose)",
"(squared)", "(to the power $k$)".

## Gold checks: `gold.json` next to the document

Written by someone who read the document (ideally not the annotator); `texmine eval` runs it
and exits non-zero if a check fails. Every check is optional. A `must` entry is a list of
groups, each a list of alternative stems matched at the start of a word: one hit per group is
required, in what the symbol *is* (gloss, template, variants), never in its intent alone.

```json
{
  "_about": "free text",
  "min_coverage": 1.0,
  "families": {
    "n": {"senses": 2, "scopes": [[1, 4], [5]],
          "per_sense": [{"scope": [1, 4], "must": [["vert"]]}, {"scope": [5], "must": [["step"]]}]},
    "p": {"template_slots": ["sub.0", "sub.1", "sup.0"], "must": [["probab"], ["step"]]},
    "\\pi": {"defined_at": ["s17", "s20"], "must": [["stationary", "long-run"]]},
    "E": {"must": [["edge"]], "must_not": ["expectation", "energy"]}
  },
  "equations": {"s19": {"must": [["unchanged", "invariant"]], "must_not": ["..."]}}
}
```

`senses` counts senses (the overloading test), `scopes` lists each sense's sections,
`defined_at` gives acceptable definition spans (any of them), `per_sense` checks the sense with
exactly that scope (it catches readings swapped between sections), and `must_not` lists words
that betray a wrong reading. Keys are family keys and span ids from `catalog.json`.
