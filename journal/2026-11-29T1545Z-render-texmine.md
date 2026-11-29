---
line: render-texmine
by: claude-code@8c5188cc
---
**Did:** Reviewed render-texmine and replaced its simulated postrender invariant test with one that runs `render()` through Node KaTeX on a real KaTeX page, re-scans the output and strips annotations.
**Found:** Postrendered display equations got a second nested `katex-display` wrapper (KaTeX's displayMode output already has one), doubling display margins on annotated pages. Fixed in `render.py`; regression in `tests/test_postrender_invariant.py`. Static reading of `texmine.js` predicts three screen-reader faults (unnamed generic focus target, interactive tooltip, no aria-describedby), recorded in the line's thread.
**Left:** An actual VoiceOver/NVDA run (needs a person or a machine with one); pixel parity of whole postrendered pages, not just span pairs.
**Sensed:** A test that simulates the external tool instead of calling it passed while the real path was wrong. Tests for Node-backed paths should call Node when it is installed and skip otherwise.
**Utility:** 2 | postrender is how texmine annotates already-published blog pages, and its output now preserves layout and is verified end to end.
