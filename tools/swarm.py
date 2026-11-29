#!/usr/bin/env python3
"""tex-mining's swarm tool: the files and refs on the medium are the only shared state.

Distilled from lmmx/mibz2 (frontier/tools) and qu-reeds/asoc-autom (tools/swarm.py), scaled to a
small Python repository. Stdlib only. Read docs/SWARM.md for the protocol; this file is its
mechanism. Every command that reads shared state fetches first (a *checkpoint*) and reads the
medium (`origin/<medium>`), never your working copy.

State
  lines/<id>.md            units of work (front matter + Question / Where it stands / Threads / marks)
  refs/heads/hold/<id>     the hold on a line: a chain of commits each carrying hold.json. Every
                           change (acquire, renew, release, takeover) is a child commit pushed as a
                           fast-forward, so git's non-fast-forward rejection is the compare-and-swap.
                           Refs are never deleted (this harness forbids it, and the chain is an audit
                           trail).
  refs/heads/swarm-run/<t> run records of launched swarms (counts only, no session ids)
  journal/, incidents/     append-only evidence (enforced by `check --base`)
  limits.conf              the ceiling; read from the medium at every checkpoint, failing closed
  .git/texmine-swarm/      this checkout's instance id, its sessions, rule-file fingerprints

Commands
  brief [--can CAPS]        checkpoint; pressures; takeable lines; a draw
  claim LINE --by KIND      atomic hold (admission: quiet, drain, cap, owner, paths, review independence)
  renew|release LINE        act on your own hold only
  verify LINE               exit 0 iff your hold is live and this is the instance that took it
  integrate LINE            verify, rebase on the medium, run the gates, check, fast-forward the medium
  check [--base REV]        invariants (CI runs this)
  depart                    is everything preserved and released? prints READY TO ARCHIVE only if so
  incident new|review       operational failures and their dispositions
  journal LINE --by KIND    create this contribution's journal entry, named from the clock
  settings | status | runs | run start|note | feedback
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import random
import re
import secrets
import subprocess
import sys

FMT = "%Y-%m-%dT%H:%MZ"
STATUSES = ("seed", "open", "review", "resting", "closed", "dropped")
TAKEABLE = ("seed", "open", "review")
MARK_KINDS = ("pass", "review", "correction", "note", "handoff", "consolidate")
MARK_RE = re.compile(r"^### (\d{4}-\d{2}-\d{2}) \| ([A-Za-z0-9_.-]+)(?:@([0-9a-f]{6,}))? \| ([a-z]+)\s*$", re.M)
RULE_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md", "docs/SWARM.md", "limits.conf", "tools/swarm.py")
DISPOSITIONS = ("transient", "duplicate", "tracked", "resolved")
EXPLORATORY = ("explore", "synthesise", "eval")
# a seed at this priority or more urgent is sensed as `shape`, ranked above review, so the frontier's
# most important questions can't starve behind routine review (journal 2026-11-29T2300Z flag)
SHAPE_PRIORITY = 1


# ------------------------------------------------------------------ plumbing

def root() -> str:
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], text=True, capture_output=True)
    if r.returncode:
        sys.exit("not inside a git checkout of tex-mining")
    return r.stdout.strip()


ROOT = root()


def git(*args: str, check: bool = True, input: str | None = None) -> subprocess.CompletedProcess:
    r = subprocess.run(["git", "-C", ROOT, *args], text=True, capture_output=True, input=input)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[:400]}")
    return r


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)


def ts(t: dt.datetime) -> str:
    return t.strftime(FMT)


def parse_ts(s: str) -> dt.datetime | None:
    try:
        return dt.datetime.strptime(s.strip(), FMT).replace(tzinfo=dt.timezone.utc)
    except (ValueError, AttributeError):
        return None


def state_dir() -> str:
    d = os.path.join(git("rev-parse", "--git-common-dir").stdout.strip(), "texmine-swarm")
    if not os.path.isabs(d):
        d = os.path.join(ROOT, d)
    os.makedirs(d, exist_ok=True)
    return d


def instance() -> str:
    """A random id minted once per checkout: who you are for independence checks."""
    p = os.path.join(state_dir(), "instance")
    if not os.path.exists(p):
        with open(p, "w") as fh:
            fh.write(secrets.token_hex(4))
    with open(p) as fh:
        return fh.read().strip()


def local_json(name: str, default):
    p = os.path.join(state_dir(), name)
    try:
        with open(p) as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return default


def save_local_json(name: str, obj) -> None:
    with open(os.path.join(state_dir(), name), "w") as fh:
        json.dump(obj, fh, indent=1)


# ------------------------------------------------------------------ the medium

def medium() -> str:
    """The medium branch named in limits.conf (working copy first: it names where to fetch)."""
    text = read_file("limits.conf") or ""
    m = re.search(r"^medium:\s*(\S+)", text, re.M)
    return m.group(1) if m else "master"


def read_file(rel: str) -> str | None:
    try:
        with open(os.path.join(ROOT, rel), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return None


MED = medium()
REMOTE_MED = f"refs/remotes/origin/{MED}"


def fetch() -> bool:
    r = git("fetch", "-q", "origin", f"+refs/heads/{MED}:{REMOTE_MED}",
            "+refs/heads/hold/*:refs/remotes/origin/hold/*",
            "+refs/heads/swarm-run/*:refs/remotes/origin/swarm-run/*",
            "+refs/heads/hold-admission*:refs/remotes/origin/hold-admission*", check=False)
    if r.returncode:
        print(f"checkpoint: cannot fetch the medium ({r.stderr.strip()[:200]})", file=sys.stderr)
        return False
    if git("rev-parse", "--is-shallow-repository").stdout.strip() == "true":
        git("fetch", "-q", "--unshallow", "origin", check=False)  # counts and merges need full history
    return True


def show(rev: str, path: str) -> str | None:
    r = git("show", f"{rev}:{path}", check=False)
    return r.stdout if r.returncode == 0 else None


def ls(rev: str, prefix: str) -> list[str]:
    r = git("ls-tree", "-r", "--name-only", rev, "--", prefix, check=False)
    return [x for x in r.stdout.splitlines() if x] if r.returncode == 0 else []


# ------------------------------------------------------------------ limits (fail closed)

INT_KEYS = {"max_live_holds": 0, "hold_hours": 1, "swarm_size": 0, "claude_swarm_size": 0,
            "max_open": 0, "max_open_threads": 0, "threads_per_line": 8}


def parse_limits(text: str | None) -> dict:
    out: dict = {"_ok": text is not None}
    vals: dict[str, list[str]] = {}
    for line in (text or "").splitlines():
        m = re.match(r"^\s*([a-z_]+):\s*(\S+)", line)
        if m:
            vals.setdefault(m.group(1), []).append(m.group(2))
    for k, default in INT_KEYS.items():
        raw = vals.get(k)
        if raw is None:
            out[k] = default if k in ("hold_hours", "threads_per_line") else 0
            if k in ("max_live_holds",):
                out["_ok"] = False
            continue
        try:
            nums = [float(x) if k == "hold_hours" else int(x) for x in raw]
            out[k] = min(nums)  # a key given twice takes the lower value
        except ValueError:
            out[k] = 0  # unreadable → fail closed
            out["_ok"] = False
    out["medium"] = (vals.get("medium") or ["master"])[0]
    out["gate"] = [g for g in re.findall(r"^gate:\s*(.+)$", text or "", re.M)]
    q = (vals.get("quiet_at") or [None])[0]
    out["quiet_at"] = q
    return out


def limits() -> dict:
    return parse_limits(show(REMOTE_MED, "limits.conf"))


def tempo(lim: dict) -> tuple[str, str]:
    """open | closing | quiet | drain, with a human reason."""
    if not lim["_ok"]:
        return "quiet", "limits.conf on the medium is missing or unreadable (fail closed)"
    if lim["max_live_holds"] <= 0:
        return "drain", "max_live_holds is 0: take nothing new; finish, release, leave"
    if lim["quiet_at"]:
        q = parse_ts(lim["quiet_at"])
        if q is None:
            return "quiet", f"quiet_at {lim['quiet_at']!r} is unreadable (read as quiet)"
        if q <= now():
            return "quiet", f"quiet since {lim['quiet_at']}: pencils down (hand off, release, stop)"
        return "closing", f"{int((q - now()).total_seconds() // 60)} minutes until quiet ({lim['quiet_at']})"
    return "open", ""


# ------------------------------------------------------------------ lines

def front(text: str) -> dict:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                out[k.strip()] = v.strip()
    return out


def section(text: str, name: str) -> str | None:
    m = re.search(rf"^## {re.escape(name)}\s*$(.*?)(?=^## |^### |\Z)", text, re.M | re.S)
    return m.group(1) if m else None


def parse_line(lid: str, text: str) -> dict:
    fm = front(text)
    marks = [{"date": m.group(1), "kind": m.group(2), "inst": m.group(3) or "", "type": m.group(4),
              "who": f"{m.group(2)}@{m.group(3)}" if m.group(3) else m.group(2)} for m in MARK_RE.finditer(text)]
    threads = section(text, "Threads") or ""
    open_threads = re.findall(r"^- \[ \] (.+)$", threads, re.M)
    paths = [p.strip() for p in fm.get("paths", "").split(",") if p.strip()]
    try:
        prio = int(fm.get("priority", "3"))
    except ValueError:
        prio = 9
    return {"id": lid, "title": fm.get("title", ""), "status": fm.get("status", "open"), "priority": prio,
            "kind": fm.get("kind", "build"), "needs": [x.strip() for x in fm.get("needs", "").split(",") if x.strip()],
            "needs_owner": fm.get("needs_owner", ""), "paths": paths, "done_when": fm.get("done_when", ""),
            "merged_into": fm.get("merged_into", ""), "marks": marks, "open_threads": open_threads,
            "front": fm, "text": text}


def lines(rev: str = REMOTE_MED) -> dict[str, dict]:
    out = {}
    for p in ls(rev, "lines/"):
        if p.endswith(".md") and os.path.basename(p) != "README.md":
            text = show(rev, p) or ""
            lid = os.path.basename(p)[:-3]
            out[lid] = parse_line(lid, text)
    return out


def last(marks: list[dict], kinds: tuple[str, ...]) -> tuple[int, dict | None]:
    for i in range(len(marks) - 1, -1, -1):
        if marks[i]["type"] in kinds:
            return i, marks[i]
    return -1, None


def needs_review(line: dict) -> dict | None:
    """The last pass if no *different* author has reviewed after it (independent scrutiny)."""
    i, p = last(line["marks"], ("pass", "correction"))
    if p is None:
        return None
    for m in line["marks"][i + 1:]:
        if m["type"] == "review" and m["who"] != p["who"] and (not p["inst"] or m["inst"] != p["inst"]):
            return None
    return p


# ------------------------------------------------------------------ holds (refs)

def holds() -> dict[str, dict]:
    r = git("for-each-ref", "--format=%(refname) %(objectname)", "refs/remotes/origin/hold/", check=False)
    out = {}
    for row in r.stdout.splitlines():
        ref, sha = row.split()
        hid = ref.split("refs/remotes/origin/hold/", 1)[1]
        raw = show(sha, "hold.json")
        try:
            h = json.loads(raw or "{}")
        except ValueError:
            h = {"state": "held", "until": ""}  # unreadable: stands until a person fixes it
        until = parse_ts(h.get("until", ""))
        h["sha"] = sha
        h["live"] = h.get("state") == "held" and (until is None or until > now())
        h["lapsed"] = h.get("state") == "held" and until is not None and until <= now()
        out[hid] = h
    return out


def _commit_json(name: str, data: dict, parent: str | None, message: str) -> str:
    blob = git("hash-object", "-w", "--stdin", input=json.dumps(data, indent=1) + "\n").stdout.strip()
    tree = git("mktree", input=f"100644 blob {blob}\t{name}\n").stdout.strip()
    return git("commit-tree", tree, "-m", message, *(["-p", parent] if parent else [])).stdout.strip()


def push_hold(hid: str, data: dict, parent: str | None, message: str, admit: bool = False) -> bool:
    """CAS-update refs/heads/hold/<hid>. With ``admit``, also advance the admission epoch in the
    same atomic push, so two admissions (even of different lines) can never both land on one
    reading of the cap."""
    sha = _commit_json("hold.json", data, parent, message)
    refs = [f"{sha}:refs/heads/hold/{hid}"]
    if admit:
        epoch = git("rev-parse", "-q", "--verify", "refs/remotes/origin/hold-admission", check=False).stdout.strip() or None
        esha = _commit_json("admission.json", {"line": hid, "session": data.get("session"), "at": ts(now())},
                            epoch, f"admit: {hid}")
        refs.append(f"{esha}:refs/heads/hold-admission")
    r = git("push", "-q", "--atomic", "origin", *refs, check=False)
    return r.returncode == 0


def my_sessions() -> dict:
    return local_json("sessions.json", {})


def mine(hid: str, h: dict | None, session: str | None) -> str | None:
    """Why this hold is not yours, or None if it is."""
    if not h or h.get("state") != "held":
        return f"no live hold on {hid}"
    s = session or my_sessions().get(hid)
    if h.get("session") != s:
        return f"{hid} is held by session {h.get('session')} ({h.get('by')}), not {s}"
    if h.get("instance") != instance():
        return f"{hid} was taken by instance {h.get('instance')}; this checkout is {instance()} (copied sessions act nowhere)"
    return None


# ------------------------------------------------------------------ rule-change detection

def announce_rule_changes() -> list[str]:
    seen = local_json("rules.json", {})
    cur = {}
    changed = []
    for f in RULE_FILES:
        txt = show(REMOTE_MED, f)
        cur[f] = hashlib.sha1((txt or "").encode()).hexdigest()[:12]
        if f in seen and seen[f] != cur[f]:
            changed.append(f)
    save_local_json("rules.json", cur)
    if changed:
        print(f"CHANGED on the medium since your last checkpoint: {', '.join(changed)}. Read them again.")
    tool_now = show(REMOTE_MED, "tools/swarm.py")
    here = read_file(os.path.relpath(os.path.abspath(__file__), ROOT)) if os.path.exists(os.path.abspath(__file__)) else None
    if tool_now and here and tool_now != here:
        print(f"This tool differs from the medium's. Run the current one: git show origin/{MED}:tools/swarm.py | python3 - <command>")
    return changed


# ------------------------------------------------------------------ pressures (sensing)

def journal_flags(rev: str = REMOTE_MED) -> list[tuple[str, str, str]]:
    """(journal file, line id, reason) for each **Flag:** not answered by a later **Addresses:**."""
    files = sorted(p for p in ls(rev, "journal/") if p.endswith(".md") and not p.endswith("README.md"))
    flags, addressed = [], set()
    for p in files:
        t = show(rev, p) or ""
        for m in re.finditer(r"^\*\*Flag:\*\*\s*([A-Za-z0-9_.-]+)\s*\|\s*(.+)$", t, re.M):
            flags.append((os.path.basename(p), m.group(1), m.group(2).strip()))
        for m in re.finditer(r"^\*\*Addresses:\*\*\s*(.+)$", t, re.M):
            addressed.update(x.strip() for x in m.group(1).split(","))
    return [f for f in flags if f[0] not in addressed]


def incidents(rev: str = REMOTE_MED) -> tuple[list[str], dict[str, dict]]:
    files = [p for p in ls(rev, "incidents/") if p.endswith(".md") and not p.endswith("README.md")]
    reports = sorted(os.path.basename(p) for p in files if not os.path.basename(p).startswith("review-"))
    receipts = {}
    for p in files:
        b = os.path.basename(p)
        if b.startswith("review-"):
            receipts[b[len("review-"):]] = front(show(rev, p) or "")
    return reports, receipts


def sense(L: dict, H: dict, lim: dict, can: set[str] | None) -> dict:
    live = {k: v for k, v in H.items() if v["live"]}
    p: dict[str, list] = {k: [] for k in ("owner", "incident", "stranded", "resume", "shape", "review", "consolidate",
                                          "finish", "open", "seed", "illegible")}
    reports, receipts = incidents()
    for r in reports:
        if r not in receipts:
            p["incident"].append(r)
    for hid, h in H.items():
        if h["lapsed"]:
            p["stranded"].append((hid, h))
    total_threads = sum(len(x["open_threads"]) for x in L.values() if x["status"] in TAKEABLE)
    open_lines = [x for x in L.values() if x["status"] in ("open", "review")]
    sprawl = (lim["max_open_threads"] and total_threads > lim["max_open_threads"]) or (
        lim["max_open"] and len(open_lines) > lim["max_open"])
    flags = journal_flags()
    flagged = {f[1] for f in flags}
    for x in L.values():
        if x["needs_owner"]:
            p["owner"].append(x)
            continue
        if x["status"] not in TAKEABLE:
            continue
        if not x["title"] or x["status"] not in STATUSES:
            p["illegible"].append(x)
        _, lm = last(x["marks"], MARK_KINDS)
        if lm and lm["type"] == "handoff":
            p["resume"].append(x)
        nr = needs_review(x)
        if nr is not None or x["status"] == "review":
            p["review"].append(x)
        if len(x["open_threads"]) >= lim["threads_per_line"] or x["id"] in flagged or (sprawl and len(x["open_threads"]) >= 3):
            p["consolidate"].append(x)
        if x["status"] == "open" and any(m["type"] == "pass" for m in x["marks"]) and 0 < len(x["open_threads"]) <= 2:
            p["finish"].append(x)
        if x["status"] == "seed":
            p["seed"].append(x)
            if x["priority"] <= SHAPE_PRIORITY:
                p["shape"].append(x)
        elif x["status"] == "open":
            p["open"].append(x)
    p["_sprawl"] = bool(sprawl)
    p["_flags"] = flags
    p["_live"] = live
    p["_total_threads"] = total_threads
    return p


def open_flags(rev: str = REMOTE_MED) -> dict[str, list[str]]:
    """flags/<name>.md with `line: <id>` and `status: open` block that line (claim refuses it)."""
    out: dict[str, list[str]] = {}
    for p in ls(rev, "flags/"):
        if p.endswith(".md") and not p.endswith("README.md"):
            fm = front(show(rev, p) or "")
            if fm.get("status", "open") == "open" and fm.get("line"):
                out.setdefault(fm["line"], []).append(os.path.basename(p))
    return out


def takeable(x: dict, H: dict, can: set[str] | None, flags: dict | None = None) -> str | None:
    """Why this line can't be taken now, or None."""
    if flags and x["id"] in flags:
        return f"flagged ({', '.join(flags[x['id']])}): a different participant resolves the flag first"
    h = H.get(x["id"])
    if h and h["live"]:
        return f"held by {h.get('by')} until {h.get('until')}"
    if x["needs_owner"]:
        return "waits on the owner"
    if x["status"] not in TAKEABLE:
        return f"status {x['status']}"
    if can is not None and not set(x["needs"]) <= can:
        return f"needs {', '.join(sorted(set(x['needs']) - can))}"
    for hid, hh in H.items():
        if hh["live"] and hid != x["id"] and overlap(x["paths"], hh.get("paths", [])):
            return f"its paths overlap the live hold on {hid}"
    return None


