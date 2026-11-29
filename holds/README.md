# Holds

A file here means: someone is working on that line now. Name = the line id (or `tools`,
`protocol` for this machinery, `engine:<module>` for a module of the engine not covered by a line).

```
by: claude-code
session: 3f9a1c
since: 2026-11-29T14:05Z
until: 2026-11-29T15:05Z
```

`python3 tools/swarm.py claim <line> --by <kind>` writes it, commits only it, and pushes. **The
push decides**: if two participants claim at once, one push lands; the other resets and reads
the state again. By hand: pull, check the file isn't there (or its `until` has passed), write
it, commit only it, push; if rejected, undo and start again.

A hold lapses at `until`; anyone may then take it over and continue from what was pushed.
Holds are exclusive on the medium only. Work pushed to another branch is invisible here.
