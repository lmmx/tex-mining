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
          "intent": "tracks how the walk's position spreads; mixing time (§3) asks when it stops depending on the start",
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
| `scope` | `"all"` or a list of section indices (as printed in the prompt) |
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