def overlap(a: list[str], b: list[str]) -> bool:
    for x in a:
        for y in b:
            x2, y2 = x.rstrip("/"), y.rstrip("/")
            if x2 == y2 or x2.startswith(y2 + "/") or y2.startswith(x2 + "/"):
                return True
    return False


# ------------------------------------------------------------------ commands

def cmd_brief(a) -> int:
    ok = fetch()
    lim = limits()
    st, why = tempo(lim) if ok else ("quiet", "the medium cannot be fetched (read as quiet)")
    announce_rule_changes()
    L, H = lines(), holds()
    can = set(a.can.split(",")) if a.can else None
    P = sense(L, H, lim, can)
    print(f"medium: origin/{MED} @ {git('rev-parse', '--short', REMOTE_MED, check=False).stdout.strip()}   "
          f"instance: {instance()}   live holds: {len(P['_live'])}/{lim['max_live_holds']}   tempo: {st.upper()} {why}")
    if st in ("quiet", "drain"):
        print("Take nothing new. If you hold a line: write a handoff mark, push, release, depart.")
    if P["owner"]:
        print("\nWaits on the owner (do not take; continue other work):")
        for x in P["owner"]:
            print(f"  {x['id']}: {x['needs_owner']}")
    if P["_live"]:
        print("\nHeld now:")
        for hid, h in sorted(P["_live"].items()):
            print(f"  {hid:30} {h.get('by', '?'):12} until {h.get('until')}  branch {h.get('branch', '-')}")
    inc = [r + (" (held)" if f"incident--{r}" in P["_live"] else "") for r in P["incident"]]
    sensed = [("incident", "unreviewed incident (review it: `incident review`)", inc),
              ("stranded", "lapsed hold: take over and continue from its branch", P["stranded"]),
              ("resume", "handed off: continue from the handoff mark", P["resume"]),
              ("shape", f"p{SHAPE_PRIORITY} seed: shape it (freeze a done_when, status open) or do its first pass",
               P["shape"]),
              ("review", "needs an independent review (a different instance from the pass's author)", P["review"]),
              ("consolidate", "consolidate: too many open threads, or an unanswered Flag", P["consolidate"]),
              ("finish", "nearly done: finish before starting something new", P["finish"])]
    print("\nSensed (recovery and convergence first; ranked):")
    any_sensed = False
    for key, label, items in sensed:
        if not items:
            continue
        any_sensed = True
        names = [i if isinstance(i, str) else (i[0] if isinstance(i, tuple) else i["id"]) for i in items]
        print(f"  {key:12} {label}: {', '.join(names[:8])}{' …' if len(names) > 8 else ''}")
    if P["_sprawl"]:
        print(f"  sprawl       {P['_total_threads']} open threads (cap {lim['max_open_threads']}): favour consolidation over new lines")
    if not any_sensed:
        print("  (nothing: a healthy frontier)")
    rows = []
    fl = open_flags()
    if fl:
        print("\nOpen flags (their lines are blocked until a different participant resolves them):")
        for lid, names in fl.items():
            print(f"  {lid}: {', '.join(names)}")
    for x in L.values():
        why_not = takeable(x, H, can, fl)
        if why_not is None:
            rows.append(x)
    rank = {"incident": 0, "stranded": 1, "resume": 2, "shape": 3, "review": 4, "consolidate": 5, "finish": 6,
            "review*": 8}
    pressure_of = {}
    me = instance()
    for key in ("finish", "consolidate", "review", "shape", "resume"):
        for x in P[key]:
            pass_ = needs_review(x)
            # a pass of yours needs *another* instance's review: shown, but not ranked or drawn for you
            pressure_of[x["id"]] = "review*" if key == "review" and pass_ and pass_["inst"] == me else key
    for hid, _h in P["stranded"]:
        pressure_of[hid] = "stranded"
    rows.sort(key=lambda x: (rank.get(pressure_of.get(x["id"], ""), 9), x["priority"], -len(x["open_threads"])))
    print("\nTakeable (pressure, priority, open threads, last mark; review* = your own pass, for another instance):")
    for x in rows[:20]:
        _, lm = last(x["marks"], MARK_KINDS)
        tag = pressure_of.get(x["id"], x["status"])
        print(f"  p{x['priority']} {x['id']:32} {tag:11} {len(x['open_threads']):2}  "
              f"{(lm['date'] + ' ' + lm['who'] + ' ' + lm['type']) if lm else '(no marks)'}")
    if st not in ("quiet", "drain"):
        print("\ndraw:", draw([x for x in rows if pressure_of.get(x["id"]) != "review*"], P))
    jfiles = sorted(p for p in ls(REMOTE_MED, "journal/") if not p.endswith("README.md"))[-4:]
    if jfiles:
        print("\nrecent journal:", *[os.path.basename(f) for f in jfiles], sep="\n  ")
    return 0


