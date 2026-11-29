---
title: texmine render: \htmlData insertion, tooltip/margin/legend/nomenclature, postrender
status: open
priority: 1
needs: shell, node
needs_owner:
---

## Question

Render `glossary.json` back into the document by *insertion only* (stripping wrappers returns
the input byte for byte), with display modes that let a reader explore symbol ⊂ sub-expression ⊂
equation.

## Where it stands

Design in `docs/design.md` §5. Not yet implemented.

## Threads

- [ ] `render.py`: interval nesting, brace bare macro args (`\frac ab`), empty leading equation marker
- [ ] template filling per occurrence (`{sub.0}` …), sense scoping by section
- [ ] `assets/texmine.{js,css}`: tooltip + breadcrumb, keyboard via equation container (KaTeX HTML is aria-hidden), margin, legend, nomenclature
- [ ] postrender mode for sites that pre-render KaTeX (re-render via Node, swap by annotation TeX)
- [ ] round-trip strip test
