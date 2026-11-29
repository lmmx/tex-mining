"""Rendering-safety evidence: \\htmlData wrappers must be pixel-invisible in KaTeX.

Settles lines/katex-verify.md. Needs Node + js/node_modules/katex + Playwright's Chromium;
skipped otherwise (e.g. in CI without browsers).
"""

import json
import os
import shutil
import subprocess

import pytest

JS = os.path.join(os.path.dirname(__file__), "..", "js")


def _can_run() -> bool:
    if not shutil.which("node") or not os.path.isdir(os.path.join(JS, "node_modules", "katex")):
        return False
    p = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, cwd=JS)
    return p.returncode == 0


CASES = [
    # (id, original, annotated, display)
    ("sum-limits-rel", r"\sum_{i=1}^{n} x_i = y", r"\htmlData{tm-o=o1}{\sum_{i=1}^{n}} x_i \htmlData{tm-o=o2}{=} y", True),
    ("unary-binary-rel", r"a - b \le -c", r"a \htmlData{tm-o=o1}{-} b \htmlData{tm-o=o2}{\le} \htmlData{tm-o=o3}{-}c", False),
    ("lim-display", r"\lim_{n\to\infty} f_n", r"\htmlData{tm-o=o1}{\lim_{n\to\infty}} f_n", True),
    ("set-ops", r"x \in A \cup B", r"x \htmlData{tm-o=o1}{\in} A \htmlData{tm-o=o2}{\cup} B", False),
    ("integral", r"\int_0^1 f\,dx", r"\htmlData{tm-o=o1}{\int_0^1} f\,dx", True),
    ("scripts-stack", r"x_i^2 + p^{(t)}_{uv}", r"\htmlData{tm-o=o1}{x_i^2} + \htmlData{tm-o=o2}{p^{(t)}_{uv}}", False),
    ("eq-marker-unary", r"-x \tag{1}", r"\htmlData{tm-e=s1}{}-x \tag{1}", True),
    ("braced-bare-arg", r"\frac ab", r"\frac {\htmlData{tm-o=o1,tm-b=1}{a}}{\htmlData{tm-o=o2,tm-b=1}{b}}", True),
    ("nested-sub", r"\frac{1}{d(u)}", r"\frac{1}{\htmlData{tm-x=x1}{\htmlData{tm-o=o1}{d}(u)}}", True),
]


@pytest.mark.skipif(not _can_run(), reason="needs node + katex + playwright chromium")
def test_wrappers_are_pixel_invisible():
    payload = [{"id": i, "a": a, "b": b, "display": d} for i, a, b, d in CASES]
    p = subprocess.run(["node", os.path.join(JS, "pixel_parity.mjs")], input=json.dumps(payload),
                       text=True, capture_output=True, cwd=JS, timeout=300)
    assert p.returncode == 0, p.stderr
    res = {r["id"]: r for r in json.loads(p.stdout)}
    bad = {k: v for k, v in res.items() if not v["same"]}
    assert not bad, bad