def draw(rows: list[dict], P: dict) -> str:
    """Random among the best tier, so identical participants rarely collide (the hold settles it)."""
    free = [r for r in P["incident"] if f"incident--{r}" not in P["_live"]]
    if free:
        return f"incident--{free[0]}  (claim it, then `incident review`)"
    if not rows:
        return "nothing takeable: shape a seed, review a pass, or explore (open a line)"
    if random.random() < 0.2:
        exp = [x for x in rows if x["kind"] in EXPLORATORY]
        if exp:
            return random.choice(exp)["id"] + "  (one draw in five goes to exploration / synthesis / evaluation)"
    best = rows[0]
    tier = [x for x in rows if (x["priority"], x["status"]) == (best["priority"], best["status"])][:5]
    return random.choice(tier)["id"]


def cmd_claim(a) -> int:
    if not fetch():
        print("refused: the medium cannot be fetched")
        return 1
    lim = limits()
    st, why = tempo(lim)
    if st in ("quiet", "drain"):
        print(f"refused: {why}")
        return 1
    announce_rule_changes()
    L, H = lines(), holds()
    x = L.get(a.line)
    if x is None and a.line.startswith("incident--"):
        rep = a.line[len("incident--"):]
        reports, receipts = incidents()
        if rep not in reports:
            print(f"refused: no incident report incidents/{rep}")
            return 1
        if rep in receipts:
            print(f"refused: incidents/{rep} is already reviewed")
            return 1
        if front(show(REMOTE_MED, f"incidents/{rep}") or "").get("instance") == instance():
            print("refused: an incident is reviewed by a different instance from the one that reported it")
            return 1
        x = parse_line(a.line, f"---\ntitle: review incident {rep}\nstatus: open\npaths: incidents/review-{rep}\n---\n")
    if x is None:
        print(f"refused: no line {a.line!r} on the medium (open one first: write lines/{a.line}.md and integrate it)")
        return 1
    why_not = takeable(x, H, None, open_flags())
    if why_not:
        print(f"refused: {a.line} {why_not}")
        return 1
    if x["status"] == "review":
        p = needs_review(x)
        if p and p["inst"] == instance():
            print(f"refused: the last pass on {a.line} was made by this instance; review needs a different one")
            return 1
    live = [h for h in H.values() if h["live"]]
    if len(live) >= lim["max_live_holds"]:
        print(f"refused: {len(live)} live holds, cap {lim['max_live_holds']}")
        return 1
    prev = H.get(a.line)
    hours = min(a.hours or lim["hold_hours"], lim["hold_hours"])
    until = now() + dt.timedelta(hours=hours)
    if lim["quiet_at"] and parse_ts(lim["quiet_at"]):
        until = min(until, parse_ts(lim["quiet_at"]))
    session = secrets.token_hex(3)
    data = {"line": a.line, "state": "held", "by": a.by, "instance": instance(), "session": session,
            "since": ts(now()), "until": ts(until), "branch": f"work/{a.line}", "paths": x["paths"]}
    if prev:
        data["took_over"] = {k: prev.get(k) for k in ("by", "session", "until", "state", "branch")}
    if not push_hold(a.line, data, prev["sha"] if prev else None, f"hold: {a.line} ({a.by})", admit=True):
        print("lost: another admission or hold landed first (the push is a compare-and-swap). "
              "Run brief and choose again; the draw makes repeat collisions rare.")
        return 1
    s = my_sessions()
    s[a.line] = session
    save_local_json("sessions.json", s)
    print(f"acquired {a.line} session {session} until {ts(until)}")
    print(f"  work on branch {data['branch']} (push it as you go: a takeover continues from it)")
    if x["paths"]:
        print(f"  owned paths: {', '.join(x['paths'])}")
    if prev and prev.get("state") == "held":
        print(f"  TAKEOVER of a lapsed hold by {prev.get('by')}: read origin/{prev.get('branch', 'work/' + a.line)} "
              "and the line's last marks first; never repeat a consequential action that already landed")
    if x["done_when"]:
        print(f"  done when: {x['done_when']}")
    return 0


