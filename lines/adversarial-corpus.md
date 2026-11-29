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

### 2026-11-29 | claude-code | note

Phenomena to reproduce as synthetic fixtures:
- digit-base state labels `1_1, 1_2, 1_{12}, 2_1 …`: each currently becomes its own family
  (noise). Should they collapse to one label-pattern family?
- prose capitals that name a *different* object from a same-letter math symbol (options "A"
  and "B" in prose, productions `\mathrm{B}_1` in math). Mitigated: only symbols that are also
  used without scripts are matched as prose mentions;
- confusable subscripts in one document (`X_o` next to `X_0`); `lint` catches this;
- a document whose math is all inline (no display spans), so stage 2 relies on the
  "≥ 3 symbols or has sub-expressions" rule.
