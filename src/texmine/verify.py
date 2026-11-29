"""Check an annotated document against its source (needs Node + ``js/node_modules/katex``).

1. The annotated document must contain the *same* math spans, in the same order (the
   rewrite must not create, destroy or merge spans).
2. Stripping annotations from it must give back the source byte for byte.
3. Every annotated span must render in KaTeX (trust limited to ``\\htmlData``).
4. ``--pixels``: original and annotated spans must be pixel-identical in Chromium.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess

from .document import load
from .render import strip_annotations

PKG_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "js")
REPO_JS = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "js")
CACHE_JS = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "texmine", "js")


def js_dir() -> str | None:
    """Where ``node_modules/katex`` lives: $TEXMINE_JS_DIR, the repo's js/, or the user cache."""
    for d in (os.environ.get("TEXMINE_JS_DIR"), REPO_JS, CACHE_JS):
        if d and os.path.isdir(os.path.join(d, "node_modules", "katex")):
            return d
    return None


def setup_js() -> str:
    """Install the pinned KaTeX into the user cache (what an installed texmine uses)."""
    npm = shutil.which("npm")
    if not npm:
        raise RuntimeError("npm is required for setup-js (install Node.js ≥ 18)")
    os.makedirs(CACHE_JS, exist_ok=True)
    shutil.copy(os.path.join(PKG_JS, "package.json"), os.path.join(CACHE_JS, "package.json"))
    p = subprocess.run([npm, "install", "--no-audit", "--no-fund", "--silent"], cwd=CACHE_JS, text=True,
                       capture_output=True)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[:1000])
    return CACHE_JS


def _node(script: str, payload: list) -> list:
    node = shutil.which("node")
    d = js_dir()
    if not node or not d:
        raise RuntimeError("Node and KaTeX are required: run `texmine setup-js` (or `cd js && npm install` in a checkout)")
    # the scripts ship in the package; Node resolves `katex` from NODE_PATH
    env = {**os.environ, "TEXMINE_JS_BASE": d,
           "NODE_PATH": os.pathsep.join(x for x in (os.path.join(d, "node_modules"), os.environ.get("NODE_PATH")) if x)}
    p = subprocess.run([node, os.path.join(PKG_JS, script)], input=json.dumps(payload), text=True,
                       capture_output=True, cwd=d, timeout=600, env=env)
    if p.returncode:
        raise RuntimeError(p.stderr.strip()[:2000])
    return json.loads(p.stdout)


def verify(doc_path: str, wd: str, annotated: str | None = None, pixels: bool = False) -> int:
    annotated = annotated or re.sub(r"(\.\w+)$", r".annotated\1", doc_path)
    with open(doc_path, encoding="utf-8") as fh:
        src = fh.read()
    with open(annotated, encoding="utf-8") as fh:
        ann = fh.read()
    fails = 0
    back = strip_annotations(ann)
    if back.rstrip("\n") != src.rstrip("\n"):
        fails += 1
        i = next((k for k, (x, y) in enumerate(zip(back, src, strict=False)) if x != y), min(len(back), len(src)))
        print(f"FAIL round-trip: stripped output differs from source at offset {i}: {back[i:i + 60]!r} vs {src[i:i + 60]!r}")
    else:
        print("ok   round-trip: stripping annotations restores the source exactly")
    body = ann.split("<!-- texmine:begin -->")[0]
    d0, d1 = load(doc_path, src), load(annotated, body)
    if len(d0.spans) != len(d1.spans):
        fails += 1
        print(f"FAIL span count changed: {len(d0.spans)} → {len(d1.spans)}")
    else:
        print(f"ok   span structure preserved ({len(d0.spans)} spans)")
    pairs = [(a, b) for a, b in zip(d0.spans, d1.spans, strict=False) if a.tex != b.tex]
    # a span whose *original* KaTeX cannot render is the source's problem, not the rewrite's:
    # report it, and leave it out of the render and pixel checks (both sides would be error text)
    orig = _node("katex_check.mjs", [{"id": a.id, "tex": a.tex, "display": a.kind == "display"} for a, _ in pairs])
    broken = {r["id"] for r in orig if not r["ok"]}
    for r in orig:
        if not r["ok"]:
            print(f"note source [{r['id']}] does not render in KaTeX either (skipped): {r['error'][:160]}")
    pairs = [(a, b) for a, b in pairs if a.id not in broken]
    res = _node("katex_check.mjs", [{"id": b.id, "tex": b.tex, "display": b.kind == "display"} for _, b in pairs])
    bad = [r for r in res if not r["ok"]]
    fails += len(bad)
    for r in bad:
        print(f"FAIL KaTeX [{r['id']}]: {r['error'][:200]}")
    print(f"{'ok  ' if not bad else 'FAIL'} KaTeX renders {len(res) - len(bad)}/{len(res)} annotated spans")
    if pixels and pairs:
        pr = _node("pixel_parity.mjs", [{"id": a.id, "a": a.tex, "b": b.tex, "display": a.kind == "display"} for a, b in pairs])
        diff = [r for r in pr if not r["same"]]
        fails += len(diff)
        for r in diff:
            print(f"FAIL pixels [{r['id']}]: {r['a']} vs {r['b']} {r['diff']}")
        print(f"{'ok  ' if not diff else 'FAIL'} pixel parity {len(pr) - len(diff)}/{len(pr)}")
    return 1 if fails else 0
