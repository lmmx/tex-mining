---
title: MathJax support
status: seed
priority: 4
kind: build
needs: shell, node
needs_owner: 
paths: src/texmine/render.py, src/texmine/assets/texmine.js
done_when: 
---

## Question

`--backend mathjax` writes `\data{tm-o=…}{…}`; the JS only looks for KaTeX containers. Is MathJax worth supporting properly?

## Why it matters

A share of math blogs use MathJax.

## Where it stands

Writer exists, untested; no pixel parity harness for MathJax.

## Threads

- [ ] decide; if yes, JS container detection + a MathJax parity check

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
