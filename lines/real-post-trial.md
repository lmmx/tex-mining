---
title: Trial the skills on existing public mathematical blog posts
status: open
priority: 1
kind: eval
needs: shell, node, web
needs_owner: 
paths: docs/trials.md
done_when: docs/trials.md records runs of both skills on at least three existing public mathematical blog posts (URLs only, no copied text), and every failure found is either fixed or reproduced as a synthetic adversarial fixture or a line
---

## Question

What breaks when the skills meet real posts (pre-rendered KaTeX, MathJax pages, site macros,
heavy inline math, unusual delimiters, very long documents)?

## Why it matters

The skills are meant to be useful on existing posts; synthetic examples can't reveal what real
publishing pipelines do to math.

## Where it stands

Nothing yet. Never commit third-party text: reproduce each phenomenon synthetically.

## Threads

- [ ] choose 3+ public posts with dense math (different generators: Jekyll/kramdown, Hugo, Pandoc, pre-rendered KaTeX, MathJax)
- [ ] run scan/lint/plan (and a small annotate/render) locally; note every failure
- [ ] each failure → fixture in tests/fixtures/adversarial or a line

### 2026-11-29 | claude-code@72049b9d | note

Opened when the frontier was persisted; nobody has worked it yet.
