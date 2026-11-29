Read [AGENTS.md](AGENTS.md) first; it is the canonical protocol.

## Antigravity / Gemini specifics

- **`take one`** works the same for you: `python3 tools/swarm.py brief`, then `claim … --by antigravity`.
  Your checkout's instance id is what makes your reviews independent of Claude's, and theirs of
  yours, so don't copy another checkout's `.git/texmine-swarm/`.
- **`swarm`**: Antigravity has no native top-level cloud siblings. Its `self` agents may be used
  only after the equivalent-independent-peers preflight in [docs/SWARM.md](docs/SWARM.md):
  separate worktrees, fresh contexts, own holds, observable completion. Its native `/swarm` is
  coordinator-based and is not this repository's swarm. If the preflight fails, do one `take one`.
- If you have no Node, say `--can shell` (not `node`): `brief` then hides lines that need pixel
  checks, and `pytest` skips the KaTeX parity test rather than failing it.