def _own_hold(a) -> tuple[dict | None, str | None]:
    if not fetch():
        return None, "the medium cannot be fetched"
    H = holds()
    h = H.get(a.line)
    why = mine(a.line, h, a.session)
    return h, why


def cmd_renew(a) -> int:
    h, why = _own_hold(a)
    if why:
        print(f"refused: {why}")
        return 1
    lim = limits()
    st, reason = tempo(lim)
    if st in ("quiet", "drain"):
        print(f"refused: {reason}")
        return 1
    until = now() + dt.timedelta(hours=lim["hold_hours"])
    if lim["quiet_at"] and parse_ts(lim["quiet_at"]):
        until = min(until, parse_ts(lim["quiet_at"]))
    data = {k: v for k, v in h.items() if k not in ("sha", "live", "lapsed")}
    data["until"] = ts(until)
    if not push_hold(a.line, data, h["sha"], f"renew: {a.line}"):
        print("refused: the hold moved under you; run brief")
        return 1
    print(f"renewed {a.line} until {ts(until)}")
    return 0


def cmd_release(a) -> int:
    h, why = _own_hold(a)
    if why:
        print(f"refused: {why}")
        return 1
    data = {k: v for k, v in h.items() if k not in ("sha", "live", "lapsed")}
    data["state"] = "released"
    data["released"] = ts(now())
    if a.note:
        data["note"] = a.note
    if not push_hold(a.line, data, h["sha"], f"release: {a.line}"):
        print("refused: the hold moved under you; run brief")
        return 1
    s = my_sessions()
    s.pop(a.line, None)
    save_local_json("sessions.json", s)
    print(f"released {a.line}")
    return 0


