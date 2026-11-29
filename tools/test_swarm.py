"""Tests for tools/swarm.py against throwaway bare remotes (no network).

Each test builds an origin with a master carrying limits.conf and lines/, and clones it as
independent participants (separate checkouts → separate instance ids).
"""

import json
import os
import subprocess
import sys

import pytest

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "swarm.py")

LINE = """---
title: {title}
status: {status}
priority: {prio}
kind: build
needs: shell
needs_owner: {owner}
paths: {paths}
done_when: tests pass
---

## Question

q

## Where it stands

w

## Threads

- [ ] one
{marks}"""


def sh(cwd, *args, check=True, inp=None):
    r = subprocess.run(list(args), cwd=cwd, text=True, capture_output=True, input=inp)
    if check and r.returncode:
        raise AssertionError(f"{args}: {r.stdout}\n{r.stderr}")
    return r


def tool(cwd, *args):
    r = subprocess.run([sys.executable, TOOL, *args], cwd=cwd, text=True, capture_output=True)
    return r.returncode, r.stdout + r.stderr


def line(title="t", status="open", prio=2, owner="", paths="", marks=""):
    return LINE.format(title=title, status=status, prio=prio, owner=owner, paths=paths, marks=marks)


@pytest.fixture()
def origin(tmp_path):
    bare = tmp_path / "origin.git"
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", "master", str(bare))
    seed = tmp_path / "seed"
    sh(tmp_path, "git", "clone", "-q", str(bare), str(seed))
    for k, v in {"user.email": "t@example.com", "user.name": "t"}.items():
        sh(seed, "git", "config", k, v)
    (seed / "limits.conf").write_text("medium: master\nmax_live_holds: 2\nhold_hours: 1\nswarm_size: 3\n"
                                      "claude_swarm_size: 49\nmax_open: 10\nmax_open_threads: 50\nthreads_per_line: 8\n")
    (seed / "lines").mkdir()
    (seed / "lines" / "alpha.md").write_text(line("alpha", paths="src/a"))
    (seed / "lines" / "beta.md").write_text(line("beta", paths="src/b"))
    (seed / "lines" / "gamma.md").write_text(line("gamma", paths="src/a/sub"))
    (seed / "lines" / "delta.md").write_text(line("delta", paths="docs"))
    (seed / "lines" / "owned.md").write_text(line("owned", owner="licence choice"))
    (seed / "journal").mkdir()
    (seed / "journal" / "2026-01-01T0000Z-x.md").write_text("---\nline: alpha\nby: t\n---\n**Did:** x\n")
    sh(seed, "git", "add", "-A")
    sh(seed, "git", "commit", "-qm", "seed")
    sh(seed, "git", "push", "-q", "origin", "master")
    return tmp_path, bare


def clone(origin, name):
    tmp, bare = origin
    d = tmp / name
    sh(tmp, "git", "clone", "-q", str(bare), str(d))
    for k, v in {"user.email": f"{name}@example.com", "user.name": name}.items():
        sh(d, "git", "config", k, v)
    return d


def test_claim_is_exclusive_and_release_frees(origin):
    a, b = clone(origin, "a"), clone(origin, "b")
    rc, out = tool(a, "claim", "alpha", "--by", "test")
    assert rc == 0 and "acquired alpha" in out, out
    rc, out = tool(b, "claim", "alpha", "--by", "test")
    assert rc == 1 and "held by" in out
    session = out_session = None
    rc, out = tool(b, "release", "alpha", "--session", "zzz")
    assert rc == 1 and "not" in out  # cannot release someone else's hold
    rc, out = tool(a, "release", "alpha")
    assert rc == 0, out
    rc, out = tool(b, "claim", "alpha", "--by", "test")
    assert rc == 0, out
    del session, out_session


def test_paths_overlap_and_cap_and_owner(origin):
    a, b = clone(origin, "a"), clone(origin, "b")
    assert tool(a, "claim", "alpha", "--by", "t")[0] == 0
    rc, out = tool(b, "claim", "gamma", "--by", "t")
    assert rc == 1 and "overlap" in out
    rc, out = tool(b, "claim", "owned", "--by", "t")
    assert rc == 1 and "owner" in out
    assert tool(b, "claim", "beta", "--by", "t")[0] == 0
    rc, out = tool(b, "claim", "delta", "--by", "t")
    assert rc == 1 and "cap" in out


