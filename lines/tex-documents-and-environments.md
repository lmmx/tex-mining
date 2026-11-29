---
title: LaTeX documents and math environments outside delimiters
status: seed
priority: 3
kind: build
needs: shell
needs_owner: 
paths: src/texmine/document.py
done_when: 
---

## Question

Should texmine scan .tex files and Markdown with bare `\begin{equation}`/`align` environments?

## Why it matters

Some blogs (and pandoc pipelines) write environments without `$$`.

## Where it stands

The retired tex_mining doc_parser handled .tex input: `git show 3deca6d:src/tex_mining/doc_parser.py`.

## Threads

- [ ] decide scope; shape into an open line with a done_when

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