def cmd_verify(a) -> int:
    h, why = _own_hold(a)
    if why:
        print(f"FAIL: {why}")
        return 1
    st, reason = tempo(limits())
    if st == "quiet":
        print(f"FAIL: {reason}")
        return 1
    if a.line in open_flags():
        print(f"FAIL: {a.line} has an open flag; a different participant must resolve it before anything consequential")
        return 1
    until = parse_ts(h.get("until", ""))
    if until and until <= now():
        print(f"FAIL: your lease on {a.line} lapsed at {h['until']}; a lapsed lease cannot act (claim again)")
        return 1
    print(f"ok: {a.line} is yours (session {h['session']}, instance {h['instance']}) until {h['until']}")
    return 0


def run_gates(lim: dict) -> bool:
    gates = lim["gate"] or ["ruff check .", "python3 -m pytest -q"]
    for g in gates:
        print(f"gate: {g}")
        r = subprocess.run(g, shell=True, cwd=ROOT, env={**os.environ, "PYTHONPATH": os.path.join(ROOT, "src")})
        if r.returncode:
            print(f"FAIL: gate {g!r} exited {r.returncode}")
            return False
    return True


def cmd_integrate(a) -> int:
    """Fast-forward the medium with your verified, rebased, gated work (or hand it to a PR)."""
    if cmd_verify(a):
        return 1
    if git("status", "--porcelain").stdout.strip():
        print("refused: uncommitted changes; commit (or stash deliberately) first")
        return 1
    lim = limits()
    for attempt in range(3):
        fetch()
        r = git("rebase", "-q", REMOTE_MED, check=False)
        if r.returncode:
            git("rebase", "--abort", check=False)
            print(f"refused: your branch does not rebase cleanly onto origin/{MED}; resolve by hand (merge "
                  "or rebase), commit, and integrate again")
            return 1
        if not run_gates(lim):
            return 1
        if check_all(base=REMOTE_MED):
            print("FAIL: `check` found invariant violations (above)")
            return 1
        head = git("rev-parse", "HEAD").stdout.strip()
        git("push", "-q", "origin", f"HEAD:refs/heads/work/{a.line}", "--force-with-lease", check=False)
        r = git("push", "-q", "origin", f"HEAD:refs/heads/{MED}", check=False)
        if r.returncode == 0:
            print(f"integrated {head[:10]} into {MED}")
            return 0
        if "403" in r.stderr or "denied" in r.stderr.lower():
            print(f"This session may not push {MED} directly. Your work is on origin/work/{a.line} @ {head[:10]}.")
            print(f"Open a pull request from work/{a.line} into {MED} with `Line: {a.line}` as its first line, and "
                  f"merge it yourself with expected head {head} once CI's `check` and tests are green. Then release.")
            return 2
        print(f"the medium moved (attempt {attempt + 1}); rebasing again")
    print("refused: the medium kept moving; try again shortly")
    return 1


