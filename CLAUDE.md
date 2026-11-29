@AGENTS.md

## Claude Code (cloud) specifics

- **Siblings** for `swarm`: native cloud sessions via the remote-session tools (`create_session`
  with the repository and `master`, prompt exactly `take one`, a title like
  `tex-mining take one (<tag> #N)` and the tag `swarm-<tag>`). Never use subagents as
  participants. The harness refused a 50th sibling in a related repository, so `claude_swarm_size`
  in `limits.conf` stays below that; don't probe the ceiling.
- **Custody tools:** `list_sessions` (children), `get_session` (its `unpushed_work` is binding),
  `archive_session`, and `send_later` for the single one-off custody wakeup. Tools can arrive
  late: if one isn't listed, check for it once (tool search) before concluding it's unavailable,
  and record a refusal.
- **Pushing:** a session's git proxy may refuse pushes outside its designated branch, and always
  refuses ref deletion (holds are never deleted, by design). If `swarm.py integrate` reports that
  `master` can't be pushed, follow its PR instructions; the GitHub tools can merge a PR you
  opened, once CI is green, with the expected head SHA.
- **Commit identity and trailers** are an owner decision (see `lines/commit-attribution-policy.md`).
  Until it is made, follow the harness's attribution instructions.
