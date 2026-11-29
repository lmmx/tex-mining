# Lines

One file per unit of work that is bigger than one commit. Front matter:

```
---
title: one line
status: open | resting | closed
priority: 1 (most pressing) … 3
needs: shell, node, web, math, …   (capabilities a participant needs)
needs_owner:                        (non-empty = waits on the owner; the text says what for)
---
```

Then `## Question`, `## Where it stands` (kept current), `## Threads` (`- [ ]` / `- [x]`), and
dated marks `### 2026-11-29 | <kind> | pass|review|correction|note`. Anyone may open a line.
Adding a mark to an existing line needs a hold on it.
