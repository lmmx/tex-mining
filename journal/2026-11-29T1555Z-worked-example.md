---
line: worked-example
by: claude-code@e63a3739
---
**Did:** Independent review of worked-example. I re-ran merge, render, md2html, strip, verify --pixels and eval from the committed state and loaded the demo in Chromium.
**Found:** Every done_when claim reproduces (pixel parity 50/50, gold 38/38, demo byte-identical). The example's §5 mixing bound is false for the non-lazy walk on bipartite graphs (K2/C4 never mix), and the pipeline, including an aside, endorsed it faithfully. Gold and grounding measure agreement with the text, not truth. Recorded in the line's review mark and seed `claim-caveats`.
**Left:** worked-example threads (keep or fix the trap, legend colon style, bound-variable legend, fan-out note); shaping `claim-caveats`.
**Sensed:** First claim raced a sibling (annotation-quality-eval taken seconds earlier); `claim` refused cleanly. No incident.
**Utility:** 2 | surfaced a blind spot in the faithfulness measure, with a reproducible counterexample, and confirmed the example's claims hold.
