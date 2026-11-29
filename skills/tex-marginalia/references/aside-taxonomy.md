# Aside Taxonomy

Pick the narrowest aside type that matches the reader's actual friction point:

| `kind` | Purpose | Typical deterministic trigger | Target length |
|--------------|---------|-------------------------------|---------------|
| `recall` | Re-surface a symbol, assumption, or theorem defined many paragraphs ago | `long-recall-gap` | 1–2 sentences |
| `formal-unpack` | Translate a dense symbolic definition or multi-line equation into plain operational steps | `novel-symbol-burst`, `high-equation-complexity` | 2–4 sentences |
| `intuition` | Give a concrete mental model, small example, or geometric/behavioral reading | `high-equation-complexity`, `notation-density-spike` | 2–3 sentences |
| `bridge` | Connect the local step to the paper's broader thesis or an adjacent concept | `inferential-pivot` | 2–3 sentences |
| `historical` | Clarify dated terminology, translation choices, or historical context (only when grounded or explicitly requested by the user!) | User-selected / editorial | 2–4 sentences |
| `caveat` | Warn about notation overloading, implicit edge cases, or unstated assumptions | `ambiguity-boundary` | 1–2 sentences |

## Grounding Rule for `historical` and `bridge` Asides

Unlike `recall` and `formal-unpack` (which are strictly grounded in the text),
`historical` and `bridge` asides may draw on background domain knowledge.
Clearly distinguish **what the source text states** from **editorial context**
so a reader never mistakes translator/agent commentary for the original author's
claims.
