"""Idempotent marginalia and inline block aside renderer for Skill 2 (`tex-marginalia`).

Supported styles:
- `tufte-html`: Tufte-CSS right-margin sidenote with mobile checkbox toggle
- `aside-block`: Collapsible/styled `<aside>` / `<details>` inline block
- `markdown-admonition`: Portable GitHub-style `> [!NOTE]` / `> [!TIP]` callout
"""

from __future__ import annotations

import html
import re
from typing import Any

from tex_mining.schemas import DocumentCatalog

_ASIDE_MARKER_RE = re.compile(
    r"\n?<!--\s*tex-mining:begin\s+kind=aside\b[^>]*-->.*?<!--\s*tex-mining:end\s*-->\n?",
    re.DOTALL,
)

_ADMONITION_MAP = {
    "intuition": "TIP",
    "formal-unpack": "NOTE",
    "recall": "NOTE",
    "bridge": "IMPORTANT",
    "historical": "NOTE",
    "caveat": "WARNING",
}


def strip_rendered_marginalia(text: str) -> str:
    """Remove previously rendered `tex-mining` aside blocks."""
    return _ASIDE_MARKER_RE.sub("\n", text)


def _format_aside(aside: dict[str, Any], *, style: str, index: int) -> str:
    aid = str(aside.get("aside_id", f"aside_{index:03d}"))
    atype = str(aside.get("aside_type", "intuition"))
    title = str(aside.get("title", "")).strip() or atype.replace("-", " ").title()
    body = str(aside.get("body", "")).strip()

    if style == "markdown-admonition":
        admon = _ADMONITION_MAP.get(atype, "NOTE")
        body_lines = [f"> {line}" if line.strip() else ">" for line in body.splitlines()]
        inner = "\n".join([f"> [!{admon}] {title}", *body_lines])
    elif style == "tufte-html":
        safe_id = html.escape(f"sn-{aid}", quote=True)
        safe_type = html.escape(atype, quote=True)
        safe_title = html.escape(title)
        safe_body = html.escape(body)
        inner = (
            f'<span class="tex-margin-wrap tex-aside--{safe_type}">'
            f'<label for="{safe_id}" class="tex-margin-toggle" '
            f'aria-label="Toggle marginal note: {html.escape(title, quote=True)}">&#8853;</label>'
            f'<input type="checkbox" id="{safe_id}" class="tex-margin-toggle-input" />'
            f'<span class="tex-sidenote"><strong>{safe_title}:</strong> {safe_body}</span>'
            f"</span>"
        )
    else:  # aside-block (default)
        safe_type = html.escape(atype, quote=True)
        safe_title = html.escape(title)
        safe_body = html.escape(body)
        placement = str(aside.get("placement", "collapsible"))
        if placement == "collapsible":
            inner = (
                f'<details class="tex-aside tex-aside--{safe_type}">\n'
                f"  <summary><strong>{safe_title}</strong> <span class=\"tex-aside__tag\">{safe_type}</span></summary>\n"
                f"  <p>{safe_body}</p>\n"
                f"</details>"
            )
        else:
            inner = (
                f'<aside class="tex-aside tex-aside--{safe_type}">\n'
                f'  <p class="tex-aside__title"><strong>{safe_title}</strong> <span class="tex-aside__tag">{safe_type}</span></p>\n'
                f"  <p>{safe_body}</p>\n"
                f"</aside>"
            )

    return f"\n<!-- tex-mining:begin kind=aside id={aid} -->\n{inner}\n<!-- tex-mining:end -->\n"


def render_marginalia(
    source_text: str,
    catalog: DocumentCatalog,
    annotations: list[dict[str, Any]],
    *,
    style: str = "aside-block",
) -> str:
    """Inject contextual marginalia / block asides after their anchored paragraphs.

    Idempotent when re-run against a document whose catalog matches `source_text`.
    """
    para_by_id = {p.para_id: p for p in catalog.paragraphs}
    asides = [r for r in annotations if r.get("kind") == "aside" and r.get("para_id") in para_by_id]
    if not asides:
        return source_text

    # Sort by paragraph end position descending so splices preserve offsets
    anchored = sorted(
        enumerate(asides, start=1),
        key=lambda item: para_by_id[item[1]["para_id"]].end,
        reverse=True,
    )
    out = source_text
    for idx, aside in anchored:
        para = para_by_id[aside["para_id"]]
        block = _format_aside(aside, style=style, index=idx)
        out = out[: para.end] + block + out[para.end :]
    return out