def test_admission_epoch_makes_simultaneous_claims_exclusive(origin):
    """Two participants who read the same state race for *different* lines at cap-1."""
    a, b = clone(origin, "a"), clone(origin, "b")
    assert tool(a, "claim", "delta", "--by", "t")[0] == 0  # 1 live of cap 2
    # b reads the same state; a then wins the last admission while b's view is stale
    sh(b, "git", "fetch", "-q", "origin", "+refs/heads/hold-admission:refs/remotes/origin/hold-admission")
    stale = sh(b, "git", "rev-parse", "refs/remotes/origin/hold-admission").stdout.strip()
    assert tool(a, "claim", "alpha", "--by", "t")[0] == 0  # 2 live: cap reached
    # simulate b's racing admission built on the stale epoch: must be rejected atomically
    blob = sh(b, "git", "hash-object", "-w", "--stdin", inp='{"line":"beta"}\n').stdout.strip()
    tree = sh(b, "git", "mktree", inp=f"100644 blob {blob}\tadmission.json\n").stdout.strip()
    epoch = sh(b, "git", "commit-tree", tree, "-p", stale, "-m", "racer").stdout.strip()
    hold = sh(b, "git", "commit-tree", tree, "-m", "racer hold").stdout.strip()
    r = sh(b, "git", "push", "--atomic", "origin", f"{hold}:refs/heads/hold/beta", f"{epoch}:refs/heads/hold-admission",
           check=False)
    assert r.returncode != 0
    assert sh(b, "git", "ls-remote", "origin", "refs/heads/hold/beta").stdout.strip() == ""


def test_verify_depends_on_instance_not_session_string(origin):
    a, b = clone(origin, "a"), clone(origin, "b")
    rc, out = tool(a, "claim", "alpha", "--by", "t")
    session = out.split("session ")[1].split()[0]
    assert tool(a, "verify", "alpha")[0] == 0
    rc, out = tool(b, "verify", "alpha", "--session", session)  # a copied session id is not a hold
    assert rc == 1 and "instance" in out


def test_drain_and_quiet_refuse(origin):
    tmp, bare = origin
    a = clone(origin, "a")
    (a / "limits.conf").write_text((a / "limits.conf").read_text().replace("max_live_holds: 2", "max_live_holds: 0"))
    sh(a, "git", "commit", "-qam", "drain")
    sh(a, "git", "push", "-q", "origin", "master")
    b = clone(origin, "b")
    rc, out = tool(b, "claim", "alpha", "--by", "t")
    assert rc == 1 and "max_live_holds is 0" in out
    (a / "limits.conf").write_text((a / "limits.conf").read_text().replace("max_live_holds: 0", "max_live_holds: 2")
                                   + "quiet_at: 2020-01-01T00:00Z\n")
    sh(a, "git", "commit", "-qam", "quiet")
    sh(a, "git", "push", "-q", "origin", "master")
    rc, out = tool(b, "claim", "alpha", "--by", "t")
    assert rc == 1 and "quiet" in out
    rc, out = tool(b, "settings")
    assert json.loads(out[out.index("{"):])["launch_target"] == 0


def test_unreadable_limits_fail_closed(origin):
    a = clone(origin, "a")
    (a / "limits.conf").write_text("medium: master\nmax_live_holds: lots\n")
    sh(a, "git", "commit", "-qam", "garble")
    sh(a, "git", "push", "-q", "origin", "master")
    rc, out = tool(clone(origin, "b"), "claim", "alpha", "--by", "t")
    assert rc == 1 and ("quiet" in out or "unreadable" in out)


def test_check_conserves_evidence(origin):
    a = clone(origin, "a")
    base = sh(a, "git", "rev-parse", "HEAD").stdout.strip()
    os.remove(a / "journal" / "2026-01-01T0000Z-x.md")
    (a / "lines" / "beta.md").write_text(line("beta", paths="src/b").replace("done_when: tests pass", "done_when: anything"))
    sh(a, "git", "commit", "-qam", "bad")
    rc, out = tool(a, "check", "--base", base)
    assert rc == 1
    assert "deleted (evidence is append-only)" in out and "done_when changed" in out


def test_closure_needs_independent_review(origin):
    a = clone(origin, "a")
    marks = "\n### 2026-01-02 | claude-code@aaaaaa | pass\n\ndid it\n"
    (a / "lines" / "alpha.md").write_text(line("alpha", status="closed", marks=marks))
    sh(a, "git", "commit", "-qam", "close")
    rc, out = tool(a, "check")
    assert rc == 1 and "independent review" in out
    marks += "\n### 2026-01-02 | claude-code@aaaaaa | review\n\nself-review\n"
    (a / "lines" / "alpha.md").write_text(line("alpha", status="closed", marks=marks))
    sh(a, "git", "commit", "-qam", "self review")
    assert tool(a, "check")[0] == 1  # same instance does not count
    marks += "\n### 2026-01-02 | antigravity@bbbbbb | review\n\nindependent\n"
    (a / "lines" / "alpha.md").write_text(line("alpha", status="closed", marks=marks))
    sh(a, "git", "commit", "-qam", "independent")
    rc, out = tool(a, "check")
    assert rc == 0, out


