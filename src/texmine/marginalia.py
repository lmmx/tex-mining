"""Insertion-only marginalia and inline block aside renderer for ``texmine``.

Supports three styles:
- ``aside-block``: collapsible ``<details class="tm-aside">`` or ``<aside>`` block
- ``tufte-html``: Tufte-style right-margin ``.tm-side`` with mobile checkbox toggle
- ``markdown-admonition``: portable ``> [!NOTE]`` / ``> [!TIP]`` / ``> [!WARNING]`` callout

Every injection is fenced with ``<!-- texmine:aside:begin ... -->`` /
``<!-- texmine:aside:end -->`` so ``strip_marginalia()`` recovers the original
source byte for byte.
"""

from __future__ import annotations

import html
import re
from typing import Any

from .document import Document

_ASIDE_RE = re.compile(
    r"\n<!-- texmine:aside:begin\b[^>]*-->.*?<!-- texmine:aside:end -->\n",
    re.S,
)

_ADMONITION = {
    "intuition": "TIP",
    "formal-unpack": "NOTE",
    "recall": "NOTE",
    "bridge": "IMPORTANT",
    "historical": "NOTE",
    "caveat": "WARNING",
}


def strip_marginalia(text: str) -> str:
    """Exact inverse of :func:`render_marginalia`."""
    return _ASIDE_RE.sub("", text)


def _format_aside(aside: dict[str, Any], *, style: str, idx: int) -> str:
    aid = str(aside.get("id") or aside.get("aside_id") or f"a{idx:03d}")
    atype = str(aside.get("type") or aside.get("aside_type") or "intuition")
    title = str(aside.get("title") or atype.replace("-", " ").title()).strip()
    body = str(aside.get("body") or "").strip()

    if style == "markdown-admonition":
        tag = _ADMONITION.get(atype, "NOTE")
        lines = [f"> {ln}" if ln.strip() else ">" for ln in body.splitlines()]
        inner = "\n".join([f"> [!{tag}] {title}", *lines])
    elif style == "tufte-html":
        sid = html.escape(f"tm-sn-{aid}", quote=True)
        inner = (
            f'<span class="tm-margin-wrap tm-aside--{html.escape(atype, quote=True)}">'
            f'<label for="{sid}" class="tm-margin-toggle" '
            f'aria-label="Toggle marginal note: {html.escape(title, quote=True)}">&#8853;</label>'
            f'<input type="checkbox" id="{sid}" class="tm-margin-toggle-input" />'
            f'<span class="tm-side"><strong>{html.escape(title)}:</strong> {html.escape(body)}</span>'
            f"</span>"
        )
    else:
        placement = str(aside.get("placement") or "collapsible")
        st = html.escape(atype, quote=True)
        if placement == "inline":
            inner = (
                f'<aside class="tm-aside tm-aside--{st}">\n'
                f'  <p><strong>{html.escape(title)}</strong> <span class="tm-aside__tag">{st}</span></p>\n'
                f"  <p>{html.escape(body)}</p>\n"
                f"</aside>"
            )
        else:
            inner = (
                f'<details class="tm-aside tm-aside--{st}">\n'
                f'  <summary><strong>{html.escape(title)}</strong> <span class="tm-aside__tag">{st}</span></summary>\n'
                f"  <p>{html.escape(body)}</p>\n"
                f"</details>"
            )
    return f"\n<!-- texmine:aside:begin id={aid} -->\n{inner}\n<!-- texmine:aside:end -->\n"


def render_marginalia(
    doc: Document,
    asides: list[dict[str, Any]],
    *,
    style: str = "aside-block",
) -> str:
    """Inject contextual asides after their anchored block indices (insertion-only)."""
    valid: list[tuple[int, int, dict[str, Any]]] = []
    for idx, a in enumerate(asides, start=1):
        b = a.get("block")
        if isinstance(b, int) and 0 <= b < len(doc.blocks):
            valid.append((doc.blocks[b][1], idx, a))
    if not valid:
        return doc.source

    out = doc.source
    for end_pos, idx, aside in sorted(valid, key=lambda t: (t[0], t[1]), reverse=True):
        out = out[:end_pos] + _format_aside(aside, style=style, idx=idx) + out[end_pos:]
    return out
