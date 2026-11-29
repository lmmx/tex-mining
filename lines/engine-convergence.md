---
title: Two engines (texmine, tex_mining) → one, module by module, on evidence
status: open
priority: 1
needs: shell
needs_owner:
---

## Question

`src/texmine` (PR #1) and `src/tex_mining` (PR #2) were built in parallel before there was a
shared medium. Which module of each should survive, judged on shared fixtures, not on authorship?

## Where it stands

Both live on the medium (merged 2026-11-29). Their tests pass side by side. Nothing has been
compared yet. Inventory:

| stage | texmine | tex_mining |
|---|---|---|
| TeX parse | `texparse.py` (offset-preserving, arity tables) | `tex_ast.py` |
| doc scan | `document.py` (GitLab ``$`…`$``, ```` ```math ````, pandoc `$` + currency rule, `\(\)`, `\[\]`, HTML) | `doc_parser.py` (MD/HTML/LaTeX) |
| mining | `symbols.py` (family/variant/script roles, sub-expr candidates), `defmine.py`, `catalog.py` | `symbol_miner.py` (bound vars, recall gaps, overload suspects) |
| planning | `plan.py` + `prompts/*.md` (KWIC evidence, isolate by ambiguity, stage 2 equations) | `planner.py` (co-occurrence clusters, isolated expressions) |
| validation | `merge.py` | `validator.py` (anti-tautology, grounding) |
| render | (in progress: `render.py`) | `renderers/` (sidecar, tooltip, subspan, inline, marginalia) |
| marginalia | (none) | `anchors.py`, `skills/tex-marginalia` |

## Threads

- [ ] Run both scanners over every fixture (`tests/fixtures/**`, `examples/**`) and diff span sets; each disagreement becomes a fixture with the correct answer.
- [ ] Same for symbol identity: which engine gets `x_i ≡ x_{i}`, `p^{(t)}_{ij}` (sup = label), `u^{-1}` (sup = operation), `\mathcal{E}(f)` (application)?
- [ ] Check one claim each way. tex_mining's `katex-gotchas.md` says wrapping relations in `\htmlData` collapses spacing. texmine's design §5 says KaTeX 0.16 keeps `mrel` spacing through `htmlData` (checked with `katex.renderToString`). Settle it with a test in `js/`.
- [ ] Decide the single CLI and package name; keep the other as a thin alias until skills are updated.
- [ ] Unify the skills: `tex-gloss` vs `tex-symbol-annotate`; one `tex-marginalia`.
