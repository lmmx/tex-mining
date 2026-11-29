---
title: One shared adversarial corpus that both engines are run against
status: open
priority: 1
needs: shell
needs_owner:
---

## Question

What minimal inputs break the invariants in `CONTRIBUTING.md`? Collect them once, in
`tests/fixtures/adversarial/`, and run *every* engine against them.

## Where it stands

Empty corpus. Known-hard phenomena (synthetic fixtures welcome, no private text):
currency next to math; math inside code/attributes/comments; `\text{… $x$ …}`; `&` in HTML-
encoded TeX; symbols named in prose ("the graph G", but "A" and "I" as words); one letter in
several fonts (`E`, `\mathrm{E}`, `\mathcal{E}`); confusable labels (`E_o`/`E_0`); superscripts
that are labels (`e^{t}_{z,r}`) vs powers (`x^2`) vs inverses (`u^{-1}`); negative-space TeX art
(`\bullet\!\!-\!\!\!-\!\!\otimes`); `\left.`/`\right|`; `\begin{array}{cc}`; unicode math (`α ∈ ℝ`).

## Threads

- [ ] seed ≥ 15 fixtures, each with the expected outcome stated in a sibling `.expect.json`
- [ ] a parametrised test that runs each engine and reports per-fixture pass/fail