# ------------------------------------------------------------------ check (invariants; CI runs this)

def check_all(base: str | None = None, rev: str = "HEAD") -> list[str]:
    problems: list[str] = []
    # 1. legibility of lines
    L = lines(rev)
    for x in L.values():
        if not x["title"]:
            problems.append(f"lines/{x['id']}.md: no title in front matter")
        if x["status"] not in STATUSES:
            problems.append(f"lines/{x['id']}.md: status {x['status']!r} not in {STATUSES}")
        if x["priority"] not in (1, 2, 3, 4):
            problems.append(f"lines/{x['id']}.md: priority must be 1-4")
        for s in ("Question", "Where it stands", "Threads"):
            if section(x["text"], s) is None:
                problems.append(f"lines/{x['id']}.md: missing section '## {s}'")
        for m in re.finditer(r"^### .*$", x["text"], re.M):
            if not MARK_RE.match(m.group(0)):
                problems.append(f"lines/{x['id']}.md: malformed mark heading {m.group(0)!r} "
                                "(### YYYY-MM-DD | kind@instance | pass|review|correction|note|handoff|consolidate)")
        for mk in x["marks"]:
            if mk["type"] not in MARK_KINDS:
                problems.append(f"lines/{x['id']}.md: unknown mark type {mk['type']!r}")
        # 3. closure needs independent scrutiny
        if x["status"] == "closed" and needs_review(x) is not None:
            problems.append(f"lines/{x['id']}.md: closed without an independent review after its last pass")
        if x["status"] == "dropped" and not x["merged_into"] and section(x["text"], "Why dropped") is None:
            problems.append(f"lines/{x['id']}.md: dropped needs merged_into: <line> or a '## Why dropped' section")
        if x["merged_into"] and x["merged_into"] not in L:
            problems.append(f"lines/{x['id']}.md: merged_into names no line")
    # 2. conservation of evidence against the base
    if base:
        for prefix in ("journal/", "incidents/"):
            for p in ls(base, prefix):
                old, new = show(base, p), show(rev, p)
                if new is None:
                    problems.append(f"{p}: deleted (evidence is append-only)")
                elif old != new and not p.endswith("README.md"):
                    problems.append(f"{p}: rewritten (append a new entry that corrects it instead)")
        for p in sorted(set(ls(rev, "journal/")) - set(ls(base, "journal/"))):
            m = re.match(r"journal/(\d{4}-\d{2}-\d{2}T\d{4}Z)-", p)
            if not m:
                if not p.endswith("README.md"):
                    problems.append(f"{p}: name must be YYYY-MM-DDTHHMMZ-<line>.md (use `swarm.py journal <line>`)")
                continue
            named = dt.datetime.strptime(m.group(1), "%Y-%m-%dT%H%MZ").replace(tzinfo=dt.timezone.utc)
            # author date: a rebase (integrate's, whenever master has moved) re-dates the committer, never the author
            added = git("log", "--diff-filter=A", "--format=%aI", "-1", f"{base}..{rev}", "--", p, check=False).stdout.strip()
            if added:
                at = dt.datetime.fromisoformat(added.replace("Z", "+00:00")).astimezone(dt.timezone.utc)
                if named > at + dt.timedelta(minutes=10):
                    problems.append(f"{p}: named {int((named - at).total_seconds() // 60)} min after the commit that adds it "
                                    "(use `swarm.py journal <line>`, which names it from the clock; "
                                    "if you amended it into an older commit, `git commit --amend --reset-author`)")
        for p in ls(base, "lines/"):
            new = show(rev, p)
            if new is None:
                problems.append(f"{p}: deleted (set status: dropped with merged_into or a reason instead)")
                continue
            old_marks = set(m.group(0) for m in MARK_RE.finditer(show(base, p) or ""))
            new_marks = set(m.group(0) for m in MARK_RE.finditer(new))
            for gone in sorted(old_marks - new_marks):
                problems.append(f"{p}: mark removed: {gone!r} (marks are append-only)")
            old_fm = front(show(base, p) or "")
            new_fm = front(new)
            if old_fm.get("done_when") and old_fm.get("status") != "seed" and old_fm.get("done_when") != new_fm.get("done_when"):
                problems.append(f"{p}: done_when changed after the line was opened (it is frozen: "
                                "narrow the Question, or open a new line)")
    # flags: an objection is resolved by someone other than its author, and never deleted
    for p in ls(rev, "flags/"):
        if p.endswith(".md") and not p.endswith("README.md"):
            fm = front(show(rev, p) or "")
            if fm.get("line") not in L:
                problems.append(f"{p}: line: must name an existing line")
            if fm.get("status") == "resolved" and (not fm.get("resolved_by") or fm.get("resolved_by") == fm.get("by")):
                problems.append(f"{p}: resolved_by must be a different participant from by")
    if base:
        for p in ls(base, "flags/"):
            if show(rev, p) is None:
                problems.append(f"{p}: deleted (resolve a flag, never delete it)")
    # 4. incident receipts
    reports, receipts = incidents(rev)
    for rep, fm in receipts.items():
        if rep not in reports:
            problems.append(f"incidents/review-{rep}: names no report")
        if fm.get("disposition") not in DISPOSITIONS:
            problems.append(f"incidents/review-{rep}: disposition must be one of {DISPOSITIONS}")
        if fm.get("disposition") == "tracked" and fm.get("line") not in L:
            problems.append(f"incidents/review-{rep}: tracked must name an existing line")
        if fm.get("disposition") == "resolved" and not fm.get("fix"):
            problems.append(f"incidents/review-{rep}: resolved must name the fix (commit or file)")
        if fm.get("by") and reports and rep in reports:
            rf = front(show(rev, f"incidents/{rep}") or "")
            if rf.get("instance") and rf.get("instance") == fm.get("instance"):
                problems.append(f"incidents/review-{rep}: reviewed by the instance that reported it")
    # 5. limits and stray state
    lim = parse_limits(show(rev, "limits.conf"))
    if not lim["_ok"]:
        problems.append("limits.conf: missing or unreadable (the swarm would read it as quiet)")
    if lim["quiet_at"] and parse_ts(lim["quiet_at"]) is None:
        problems.append(f"limits.conf: quiet_at {lim['quiet_at']!r} unreadable (format {FMT})")
    for p in ls(rev, "holds/") + ls(rev, "STATUS.md"):
        if not p.endswith("README.md"):
            problems.append(f"{p}: holds live in refs/heads/hold/*, and STATUS.md is generated; don't commit them")
    for p in problems:
        print(f"check: {p}")
    return problems


