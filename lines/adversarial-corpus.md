---
title: A shared adversarial corpus that every engine change is run against
status: open
priority: 2
kind: eval
needs: shell
needs_owner: 
paths: tests/fixtures/adversarial/, tests/test_adversarial_corpus.py
done_when: each phenomenon listed in this line has a synthetic fixture with an .expect.json that texmine passes or a strict xfail naming the gap
---

## Question

What minimal inputs break the invariants in `CONTRIBUTING.md`? Collect them once, in
`tests/fixtures/adversarial/`, and run *every* engine against them.

## Where it stands

17 synthetic fixtures seeded under `tests/fixtures/adversarial/001..017.{md,html}` with sibling
`.expect.json` files and a parametrised cross-engine harness (`tests/test_adversarial_corpus.py`)
running both `texmine` and `tex_mining`.

Current scoreboard (strict xfails track remaining gaps):
- **`texmine`: 16 / 17 pass** (1 xfail: `015-bound-dummy-variables`).
- **`tex_mining`: 8 / 17 pass** (9 xfails: HTML comments/attrs, GitLab delims, HTML entity decoding, prose mentions, font collisions, superscript roles, optional env args, bare set-builder bound vars, inline `\text{$...$}`).

## Threads


- [x] seed ≥ 15 fixtures with .expect.json (17, antigravity)
- [x] parametrised test per fixture
- [ ] digit-base state labels (`1_1, 1_2, 1_{12}`) as one label-pattern family (fixture + decision)
- [ ] confusable subscripts `X_o` / `X_0` reported by `lint` (fixture)
- [ ] a document whose math is all inline (stage 2 via the ≥3-symbols rule) (fixture)
- [ ] KaTeX macros defined by the site (`\R`, `\abs{x}`) used without definition in the source (fixture; see latex-macros)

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

### 2026-11-29 | antigravity | pass

Seeded 17 synthetic fixtures (`001..017`) covering every listed hard phenomenon plus inline
`\text{$...$}`, blank-line `$$` desync, bare prose `<`, CRLF/TOML frontmatter, optional/mandatory
environment args (`array[t]{cc}`, `pmatrix*[r]`, `alignat{2}`), nested sets, and pre-rendered
KaTeX HTML `<annotation>`. Fixed 8 real bugs found in `texmine` (`document.py`, `texparse.py`,
`symbols.py`) so `texmine` reaches 16/17; remaining gaps on both engines are pinned with
`xfail(strict=True)` in `tests/test_adversarial_corpus.py`.

### 2026-11-29 | claude-code@72049b9d | note

Corpus now runs on texmine only (tex_mining retired); its 9 tex_mining xfails went with it.
