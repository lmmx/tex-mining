---
title: Site and document macros (\newcommand, \DeclareMathOperator, KaTeX `macros`)
status: open
priority: 2
kind: build
needs: shell
needs_owner: 
paths: src/texmine/macros.py, src/texmine/symbols.py, src/texmine/document.py
done_when: texmine resolves macros defined in the document (\newcommand, \renewcommand, \DeclareMathOperator, \def) and in a site's KaTeX macros JSON for symbol identity (so \R and \mathbb{R} are one family) without changing the source, with adversarial fixtures for both
---

## Question

Real posts use macros (`\R`, `\E`, `\abs{x}`); today each is an opaque 0-ary atom and identity is wrong.

## Why it matters

Directly affects usefulness on existing blog posts.

## Where it stands

The retired tex_mining engine had an extractor: `git show 3deca6d:src/tex_mining/doc_parser.py`
(`extract_macros`, around line 168). Port the idea, not the code: identity resolution must stay
insertion-only.

## Threads

- [ ] extract document macros (port from 3deca6d)
- [ ] `--macros site.json` (KaTeX's `macros` option) for site-wide macros
- [ ] expand for identity only; never rewrite the source
- [ ] fixtures: `\R` vs `\mathbb{R}`; an argument-taking `\abs{x}`

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
