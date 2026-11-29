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

Phenomena seen on a real published translation (not committed; reproduce synthetically):
- digit-base state labels `1_1, 1_2, 1_{12}, 2_1 …` each become their own family (noise; should
  they collapse to one "label pattern" family `{n}_{1}`?);
- prose capitals that are *other* objects than same-letter math symbols ("prefer A to B" vs
  `\mathrm{B}_1`); mitigated: only symbols also used without scripts are matched;
- confusable `\mathrm{E}_o` / `\mathrm{E}_0` in one document; `lint` catches it;
- the whole document uses inline math only (no display spans), so stage 2 relies on the
  "≥ 3 symbols or has sub-expressions" rule.
