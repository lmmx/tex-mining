# Incidents: failures of the machinery

When the protocol, the tool, the harness or the integration path fails (a lost push nobody saw, a
refusal that was wrong, an ambiguity that made two participants do the same work), file a report.
No hold is needed: `python3 tools/swarm.py incident new --kind <kind> --by <kind> --op <what you ran>`,
then fill in Observed / Expected / Impact / Uncertain, commit and integrate.

Reports are immutable. `brief` shows unreviewed reports first. A **different instance** claims
`incident--<report>` and writes the receipt with
`swarm.py incident review <report> --disposition transient|duplicate|tracked|resolved [--line L] [--fix REF]`.
`tracked` names the line that will repair the mechanism; `resolved` names the fix. Prefer fixes
that make the class of failure *sensed* (a pressure, a refusal or a check) over more prose.
