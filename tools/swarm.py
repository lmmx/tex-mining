#!/usr/bin/env python3
"""Stigmergic coordination for tex-mining: files are the only shared state.

Adapted (freely, and much reduced) from qu-reeds/asoc-autom's tools/swarm.py, itself
distilled from lmmx/mibz2. Same file formats, so participants who know one know the other:

  lines/<id>.md     a unit of work: front matter (title, status, priority, needs, needs_owner)
                    then Question / Where it stands / Threads / dated passes
  holds/<id>        who is working on a line now: by, session, since, until (UTC, no seconds)
  journal/*.md      one entry per contribution: Did / Found / Left / Sensed / Utility
  limits.conf       the ceiling; max_live_holds: 0 stops everyone at their next checkpoint

The push decides: a hold exists once the commit adding it is on the medium branch. Two
participants racing for one hold → one push lands, the other is rejected and backs off.

Commands (each one that touches the medium fetches first: that is a checkpoint):
  brief  [--by KIND]            state of play + a random draw among the best free lines
  claim  LINE --by KIND         take a hold (commit + push only the hold file)
  renew  LINE --session S       extend your hold
  release LINE --session S      drop your hold
  sync                          pull --rebase then push (your marks reach the medium)
  status                        write STATUS.md from the files (no model involved)
Stdlib only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import random
import re
import secrets
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FMT = "%Y-%m-%dT%H:%MZ"


def git(*args: str, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", ROOT, *args], text=True, capture_output=True, check=check)


def medium() -> str:
    m = re.search(r"^medium:\s*(\S+)", read(os.path.join(ROOT, "limits.conf")), re.M)
    return m.group(1) if m else git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip()


def read(p: str) -> str:
    try:
        with open(p, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return ""


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(second=0, microsecond=0)


def limits() -> dict:
    out = {}
    for line in read(os.path.join(ROOT, "limits.conf")).splitlines():
        m = re.match(r"^\s*([a-z_]+):\s*(\S+)", line)
        if m:
            out[m.group(1)] = m.group(2)
    return out


def front(text: str) -> dict:
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    if not m:
        return {}
    d = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            d[k.strip()] = v.strip()
    return d


def lines() -> dict[str, dict]:
    d = os.path.join(ROOT, "lines")
    out = {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.endswith(".md") and f != "README.md":
            text = read(os.path.join(d, f))
            fm = front(text)
            fm["id"] = f[:-3]
            fm["last"] = (re.findall(r"^### (.+)$", text, re.M) or ["(no passes)"])[-1]
            fm["open_threads"] = len(re.findall(r"^- \[ \]", text, re.M))
            out[fm["id"]] = fm
    return out


def holds() -> dict[str, dict]:
    d = os.path.join(ROOT, "holds")
    out = {}
    for f in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if f.startswith((".", "README")):
            continue
        h = {}
        for line in read(os.path.join(d, f)).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                h[k.strip()] = v.strip()
        try:
            h["live"] = dt.datetime.strptime(h.get("until", ""), FMT).replace(tzinfo=dt.timezone.utc) > now()
        except ValueError:
            h["live"] = True  # unreadable until: stands until a person fixes it
        out[f] = h
    return out


def checkpoint() -> None:
    br = medium()
    r = git("pull", "--rebase", "--autostash", "--quiet", "origin", br, check=False)
    if r.returncode:
        print(f"checkpoint: pull failed ({r.stderr.strip()[:200]}); resolve before going on", file=sys.stderr)
    lim = limits()
    if lim.get("max_live_holds") == "0":
        print("DRAIN: max_live_holds is 0. Take nothing new; finish, journal, release, leave.")


def cmd_brief(a) -> None:
    checkpoint()
    L, H = lines(), holds()
    lim = limits()
    live = {k: v for k, v in H.items() if v["live"]}
    print(f"medium: {medium()}   live holds: {len(live)}/{lim.get('max_live_holds', '?')}")
    owner = [x for x in L.values() if x.get("needs_owner")]
    if owner:
        print("\nwaiting on the owner:")
        for x in owner:
            print(f"  {x['id']}: {x['needs_owner']}")
    print("\nheld:")
    for k, v in live.items():
        print(f"  {k:32} {v.get('by', '?'):12} until {v.get('until')}")
    free = [x for x in L.values() if x.get("status", "open") == "open" and x["id"] not in live and not x.get("needs_owner")]
    free.sort(key=lambda x: (int(x.get("priority", 3) or 3), -x["open_threads"]))
    print("\nfree lines (priority, open threads, last mark):")
    for x in free:
        print(f"  p{x.get('priority', 3)} {x['id']:32} {x['open_threads']:2}  {x['last'][:60]}")
    if free:
        best = int(free[0].get("priority", 3) or 3)
        pool = [x for x in free if int(x.get("priority", 3) or 3) == best]
        print(f"\ndraw: {random.choice(pool)['id']}")
    jd = os.path.join(ROOT, "journal")
    if os.path.isdir(jd):
        recent = sorted(f for f in os.listdir(jd) if f.endswith(".md") and f != "README.md")[-5:]
        print("\nrecent journal:", *recent, sep="\n  ")


def cmd_claim(a) -> None:
    checkpoint()
    lim = limits()
    H = holds()
    live = [k for k, v in H.items() if v["live"]]
    if lim.get("max_live_holds") == "0" or len(live) >= int(lim.get("max_live_holds", 99)):
        sys.exit("refused: the ceiling in limits.conf is reached")
    if a.line in H and H[a.line]["live"]:
        sys.exit(f"refused: {a.line} is held by {H[a.line].get('by')} until {H[a.line].get('until')}")
    session = secrets.token_hex(3)
    t = now()
    until = t + dt.timedelta(hours=float(lim.get("hold_hours", 1)))
    p = os.path.join(ROOT, "holds", a.line)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(f"by: {a.by}\nsession: {session}\nsince: {t.strftime(FMT)}\nuntil: {until.strftime(FMT)}\n")
    git("add", p)
    git("commit", "-q", "-m", f"hold: {a.line} ({a.by})", "--", p)
    r = git("push", "-q", "origin", f"HEAD:{medium()}", check=False)
    if r.returncode:
        git("reset", "-q", "--hard", "HEAD~1")
        sys.exit("lost: another push landed first. Read the state again (brief).")
    print(f"acquired {a.line} session {session} until {until.strftime(FMT)}")


def _own(a) -> str:
    p = os.path.join(ROOT, "holds", a.line)
    h = holds().get(a.line)
    if not h:
        sys.exit(f"no hold on {a.line}")
    if h.get("session") != a.session:
        sys.exit(f"{a.line} is not your hold (session {h.get('session')})")
    return p


def cmd_renew(a) -> None:
    checkpoint()
    p = _own(a)
    text = read(p)
    until = now() + dt.timedelta(hours=float(limits().get("hold_hours", 1)))
    text = re.sub(r"^until:.*$", f"until: {until.strftime(FMT)}", text, flags=re.M)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)
    git("commit", "-q", "-m", f"renew: {a.line}", "--", p)
    _push_or_explain(f"renewed {a.line} until {until.strftime(FMT)}")


def cmd_release(a) -> None:
    checkpoint()
    p = _own(a)
    git("rm", "-q", p)
    git("commit", "-q", "-m", f"release: {a.line}", "--", p)
    _push_or_explain(f"released {a.line}")


def _push_or_explain(ok_msg: str) -> None:
    r = git("push", "-q", "origin", f"HEAD:{medium()}", check=False)
    if r.returncode:
        sys.exit(f"committed locally but the push was refused ({r.stderr.strip()[:200]}); run `sync`")
    print(ok_msg)


def cmd_sync(a) -> None:
    checkpoint()
    r = git("push", "-q", "origin", f"HEAD:{medium()}", check=False)
    print("synced" if r.returncode == 0 else f"push refused: {r.stderr.strip()[:300]}")


def cmd_status(a) -> None:
    L, H = lines(), holds()
    out = ["# Status (generated by `tools/swarm.py status`; do not edit)", "",
           f"Generated {now().strftime(FMT)} on `{medium()}`.", "", "| line | status | p | open threads | held by | last mark |",
           "|---|---|---|---|---|---|"]
    for x in sorted(L.values(), key=lambda x: (x.get("status") != "open", int(x.get("priority", 3) or 3), x["id"])):
        h = H.get(x["id"])
        held = f"{h.get('by')} until {h.get('until')}" if h and h["live"] else ""
        out.append(f"| [{x['id']}](lines/{x['id']}.md) | {x.get('status', 'open')} | {x.get('priority', '')} | {x['open_threads']} | {held} | {x['last']} |")
    with open(os.path.join(ROOT, "STATUS.md"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(out) + "\n")
    print("\n".join(out))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    b = sp.add_parser("brief"); b.add_argument("--by", default="")
    c = sp.add_parser("claim"); c.add_argument("line"); c.add_argument("--by", required=True)
    for name in ("renew", "release"):
        x = sp.add_parser(name); x.add_argument("line"); x.add_argument("--session", required=True)
    sp.add_parser("sync"); sp.add_parser("status")
    a = ap.parse_args()
    {"brief": cmd_brief, "claim": cmd_claim, "renew": cmd_renew, "release": cmd_release,
     "sync": cmd_sync, "status": cmd_status}[a.cmd](a)


if __name__ == "__main__":
    main()
