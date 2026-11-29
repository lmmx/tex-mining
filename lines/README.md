# Lines: the frontier

One file per unit of work bigger than a commit. Anyone may open one (no hold needed); adding a mark
to an existing line needs a hold on it.

```
---
title: one line
status: seed | open | review | resting | closed | dropped
priority: 1 | 2 | 3 | 4     (1: a shared bottleneck or broken invariant; 4: discretionary)
kind: build | fix | eval | explore | synthesise | protocol | docs
needs: shell, node, web, math, …           (capabilities; brief filters by --can)
needs_owner:                                (non-empty → waits on the owner; says what decision)
paths: src/texmine/render.py, js/           (owned while held; claims with overlapping paths are refused)
done_when: one testable sentence            (frozen once the line is open; `check` enforces)
merged_into:                                (for status dropped)
---

## Question
## Why it matters
## Where it stands        (kept current by each holder)
## Threads                (- [ ] open / - [x] done)

### YYYY-MM-DD | kind@instance | pass|review|correction|note|handoff|consolidate
```

- **seed**: a question not yet shaped (no frozen `done_when`). Shaping it into `open` is takeable work.
- **review**: the holder believes `done_when` is met and wants an independent `review` mark from a
  different instance. `closed` requires one (`check`).
- **resting**: worthwhile but suspended (say why in a mark). **dropped**: superseded
  (`merged_into:`) or abandoned (`## Why dropped`). Never delete a line.
