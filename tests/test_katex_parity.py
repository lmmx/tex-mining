"""Rendering-safety evidence: \\htmlData wrappers must be pixel-invisible in KaTeX.

Settles lines/katex-verify.md. Needs Node + js/node_modules/katex + Playwright's Chromium;
skipped otherwise (e.g. in CI without browsers).
"""

import re
import shutil
import subprocess

import pytest

from texmine.verify import _node, js_dir


def _can_run() -> bool:
    d = js_dir()
    if not shutil.which("node") or not d:
        return False
    p = subprocess.run(["node", "-e", "require('playwright')"], capture_output=True, cwd=d)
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
    res = {r["id"]: r for r in _node("pixel_parity.mjs", payload)}
    bad = {k: v for k, v in res.items() if not v["same"]}
    assert not bad, bad


# Numbered top-level environments: the leading equation marker is NOT invisible (KaTeX 0.16.22:
# +28.2px, the equation-number column); placed right after \begin{env}{args} it is. Starred
# forms, aligned, matrices and cases are unaffected. Evidence: lines/katex-verify.md review.
NUMBERED = [
    ("equation", r"\begin{equation} u = 1 \end{equation}"),
    ("align", r"\begin{align} u &= 1 \\ v &= 2 \end{align}"),
    ("gather", r"\begin{gather} u = 1 \end{gather}"),
    ("alignat", r"\begin{alignat}{2} u &= 1 &\quad v &= 2 \end{alignat}"),
]
UNAFFECTED = [
    ("equation*", r"\begin{equation*} u = 1 \end{equation*}"),
    ("align*", r"\begin{align*} u &= 1 \\ v &= 2 \end{align*}"),
    ("aligned", r"\begin{aligned} u &= 1 \end{aligned}"),
    ("pmatrix", r"\begin{pmatrix} a & b \end{pmatrix}"),
]
MARK = r"\htmlData{tm-e=s1}{}"


def _parity(pairs):
    res = _node("pixel_parity.mjs", [{"id": i, "a": a, "b": b, "display": True} for i, a, b in pairs])
    return {r["id"]: r for r in res if not r["same"]}


@pytest.mark.skipif(not _can_run(), reason="needs node + katex + playwright chromium")
def test_marker_after_begin_is_invisible_in_every_environment():
    """The placement a fix should use: after \\begin{env} and its mandatory {args}."""
    pairs = []
    for name, tex in NUMBERED + UNAFFECTED:
        head = re.match(r"\\begin\{[^}]*\}(?:\{[^}]*\})?", tex).group(0)
        pairs.append((name, tex, head + MARK + tex[len(head):]))
    assert not _parity(pairs)


@pytest.mark.skipif(not _can_run(), reason="needs node + katex + playwright chromium")
def test_leading_marker_is_invisible_outside_numbered_environments():
    assert not _parity([(n, t, MARK + t) for n, t in UNAFFECTED])


@pytest.mark.skipif(not _can_run(), reason="needs node + katex + playwright chromium")
def test_engine_marker_is_invisible_in_numbered_environments():
    """The engine places the marker after \\begin{env}{args} (render.annotate_tex)."""
    from texmine.render import annotate_tex

    pairs = [(n, t, annotate_tex(t, [], [], "s1", eq_marker=True, glossed_subs=set())[0])
             for n, t in NUMBERED + UNAFFECTED]
    assert not _parity(pairs)


@pytest.mark.skipif(not _can_run(), reason="needs node + katex + playwright chromium")
@pytest.mark.xfail(strict=True, reason="KaTeX 0.16.22 multline: any \\htmlData inside it (marker anywhere, or a "
                   "plain symbol wrap) changes the layout width (352px -> 536px); no placement found yet")
def test_wrappers_are_invisible_in_multline():
    t = r"\begin{multline} a + b \\ = c \end{multline}"
    pairs = [("marker", t, annotate_tex_marker(t)), ("symbol", t, t.replace(" a ", r" \htmlData{tm-o=o1}{a} "))]
    assert not _parity(pairs)


def annotate_tex_marker(t: str) -> str:
    from texmine.render import annotate_tex

    return annotate_tex(t, [], [], "s1", eq_marker=True, glossed_subs=set())[0]