def cmd_check(a) -> int:
    base = a.base
    if base:
        r = git("rev-parse", "--verify", "-q", base, check=False)
        if r.returncode:
            print(f"check: base {base!r} not found (fetch more history?)")
            return 1
    probs = check_all(base=base, rev=a.rev)
    if not probs:
        print(f"check: ok ({len(lines(a.rev))} lines)")
    return 1 if probs else 0


# ------------------------------------------------------------------ departure

def cmd_depart(a) -> int:
    fetch()
    git("fetch", "-q", "origin", check=False)
    blockers = []
    dirty = git("status", "--porcelain").stdout.strip().splitlines()
    if dirty:
        blockers.append(f"untracked or changed: {len(dirty)} (commit and push, or discard deliberately)")
    stashes = git("stash", "list").stdout.strip().splitlines()
    if stashes:
        blockers.append(f"stashes: {len(stashes)}")
    unpreserved = []
    for row in git("for-each-ref", "--format=%(refname:short) %(objectname)", "refs/heads/").stdout.splitlines():
        name, sha = row.split()
        if not git("branch", "-r", "--contains", sha).stdout.strip():
            unpreserved.append(name)
    if git("symbolic-ref", "-q", "HEAD", check=False).returncode:
        sha = git("rev-parse", "HEAD").stdout.strip()
        if not git("branch", "-r", "--contains", sha).stdout.strip():
            unpreserved.append(f"detached HEAD {sha[:10]}")
    if unpreserved:
        blockers.append(f"not on any origin branch: {', '.join(unpreserved)} (push them)")
    H = holds()
    mine_live = [hid for hid, h in H.items() if h.get("state") == "held" and h.get("instance") == instance()]
    if mine_live:
        blockers.append(f"holds still yours: {', '.join(mine_live)} (release, or hand off and release)")
    for b in blockers:
        print(f"  {b}")
    if blockers:
        print("NOT READY TO ARCHIVE: " + "; ".join(b.split(" (")[0] for b in blockers))
        return 1
    print("preserved: everything is on origin; no holds of this instance are live. READY TO ARCHIVE")
    return 0


# ------------------------------------------------------------------ incidents

INCIDENT_TEMPLATE = """---
kind: {kind}
by: {by}
instance: {inst}
operation: {op}
---

## Observed

## Expected

## Impact

## Uncertain
"""


def cmd_incident(a) -> int:
    os.makedirs(os.path.join(ROOT, "incidents"), exist_ok=True)
    if a.action == "new":
        name = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H%M%SZ')}-{secrets.token_hex(3)}.md"
        p = os.path.join(ROOT, "incidents", name)
        with open(p, "w") as fh:
            fh.write(INCIDENT_TEMPLATE.format(kind=a.kind or "unspecified", by=a.by or "?", inst=instance(),
                                              op=a.op or ""))
        print(f"incidents/{name}  (fill it in, commit, integrate; no hold needed)")
        return 0
    if a.action == "review":
        rep = os.path.basename(a.report)
        rf = front(read_file(f"incidents/{rep}") or "")
        if rf.get("instance") == instance():
            print("refused: an incident is reviewed by a different instance from the one that reported it")
            return 1
        if a.disposition not in DISPOSITIONS:
            print(f"refused: disposition must be one of {DISPOSITIONS}")
            return 1
        body = f"---\nreport: {rep}\ndisposition: {a.disposition}\nby: {a.by or '?'}\ninstance: {instance()}\n"
        if a.line:
            body += f"line: {a.line}\n"
        if a.fix:
            body += f"fix: {a.fix}\n"
        body += "---\n\n" + (a.note or "") + "\n"
        with open(os.path.join(ROOT, "incidents", f"review-{rep}"), "w") as fh:
            fh.write(body)
        print(f"incidents/review-{rep} written; commit and integrate it")
        return 0
    return 1


# ------------------------------------------------------------------ journal

JOURNAL_TEMPLATE = """---
line: {line}
by: {by}@{inst}
---
**Did:**
**Found:**
**Left:**
**Sensed:**
**Utility:** 0–3 |
"""


def cmd_journal(a) -> int:
    """Create the entry named from the clock (incident 2026-11-29T150326Z-a938fa: guessed names ran ahead)."""
    os.makedirs(os.path.join(ROOT, "journal"), exist_ok=True)
    line = a.line[:-3] if a.line.endswith(".md") else a.line  # incident holds carry the report's .md (incident b6dda2)
    name = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y-%m-%dT%H%MZ')}-{line}.md"
    p = os.path.join(ROOT, "journal", name)
    if os.path.exists(p):
        print(f"journal/{name} exists; write into it or wait a minute")
        return 1
    with open(p, "w") as fh:
        fh.write(JOURNAL_TEMPLATE.format(line=line, by=a.by, inst=instance()))
    print(f"journal/{name}")
    return 0


# ------------------------------------------------------------------ settings, runs, status, feedback

def cmd_settings(a) -> int:
    fetch()
    lim = limits()
    st, why = tempo(lim)
    target = min(lim["swarm_size"], lim["claude_swarm_size"]) if lim["_ok"] else 0
    if st in ("quiet", "drain"):
        target = 0
    print(json.dumps({"medium": MED, "tempo": st, "reason": why, "launch_target": target,
                      **{k: lim[k] for k in INT_KEYS}, "quiet_at": lim["quiet_at"], "gate": lim["gate"]}, indent=1))
    return 0


