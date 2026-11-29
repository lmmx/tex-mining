# Aside Taxonomy

Pick the narrowest aside type that matches the reader's actual friction point:

| `aside_type` | Purpose | Typical deterministic trigger | Target length |
|--------------|---------|-------------------------------|---------------|
| `recall` | Re-surface a symbol, assumption, or theorem defined many paragraphs ago | `long_recall_gap` | 1–2 sentences |
| `formal-unpack` | Translate a dense symbolic definition or multi-line equation into plain operational steps | `novel_symbol_burst`, `high_equation_complexity` | 2–4 sentences |
| `intuition` | Give a concrete mental model, small example, or geometric/behavioral reading | `high_equation_complexity`, `notation_density_spike` | 2–3 sentences |
| `bridge` | Connect the local step to the paper's broader thesis or an adjacent concept | `structural_or_inferential_pivot` | 2–3 sentences |
| `historical` | Clarify dated terminology, translation choices, or historical context (only when grounded or explicitly requested by the user!) | User-selected / editorial | 2–4 sentences |
| `caveat` | Warn about notation overloading, implicit edge cases, or unstated assumptions | `overloading_boundary` | 1–2 sentences |

## Grounding Rule for `historical` and `bridge` Asides

Unlike `recall` and `formal-unpack` (which are strictly grounded in the text),
`historical` and `bridge` asides may draw on background domain knowledge.
Clearly distinguish **what the source text states** from **editorial context**
so a reader never mistakes translator/agent commentary for the original author's
claims.