def test_takeover_of_lapsed_hold(origin):
    a, b = clone(origin, "a"), clone(origin, "b")
    rc, out = tool(a, "claim", "alpha", "--by", "t", "--hours", "0.001")  # ~0 minutes: lapses at once
    assert rc == 0
    rc, out = tool(b, "brief")
    assert "stranded" in out
    rc, out = tool(b, "claim", "alpha", "--by", "t")
    assert rc == 0 and "TAKEOVER" in out
    assert tool(a, "verify", "alpha")[0] == 1  # the lapsed holder can no longer act


def test_depart_reports_unpreserved_work(origin):
    a = clone(origin, "a")
    rc, out = tool(a, "depart")
    assert rc == 0 and "READY TO ARCHIVE" in out
    (a / "new.txt").write_text("x")
    rc, out = tool(a, "depart")
    assert rc == 1 and "NOT READY" in out
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-qm", "local only")
    rc, out = tool(a, "depart")
    assert rc == 1 and "not on any origin branch" in out
    sh(a, "git", "push", "-q", "origin", "HEAD:refs/heads/work/x")
    tool(a, "claim", "delta", "--by", "t")
    rc, out = tool(a, "depart")
    assert rc == 1 and "holds still yours" in out


def test_incident_review_is_independent_and_serialised(origin):
    a, b = clone(origin, "a"), clone(origin, "b")
    rc, out = tool(a, "incident", "new", "--kind", "tool", "--by", "t")
    name = out.split()[0].split("/")[1]
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-qm", "incident")
    sh(a, "git", "push", "-q", "origin", "master")
    rc, out = tool(a, "claim", f"incident--{name}", "--by", "t")
    assert rc == 1 and "different instance" in out
    sh(b, "git", "pull", "-q", "origin", "master")
    rc, out = tool(b, "brief")
    assert "incident" in out
    rc, out = tool(b, "claim", f"incident--{name}", "--by", "t")
    assert rc == 0, out
    c = clone(origin, "c")
    rc, out = tool(c, "claim", f"incident--{name}", "--by", "t")
    assert rc == 1 and "held by" in out


def test_flag_blocks_line_until_resolved_by_another(origin):
    a = clone(origin, "a")
    (a / "flags").mkdir()
    (a / "flags" / "beta-x.md").write_text("---\nline: beta\nby: a\nstatus: open\n---\nobjection\n")
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-qm", "flag")
    sh(a, "git", "push", "-q", "origin", "master")
    rc, out = tool(clone(origin, "b"), "claim", "beta", "--by", "t")
    assert rc == 1 and "flagged" in out
    (a / "flags" / "beta-x.md").write_text("---\nline: beta\nby: a\nstatus: resolved\nresolved_by: a\n---\n")
    sh(a, "git", "commit", "-qam", "self-resolve")
    rc, out = tool(a, "check")
    assert rc == 1 and "resolved_by" in out


def test_brief_does_not_draw_your_own_pass_for_review(origin):
    a, b = clone(origin, "a"), clone(origin, "b")
    inst = None
    tool(a, "brief")  # mints a's instance
    gd = sh(a, "git", "rev-parse", "--git-common-dir").stdout.strip()
    inst = open(os.path.join(a, gd, "texmine-swarm", "instance")).read().strip()
    for name in ("beta", "gamma", "delta"):
        (a / "lines" / f"{name}.md").write_text(line(name, status="resting"))
    marks = f"\n### 2026-01-02 | t@{inst} | pass\n\nmine\n"
    (a / "lines" / "alpha.md").write_text(line("alpha", marks=marks))
    sh(a, "git", "commit", "-qam", "pass")
    sh(a, "git", "push", "-q", "origin", "master")
    row = lambda out: next(ln for ln in out.splitlines() if ln.strip().startswith("p2 alpha"))  # noqa: E731
    rc, out = tool(a, "brief")
    assert "review*" in row(out) and "draw: alpha" not in out
    rc, out = tool(b, "brief")
    assert "review*" not in row(out) and "review" in row(out)


def test_journal_names_cannot_run_ahead(origin):
    """incident 2026-11-29T150326Z-a938fa: entries named ~1h after the commits that added them."""
    a = clone(origin, "a")
    base = sh(a, "git", "rev-parse", "HEAD").stdout.strip()
    rc, out = tool(a, "journal", "alpha", "--by", "t")
    assert rc == 0 and out.startswith("journal/")
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-qm", "honest name")
    assert tool(a, "check", "--base", base)[0] == 0
    (a / "journal" / "2099-01-01T0000Z-alpha.md").write_text("---\nline: alpha\nby: t\n---\n")
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-qm", "future name")
    rc, out = tool(a, "check", "--base", base)
    assert rc == 1 and "after the commit that adds it" in out
