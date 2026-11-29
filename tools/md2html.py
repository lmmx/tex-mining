#!/usr/bin/env python3
"""Minimal Markdown → standalone HTML for demos (stdlib only; not a general converter).

Handles: front-matter title, ATX headings, paragraphs, *em*/**strong**, `code`, $…$ / $$…$$
math (left for KaTeX auto-render, configured to trust only \\htmlData), and passes raw HTML
blocks (texmine's data block) through untouched.

    python3 tools/md2html.py post.annotated.md -o demo.html [--katex-base URL]
"""

from __future__ import annotations

import argparse
import html
import re

KATEX = "https://cdn.jsdelivr.net/npm/katex@0.16.22/dist"


def inline(s: str) -> str:
    parts = re.split(r"(\$\$.*?\$\$|\$[^$]+?\$)", s, flags=re.S)
    out = []
    for i, p in enumerate(parts):
        if i % 2:
            out.append(html.escape(p, quote=False))  # math: escaped, left for auto-render
            continue
        p = html.escape(p, quote=False)
        p = re.sub(r"`([^`]+)`", r"<code>\1</code>", p)
        p = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", p)
        p = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", p)
        out.append(p)
    return "".join(out)


def convert(md: str, katex_base: str = KATEX) -> str:
    title = ""
    m = re.match(r"---\n(.*?)\n---\n", md, re.S)
    if m:
        t = re.search(r"^title:\s*(.+)$", m.group(1), re.M)
        title = t.group(1).strip() if t else ""
        md = md[m.end():]
    raw_block = ""
    if "<!-- texmine:begin -->" in md:
        md, raw_block = md.split("<!-- texmine:begin -->", 1)
        raw_block = "<!-- texmine:begin -->" + raw_block
    body = [f"<h1>{html.escape(title)}</h1>"] if title else []
    for block in re.split(r"\n\s*\n", md.strip()):
        b = block.strip()
        h = re.match(r"(#{1,6})\s+(.*)", b)
        if h:
            n = len(h.group(1)) + (1 if title else 0)
            body.append(f"<h{min(n, 6)}>{inline(h.group(2))}</h{min(n, 6)}>")
        elif b.startswith("$$"):
            body.append(f'<div class="display">{html.escape(b, quote=False)}</div>')
        elif b.startswith("<"):
            body.append(b)
        else:
            body.append(f"<p>{inline(b)}</p>")
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title or 'texmine demo')}</title>
<link rel="stylesheet" href="{katex_base}/katex.min.css">
<style>
:root {{ --bg:#fbf9f4; --fg:#1f1d1a; --muted:#6b6459; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#1b1a18; --fg:#ece6dc; --muted:#a89f92; }} }}
:root[data-theme="dark"] {{ --bg:#1b1a18; --fg:#ece6dc; --muted:#a89f92; }}
body {{ background:var(--bg); color:var(--fg); font:18px/1.6 Georgia, "Iowan Old Style", serif; margin:0; }}
article {{ max-width:40rem; margin:0 auto; padding:2rem 16px 4rem; }}
h1 {{ font-size:1.7rem; line-height:1.25; }} h2 {{ font-size:1.2rem; margin-top:2.2rem; }}
.katex-display {{ overflow-x:auto; overflow-y:hidden; padding:0.2rem 0; }}
.hint {{ color:var(--muted); font-size:0.85rem; border-top:1px solid rgba(127,127,127,.25); padding-top:0.6rem; }}
</style></head>
<body><article>
<p class="hint">Hover, tap or focus any symbol or equation. With an equation focused, use ← → to step through its symbols and ↑ ↓ to change level.</p>
{chr(10).join(body)}
</article>
<script src="{katex_base}/katex.min.js"></script>
<script src="{katex_base}/contrib/auto-render.min.js"></script>
<script>
renderMathInElement(document.body, {{
  delimiters: [{{left: "$$", right: "$$", display: true}}, {{left: "$", right: "$", display: false}}],
  trust: (c) => c.command === "\\\\htmlData", strict: "ignore", throwOnError: false
}});
</script>
{raw_block}
</body></html>
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("md")
    ap.add_argument("-o", "--output", required=True)
    ap.add_argument("--katex-base", default=KATEX)
    a = ap.parse_args()
    with open(a.md, encoding="utf-8") as fh:
        md = fh.read()
    with open(a.output, "w", encoding="utf-8") as fh:
        fh.write(convert(md, a.katex_base))


if __name__ == "__main__":
    main()