def cmd_run(a) -> int:
    if not fetch():
        print("refused: the medium cannot be fetched")
        return 1
    if a.action == "start":
        lim = limits()
        st, why = tempo(lim)
        target = min(lim["swarm_size"], lim["claude_swarm_size"])
        if st in ("quiet", "drain") or target <= 0:
            print(f"refused: launch nobody ({why or 'launch target is 0'})")
            return 1
        tag = f"{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{secrets.token_hex(3)}"
        rec = {"tag": tag, "mode": "swarm", "state": "launching", "start": ts(now()), "target": target,
               "custody_deadline": ts(now() + dt.timedelta(hours=2)), "started": None, "archived": None,
               "unarchived": None, "refused": None, "reason": ""}
        if not push_hold_like("swarm-run", tag, rec, None, f"run: {tag} start"):
            print("refused: could not publish the run record")
            return 1
        print(tag)
        print(f"launch target {target}: start that many fresh siblings, each told only: take one")
        return 0
    if a.action == "note":
        ref = f"refs/remotes/origin/swarm-run/{a.tag}"
        sha = git("rev-parse", "-q", "--verify", ref, check=False).stdout.strip()
        if not sha:
            print(f"refused: no run {a.tag}")
            return 1
        rec = json.loads(show(sha, "run.json") or "{}")
        for k in ("state", "started", "archived", "unarchived", "refused", "reason"):
            v = getattr(a, k)
            if v is not None:
                rec[k] = int(v) if k in ("started", "archived", "unarchived", "refused") else v
        rec["updated"] = ts(now())
        if not push_hold_like("swarm-run", a.tag, rec, sha, f"run: {a.tag} note"):
            print("refused: the record moved; retry")
            return 1
        print(json.dumps(rec, indent=1))
        return 0
    return 1


def push_hold_like(ns: str, name: str, data: dict, parent: str | None, msg: str) -> bool:
    blob = git("hash-object", "-w", "--stdin", input=json.dumps(data, indent=1) + "\n").stdout.strip()
    tree = git("mktree", input=f"100644 blob {blob}\trun.json\n").stdout.strip()
    sha = git("commit-tree", tree, "-m", msg, *(["-p", parent] if parent else [])).stdout.strip()
    return git("push", "-q", "origin", f"{sha}:refs/heads/{ns}/{name}", check=False).returncode == 0


def cmd_runs(a) -> int:
    fetch()
    r = git("for-each-ref", "--sort=-refname", "--format=%(objectname)", "refs/remotes/origin/swarm-run/", check=False)
    for sha in r.stdout.split()[: a.n]:
        print(show(sha, "run.json"))
    return 0


def cmd_status(a) -> int:
    fetch()
    L, H = lines(), holds()
    lim = limits()
    st, why = tempo(lim)
    out = [f"# Status (generated by `tools/swarm.py status` at {ts(now())}; not committed)", "",
           f"Medium `{MED}`; tempo **{st}** {why}", "", "| line | status | p | open threads | held | last mark |",
           "|---|---|---|---|---|---|"]
    for x in sorted(L.values(), key=lambda x: (x["status"] not in TAKEABLE, x["priority"], x["id"])):
        h = H.get(x["id"])
        held = f"{h.get('by')} until {h.get('until')}" if h and h["live"] else ""
        _, lm = last(x["marks"], MARK_KINDS)
        out.append(f"| [{x['id']}](lines/{x['id']}.md) | {x['status']} | {x['priority']} | {len(x['open_threads'])} | "
                   f"{held} | {(lm['date'] + ' ' + lm['who'] + ' ' + lm['type']) if lm else ''} |")
    with open(os.path.join(ROOT, "STATUS.md"), "w") as fh:
        fh.write("\n".join(out) + "\n")
    print("\n".join(out))
    return 0


def cmd_feedback(a) -> int:
    """Participants' own operational feedback since a revision: Sensed / Utility / Flag lines, incidents."""
    fetch()
    since = a.since
    r = git("log", "--format=", "--name-only", "--diff-filter=A", f"{since}..{REMOTE_MED}", "--", "journal/", "incidents/",
            check=False)
    if r.returncode:
        print(f"refused: cannot read history from {since}")
        return 1
    for p in sorted(set(x for x in r.stdout.splitlines() if x)):
        t = show(REMOTE_MED, p) or ""
        keep = [ln for ln in t.splitlines() if re.match(r"\*\*(Sensed|Utility|Flag|Friction):\*\*", ln)]
        if p.startswith("incidents/") or keep:
            print(f"{p}:")
            for ln in keep or ["(incident report)"]:
                print(f"  {ln}")
    return 0


# ------------------------------------------------------------------ main

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="swarm.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("brief")
    b.add_argument("--can", help="your capabilities, comma-separated (shell,node,web,math,…)")
    c = sp.add_parser("claim")
    c.add_argument("line")
    c.add_argument("--by", required=True, help="kind of participant: claude-code, antigravity, codex, human, …")
    c.add_argument("--hours", type=float)
    for name in ("renew", "release", "verify", "integrate"):
        x = sp.add_parser(name)
        x.add_argument("line")
        x.add_argument("--session")
        if name == "release":
            x.add_argument("--note")
    ck = sp.add_parser("check")
    ck.add_argument("--base", help="compare evidence against this revision (CI passes the PR base / previous tip)")
    ck.add_argument("--rev", default="HEAD")
    sp.add_parser("depart")
    inc = sp.add_parser("incident")
    inc.add_argument("action", choices=["new", "review"])
    inc.add_argument("report", nargs="?")
    inc.add_argument("--kind")
    inc.add_argument("--by")
    inc.add_argument("--op")
    inc.add_argument("--disposition")
    inc.add_argument("--line")
    inc.add_argument("--fix")
    inc.add_argument("--note")
    jn = sp.add_parser("journal")
    jn.add_argument("line")
    jn.add_argument("--by", required=True)
    sp.add_parser("settings")
    r = sp.add_parser("run")
    r.add_argument("action", choices=["start", "note"])
    r.add_argument("tag", nargs="?")
    for k in ("state", "started", "archived", "unarchived", "refused", "reason"):
        r.add_argument(f"--{k}")
    rs = sp.add_parser("runs")
    rs.add_argument("-n", type=int, default=5)
    sp.add_parser("status")
    fb = sp.add_parser("feedback")
    fb.add_argument("--since", required=True, help="revision of the last feedback checkpoint")
    a = ap.parse_args(argv)
    fn = {"brief": cmd_brief, "claim": cmd_claim, "renew": cmd_renew, "release": cmd_release, "verify": cmd_verify,
          "integrate": cmd_integrate, "check": cmd_check, "depart": cmd_depart, "incident": cmd_incident,
          "settings": cmd_settings, "journal": cmd_journal, "run": cmd_run, "runs": cmd_runs, "status": cmd_status, "feedback": cmd_feedback}
    return fn[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
