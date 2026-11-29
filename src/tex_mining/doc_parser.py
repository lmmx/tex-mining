"""Deterministic document parser for Markdown, HTML, and LaTeX.

Extracts:
- Section hierarchy (headings with exact spans and heading paths)
- Paragraph blocks (with word counts and exact spans)
- TeX/KaTeX math spans (with exact outer and inner offsets, display flag, delimiter)
- Macro definitions (\\newcommand, \\renewcommand, \\DeclareMathOperator, \\def)

Carefully avoids false positives inside frontmatter, fenced/inline code,
HTML <pre>/<code>/<script>/<style>, currency dollar signs, escaped dollars,
and previously rendered <!-- tex-mining:begin ... --> blocks.
"""

from __future__ import annotations

import bisect
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

from tex_mining.schemas import MathSpan, ParagraphInfo, SectionInfo

_MARKER_BLOCK_RE = re.compile(
    r"<!--\s*tex-mining:begin\b[^>]*-->.*?<!--\s*tex-mining:end\s*-->",
    re.DOTALL,
)

_HTML_SKIP_TAG_RE = re.compile(
    r"<(pre|code|script|style|textarea)\b[^>]*>.*?</\1\s*>",
    re.IGNORECASE | re.DOTALL,
)

_LATEX_MATH_ENVS = frozenset(
    {
        "equation",
        "equation*",
        "align",
        "align*",
        "gather",
        "gather*",
        "multline",
        "multline*",
        "flalign",
        "flalign*",
        "eqnarray",
        "eqnarray*",
        "alignat",
        "alignat*",
        "displaymath",
    }
)


@dataclass
class ParsedDocument:
    """Raw deterministic parse result before TeX AST / symbol mining."""

    source_path: str
    source_format: str
    text: str
    macros: dict[str, str]
    sections: list[SectionInfo]
    paragraphs: list[ParagraphInfo]
    math_spans: list[MathSpan]
    ignored_ranges: list[tuple[int, int]]


class _LineIndex:
    """Fast 1-indexed line lookup from character offsets."""

    def __init__(self, text: str) -> None:
        self._starts = [0]
        idx = text.find("\n")
        while idx != -1:
            self._starts.append(idx + 1)
            idx = text.find("\n", idx + 1)

    def line_of(self, pos: int) -> int:
        return bisect.bisect_right(self._starts, max(0, pos))


def detect_format(path: Path | str, text: str | None = None) -> str:
    """Detect document format from extension with content fallback."""
    suffix = Path(path).suffix.lower()
    if suffix in {".md", ".markdown", ".mdx", ".qmd", ".rmd"}:
        return "markdown"
    if suffix in {".html", ".htm", ".xhtml"}:
        return "html"
    if suffix in {".tex", ".ltx", ".sty"}:
        return "latex"
    if text:
        head = text.lstrip()[:500]
        if head.startswith("<!DOCTYPE html") or head.startswith("<html") or "<body" in head:
            return "html"
        if "\\documentclass" in head or "\\begin{document}" in text[:2000]:
            return "latex"
    return "markdown"


def _is_escaped(text: str, pos: int) -> bool:
    """Return True if text[pos] is preceded by an odd number of backslashes."""
    backslashes = 0
    i = pos - 1
    while i >= 0 and text[i] == "\\":
        backslashes += 1
        i -= 1
    return (backslashes % 2) == 1


def _merge_ranges(ranges: list[tuple[int, int]]) -> list[tuple[int, int]]:
    if not ranges:
        return []
    sorted_r = sorted(ranges)
    merged: list[tuple[int, int]] = [sorted_r[0]]
    for start, end in sorted_r[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _in_ranges(pos: int, ranges: list[tuple[int, int]]) -> int | None:
    """If pos falls inside a range [start, end), return end; otherwise None."""
    lo, hi = 0, len(ranges) - 1
    while lo <= hi:
        mid = (lo + hi) // 2
        s, e = ranges[mid]
        if pos < s:
            hi = mid - 1
        elif pos >= e:
            lo = mid + 1
        else:
            return e
    return None


def _overlaps_ranges(start: int, end: int, ranges: list[tuple[int, int]]) -> bool:
    for rs, re_ in ranges:
        if rs >= end:
            break
        if re_ > start:
            return True
    return False


def _read_balanced_braces(text: str, start: int) -> tuple[str, int] | None:
    """Read a balanced {...} group starting at text[start] == '{'."""
    if start >= len(text) or text[start] != "{":
        return None
    depth = 0
    i = start
    while i < len(text):
        ch = text[i]
        if ch == "{" and not _is_escaped(text, i):
            depth += 1
        elif ch == "}" and not _is_escaped(text, i):
            depth -= 1
            if depth == 0:
                return text[start + 1 : i], i + 1
        i += 1
    return None


def extract_macros(text: str, ignored_ranges: list[tuple[int, int]] | None = None) -> dict[str, str]:
    """Deterministically extract \\newcommand, \\renewcommand, \\DeclareMathOperator, and \\def."""
    macros: dict[str, str] = {}
    ignored = ignored_ranges or []
    pattern = re.compile(
        r"\\(?:re)?newcommand\*?|\\DeclareMathOperator\*?|\\def(?![A-Za-z])"
    )
    for m in pattern.finditer(text):
        if _in_ranges(m.start(), ignored) is not None:
            continue
        cmd = m.group(0)
        pos = m.end()
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if cmd.startswith("\\def"):
            name_m = re.match(r"(\\[A-Za-z]+)", text[pos:])
            if not name_m:
                continue
            name = name_m.group(1)
            pos += len(name)
            # Skip optional parameter pattern up to '{'
            brace_idx = text.find("{", pos, pos + 40)
            if brace_idx == -1:
                continue
            body_res = _read_balanced_braces(text, brace_idx)
            if body_res:
                macros[name] = body_res[0].strip()
        elif cmd.startswith("\\DeclareMathOperator"):
            name_res = _read_balanced_braces(text, pos)
            if not name_res:
                continue
            name, pos = name_res
            while pos < len(text) and text[pos].isspace():
                pos += 1
            body_res = _read_balanced_braces(text, pos)
            if body_res:
                macros[name.strip()] = f"\\operatorname{{{body_res[0].strip()}}}"
        else:
            # \newcommand{\foo}[n][default]{body} or \newcommand\foo{body}
            if pos < len(text) and text[pos] == "{":
                name_res = _read_balanced_braces(text, pos)
                if not name_res:
                    continue
                name, pos = name_res
            else:
                name_m = re.match(r"(\\[A-Za-z]+)", text[pos:])
                if not name_m:
                    continue
                name = name_m.group(1)
                pos += len(name)
            # Skip optional [n] and [default]
            for _ in range(2):
                while pos < len(text) and text[pos].isspace():
                    pos += 1
                if pos < len(text) and text[pos] == "[":
                    close_b = text.find("]", pos + 1)
                    if close_b != -1:
                        pos = close_b + 1
            while pos < len(text) and text[pos].isspace():
                pos += 1
            body_res = _read_balanced_braces(text, pos)
            if body_res:
                macros[name.strip()] = body_res[0].strip()
    return macros


def _slugify(title: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
    return slug[:40] or "section"


def _find_markdown_ignored_ranges(text: str) -> list[tuple[int, int]]:
    """Find frontmatter, fenced code blocks, inline code, HTML skip tags, and marker blocks."""
    ranges: list[tuple[int, int]] = []

    # 1. YAML / TOML frontmatter at start of document
    fm_match = re.match(r"\A(---|\+\+\+)[ \t]*\r?\n.*?\r?\n\1[ \t]*(?:\r?\n|\Z)", text, re.DOTALL)
    if fm_match:
        ranges.append((fm_match.start(), fm_match.end()))

    # 2. Previously injected tex-mining blocks
    for m in _MARKER_BLOCK_RE.finditer(text):
        ranges.append((m.start(), m.end()))

    # 3. Fenced code blocks (line-by-line scan respecting fence char & length)
    pos = 0
    in_fence = False
    fence_char = ""
    fence_len = 0
    fence_start = 0
    for line in text.splitlines(keepends=True):
        line_start = pos
        line_end = pos + len(line)
        pos = line_end
        if not in_fence:
            fm = re.match(r"^[ ]{0,3}(`{3,}|~{3,})", line)
            if fm:
                in_fence = True
                fence_char = fm.group(1)[0]
                fence_len = len(fm.group(1))
                fence_start = line_start
        else:
            close_pat = rf"^[ ]{{0,3}}{re.escape(fence_char)}{{{fence_len},}}[ \t]*\r?\n?$"
            if re.match(close_pat, line):
                ranges.append((fence_start, line_end))
                in_fence = False
    if in_fence:
        ranges.append((fence_start, len(text)))

    merged_blocks = _merge_ranges(ranges)

    # 4. HTML <pre>, <code>, <script>, <style>, <textarea> outside fenced blocks
    for m in _HTML_SKIP_TAG_RE.finditer(text):
        if not _overlaps_ranges(m.start(), m.end(), merged_blocks):
            ranges.append((m.start(), m.end()))

    merged_blocks = _merge_ranges(ranges)

    # 5. Inline code spans (`...`, ``...``, etc.) outside already-ignored blocks
    i = 0
    n = len(text)
    while i < n:
        skip_to = _in_ranges(i, merged_blocks)
        if skip_to is not None:
            i = skip_to
            continue
        if text[i] == "`" and not _is_escaped(text, i):
            tick_end = i
            while tick_end < n and text[tick_end] == "`":
                tick_end += 1
            tick_len = tick_end - i
            # Find matching closing backtick run of exact length (not crossing blank line)
            search_pos = tick_end
            found = -1
            while search_pos < n:
                nxt = text.find("`" * tick_len, search_pos)
                if nxt == -1:
                    break
                # Ensure exact tick run length
                before_ok = nxt == 0 or text[nxt - 1] != "`"
                after_pos = nxt + tick_len
                after_ok = after_pos >= n or text[after_pos] != "`"
                if before_ok and after_ok:
                    if "\n\n" not in text[tick_end:nxt]:
                        found = after_pos
                    break
                search_pos = nxt + 1
            if found != -1:
                ranges.append((i, found))
                i = found
                continue
            i = tick_end
            continue
        i += 1

    return _merge_ranges(ranges)


def _scan_delimiters(
    text: str,
    ignored_ranges: list[tuple[int, int]],
    *,
    allow_latex_envs: bool = False,
) -> list[tuple[int, int, int, int, str, bool]]:
    """Scan text for math spans outside ignored_ranges.

    Returns list of (start, end, inner_start, inner_end, delimiter, display).
    """
    spans: list[tuple[int, int, int, int, str, bool]] = []
    n = len(text)
    i = 0

    while i < n:
        skip_to = _in_ranges(i, ignored_ranges)
        if skip_to is not None:
            i = skip_to
            continue

        # Optional LaTeX \begin{env}...\end{env}
        if allow_latex_envs and text.startswith("\\begin{", i) and not _is_escaped(text, i):
            close_brace = text.find("}", i + 7)
            if close_brace != -1:
                env_name = text[i + 7 : close_brace].strip()
                if env_name in _LATEX_MATH_ENVS:
                    end_tag = f"\\end{{{env_name}}}"
                    end_pos = text.find(end_tag, close_brace + 1)
                    if end_pos != -1:
                        full_end = end_pos + len(end_tag)
                        spans.append(
                            (i, full_end, i, full_end, f"env:{env_name}", True)
                        )
                        i = full_end
                        continue

        # \[ ... \] display math
        if text.startswith("\\[", i) and not _is_escaped(text, i):
            j = i + 2
            while j < n - 1:
                if text[j] == "\\" and text[j + 1] == "]" and not _is_escaped(text, j):
                    spans.append((i, j + 2, i + 2, j, "\\[", True))
                    i = j + 2
                    break
                j += 1
            else:
                i += 2
            continue

        # \( ... \) inline math
        if text.startswith("\\(", i) and not _is_escaped(text, i):
            j = i + 2
            while j < n - 1:
                if text[j] == "\\" and text[j + 1] == ")" and not _is_escaped(text, j):
                    spans.append((i, j + 2, i + 2, j, "\\(", False))
                    i = j + 2
                    break
                j += 1
            else:
                i += 2
            continue

        # $$ ... $$ display math
        if text.startswith("$$", i) and not _is_escaped(text, i):
            j = i + 2
            found = -1
            while j < n - 1:
                skip_inner = _in_ranges(j, ignored_ranges)
                if skip_inner is not None:
                    break
                if text[j] == "$" and text[j + 1] == "$" and not _is_escaped(text, j):
                    found = j
                    break
                j += 1
            if found != -1 and found > i + 2:
                spans.append((i, found + 2, i + 2, found, "$$", True))
                i = found + 2
                continue
            i += 2
            continue

        # $ ... $ inline math (Pandoc / KaTeX strict currency-safe rules)
        if text[i] == "$" and not _is_escaped(text, i):
            # Opening '$' cannot be followed by whitespace or '$' or EOF
            if i + 1 >= n or text[i + 1].isspace() or text[i + 1] == "$":
                i += 1
                continue
            j = i + 1
            found = -1
            currency_abort_pos = -1
            while j < n:
                skip_inner = _in_ranges(j, ignored_ranges)
                if skip_inner is not None:
                    break
                # Inline math does not cross blank lines
                if text[j] == "\n" and j + 1 < n and text[j + 1] == "\n":
                    break
                if text[j] == "$" and not _is_escaped(text, j):
                    # Closing '$' followed by a digit indicates currency (e.g. "$5-$10" or "$5 to $10")
                    if j + 1 < n and text[j + 1].isdigit():
                        currency_abort_pos = j + 1
                        while currency_abort_pos < n and (
                            text[currency_abort_pos].isdigit() or text[currency_abort_pos] in ".,"
                        ):
                            currency_abort_pos += 1
                        break
                    # Closing '$' cannot be preceded by whitespace
                    if j > i + 1 and not text[j - 1].isspace():
                        found = j
                        break
                    break
                j += 1
            if found != -1:
                spans.append((i, found + 1, i + 1, found, "$", False))
                i = found + 1
                continue
            if currency_abort_pos != -1:
                i = currency_abort_pos
                continue
            i += 1
            continue

        i += 1

    return spans


def _extract_markdown_sections_and_paragraphs(
    text: str,
    ignored_ranges: list[tuple[int, int]],
    line_index: _LineIndex,
) -> tuple[list[SectionInfo], list[ParagraphInfo]]:
    """Extract ATX heading hierarchy and paragraph blocks from Markdown."""
    raw_headings: list[tuple[int, int, int, str]] = []  # (start, end, level, title)
    pos = 0
    for line in text.splitlines(keepends=True):
        lstart = pos
        lend = pos + len(line)
        pos = lend
        if _in_ranges(lstart, ignored_ranges) is not None:
            continue
        hm = re.match(r"^[ ]{0,3}(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*\r?\n?$", line)
        if hm:
            level = len(hm.group(1))
            title = hm.group(2).strip()
            raw_headings.append((lstart, lend, level, title))

    sections: list[SectionInfo] = []
    # Root synthetic section if content precedes first heading or no headings exist
    if not raw_headings or raw_headings[0][0] > 0:
        first_end = raw_headings[0][0] if raw_headings else len(text)
        sections.append(
            SectionInfo(
                section_id="sec_00_intro",
                title="Document",
                level=0,
                heading_path=["Document"],
                start=0,
                end=first_end,
                line_start=1,
                line_end=line_index.line_of(max(0, first_end - 1)),
            )
        )

    stack: list[tuple[int, str]] = []
    for idx, (hstart, _hend, level, title) in enumerate(raw_headings, start=1):
        while stack and stack[-1][0] >= level:
            stack.pop()
        stack.append((level, title))
        sec_end = raw_headings[idx][0] if idx < len(raw_headings) else len(text)
        sec_id = f"sec_{idx:02d}_{_slugify(title)}"
        sections.append(
            SectionInfo(
                section_id=sec_id,
                title=title,
                level=level,
                heading_path=[t for _, t in stack],
                start=hstart,
                end=sec_end,
                line_start=line_index.line_of(hstart),
                line_end=line_index.line_of(max(hstart, sec_end - 1)),
            )
        )

    def _section_for(offset: int) -> SectionInfo:
        for sec in reversed(sections):
            if sec.start <= offset:
                return sec
        return sections[0]

    # Split into blank-line-separated blocks, skipping ignored ranges & headings
    heading_starts = {h[0] for h in raw_headings}
    paragraphs: list[ParagraphInfo] = []
    lines = text.splitlines(keepends=True)
    pos = 0
    block_start: int | None = None
    block_end: int = 0
    block_chunks: list[str] = []

    def _flush() -> None:
        nonlocal block_start, block_end, block_chunks
        if block_start is None:
            return
        raw_block = "".join(block_chunks).strip()
        if raw_block and not _overlaps_ranges(block_start, block_end, ignored_ranges):
            sec = _section_for(block_start)
            pidx = len(paragraphs)
            words = re.findall(r"[A-Za-z0-9']+", re.sub(r"\$\$?.*?\$\$?", " ", raw_block, flags=re.DOTALL))
            paragraphs.append(
                ParagraphInfo(
                    para_id=f"p_{pidx:04d}",
                    para_index=pidx,
                    section_id=sec.section_id,
                    heading_path=list(sec.heading_path),
                    start=block_start,
                    end=block_end,
                    line_start=line_index.line_of(block_start),
                    line_end=line_index.line_of(max(block_start, block_end - 1)),
                    word_count=len(words),
                    text=raw_block,
                )
            )
        block_start = None
        block_end = 0
        block_chunks = []

    for line in lines:
        lstart = pos
        lend = pos + len(line)
        pos = lend
        in_ign = _in_ranges(lstart, ignored_ranges) is not None
        is_blank = line.strip() == ""
        is_heading = lstart in heading_starts
        if in_ign or is_blank or is_heading:
            _flush()
            continue
        if block_start is None:
            block_start = lstart
        block_end = lend
        block_chunks.append(line)
    _flush()

    return sections, paragraphs


class _HtmlKaTeXExtractor(HTMLParser):
    """Extract rendered KaTeX <annotation encoding='application/x-tex'> and <script type='math/tex'>."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self._text = text
        self._line_starts = [0]
        idx = text.find("\n")
        while idx != -1:
            self._line_starts.append(idx + 1)
            idx = text.find("\n", idx + 1)
        self.katex_spans: list[tuple[int, int, int, int, str, bool]] = []
        self._in_katex_display = 0
        self._katex_outer_stack: list[tuple[str, int, bool]] = []
        self._in_annotation = False
        self._ann_buf: list[str] = []
        self._ann_inner_start = 0
        self._in_math_script = False
        self._script_display = False
        self._script_start = 0
        self._script_inner_start = 0
        self._script_buf: list[str] = []

    def _offset(self) -> int:
        line, col = self.getpos()
        return self._line_starts[line - 1] + col

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        t = tag.lower()
        cls = set(attr_map.get("class", "").split())
        if "katex-display" in cls:
            self._in_katex_display += 1
            self._katex_outer_stack.append((t, self._offset(), True))
        elif "katex" in cls and not self._katex_outer_stack:
            self._katex_outer_stack.append((t, self._offset(), self._in_katex_display > 0))
        if t == "annotation" and attr_map.get("encoding", "").lower() == "application/x-tex":
            self._in_annotation = True
            self._ann_buf = []
            start_tag_text = self.get_starttag_text() or ""
            self._ann_inner_start = self._offset() + len(start_tag_text)
        if t == "script" and attr_map.get("type", "").lower().startswith("math/tex"):
            self._in_math_script = True
            self._script_display = "mode=display" in attr_map.get("type", "").lower()
            self._script_start = self._offset()
            start_tag_text = self.get_starttag_text() or ""
            self._script_inner_start = self._script_start + len(start_tag_text)
            self._script_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_annotation:
            self._ann_buf.append(data)
        if self._in_math_script:
            self._script_buf.append(data)

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "annotation" and self._in_annotation:
            self._in_annotation = False
            inner_end = self._offset()
            outer_start = self._katex_outer_stack[-1][1] if self._katex_outer_stack else self._ann_inner_start
            display = self._katex_outer_stack[-1][2] if self._katex_outer_stack else (self._in_katex_display > 0)
            self.katex_spans.append(
                (outer_start, inner_end + len("</annotation>"), self._ann_inner_start, inner_end, "html:katex", display)
            )
        if t == "script" and self._in_math_script:
            self._in_math_script = False
            inner_end = self._offset()
            full_end = inner_end + len("</script>")
            self.katex_spans.append(
                (
                    self._script_start,
                    full_end,
                    self._script_inner_start,
                    inner_end,
                    "html:math-script",
                    self._script_display,
                )
            )
        if self._katex_outer_stack and self._katex_outer_stack[-1][0] == t:
            _, _, was_display = self._katex_outer_stack.pop()
            if was_display and self._in_katex_display > 0:
                self._in_katex_display -= 1


def _parse_html(text: str, line_index: _LineIndex) -> tuple[list[SectionInfo], list[ParagraphInfo], list[tuple[int, int, int, int, str, bool]], list[tuple[int, int]]]:
    ignored: list[tuple[int, int]] = []
    for m in _MARKER_BLOCK_RE.finditer(text):
        ignored.append((m.start(), m.end()))

    extractor = _HtmlKaTeXExtractor(text)
    extractor.feed(text)
    katex_spans = extractor.katex_spans

    # Ignore <pre>, <code>, <script>, <style>, <textarea>, and already-captured katex spans when scanning raw delimiters
    for m in _HTML_SKIP_TAG_RE.finditer(text):
        ignored.append((m.start(), m.end()))
    for sp in katex_spans:
        ignored.append((sp[0], sp[1]))
    ignored = _merge_ranges(ignored)

    delim_spans = _scan_delimiters(text, ignored, allow_latex_envs=False)
    all_raw = sorted(katex_spans + delim_spans, key=lambda x: x[0])

    # Sections from <h1>..<h6>
    sections: list[SectionInfo] = []
    heading_re = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>", re.IGNORECASE | re.DOTALL)
    raw_headings = [
        (m.start(), m.end(), int(m.group(1)), re.sub(r"<[^>]+>", "", m.group(2)).strip())
        for m in heading_re.finditer(text)
    ]
    if not raw_headings or raw_headings[0][0] > 0:
        first_end = raw_headings[0][0] if raw_headings else len(text)
        sections.append(
            SectionInfo(
                section_id="sec_00_intro",
                title="Document",
                level=0,
                heading_path=["Document"],
                start=0,
                end=first_end,
                line_start=1,
                line_end=line_index.line_of(max(0, first_end - 1)),
            )
        )
    stack: list[tuple[int, str]] = []
    for idx, (hs, _he, lvl, title) in enumerate(raw_headings, start=1):
        while stack and stack[-1][0] >= lvl:
            stack.pop()
        stack.append((lvl, title))
        sec_end = raw_headings[idx][0] if idx < len(raw_headings) else len(text)
        sections.append(
            SectionInfo(
                section_id=f"sec_{idx:02d}_{_slugify(title)}",
                title=title,
                level=lvl,
                heading_path=[t for _, t in stack],
                start=hs,
                end=sec_end,
                line_start=line_index.line_of(hs),
                line_end=line_index.line_of(max(hs, sec_end - 1)),
            )
        )

    def _sec_for(off: int) -> SectionInfo:
        for sec in reversed(sections):
            if sec.start <= off:
                return sec
        return sections[0]

    # Paragraphs from <p>...</p> (fallback to whole document if no <p> tags)
    paragraphs: list[ParagraphInfo] = []
    for m in re.finditer(r"<p\b[^>]*>(.*?)</p\s*>", text, re.IGNORECASE | re.DOTALL):
        plain = re.sub(r"<[^>]+>", " ", m.group(1))
        plain = re.sub(r"\s+", " ", plain).strip()
        if not plain:
            continue
        sec = _sec_for(m.start())
        pidx = len(paragraphs)
        paragraphs.append(
            ParagraphInfo(
                para_id=f"p_{pidx:04d}",
                para_index=pidx,
                section_id=sec.section_id,
                heading_path=list(sec.heading_path),
                start=m.start(),
                end=m.end(),
                line_start=line_index.line_of(m.start()),
                line_end=line_index.line_of(max(m.start(), m.end() - 1)),
                word_count=len(re.findall(r"[A-Za-z0-9']+", plain)),
                text=plain,
            )
        )
    if not paragraphs:
        plain = re.sub(r"<[^>]+>", " ", text)
        plain = re.sub(r"\s+", " ", plain).strip()
        paragraphs.append(
            ParagraphInfo(
                para_id="p_0000",
                para_index=0,
                section_id=sections[0].section_id,
                heading_path=list(sections[0].heading_path),
                start=0,
                end=len(text),
                line_start=1,
                line_end=line_index.line_of(max(0, len(text) - 1)),
                word_count=len(re.findall(r"[A-Za-z0-9']+", plain)),
                text=plain,
            )
        )

    return sections, paragraphs, all_raw, ignored


def _parse_latex(text: str, line_index: _LineIndex) -> tuple[list[SectionInfo], list[ParagraphInfo], list[tuple[int, int, int, int, str, bool]], list[tuple[int, int]]]:
    # Ignore LaTeX comments (% to end of line, skipping \%) and verbatim environments
    ignored: list[tuple[int, int]] = []
    for m in re.finditer(r"\\begin\{(verbatim|lstlisting|minted)\}.*?\\end\{\1\}", text, re.DOTALL):
        ignored.append((m.start(), m.end()))
    pos = 0
    for line in text.splitlines(keepends=True):
        for i, ch in enumerate(line):
            if ch == "%" and not _is_escaped(line, i):
                ignored.append((pos + i, pos + len(line)))
                break
        pos += len(line)
    ignored = _merge_ranges(ignored)

    # Sections from \chapter, \section, \subsection, \subsubsection
    lvl_map = {"chapter": 1, "section": 2, "subsection": 3, "subsubsection": 4}
    sec_re = re.compile(r"\\(chapter|section|subsection|subsubsection)\*?\{([^{}]+)\}")
    raw_headings = [
        (m.start(), m.end(), lvl_map[m.group(1)], m.group(2).strip())
        for m in sec_re.finditer(text)
        if _in_ranges(m.start(), ignored) is None
    ]
    sections: list[SectionInfo] = []
    if not raw_headings or raw_headings[0][0] > 0:
        first_end = raw_headings[0][0] if raw_headings else len(text)
        sections.append(
            SectionInfo(
                section_id="sec_00_intro",
                title="Document",
                level=0,
                heading_path=["Document"],
                start=0,
                end=first_end,
                line_start=1,
                line_end=line_index.line_of(max(0, first_end - 1)),
            )
        )
    stack: list[tuple[int, str]] = []
    for idx, (hs, _he, lvl, title) in enumerate(raw_headings, start=1):
        while stack and stack[-1][0] >= lvl:
            stack.pop()
        stack.append((lvl, title))
        sec_end = raw_headings[idx][0] if idx < len(raw_headings) else len(text)
        sections.append(
            SectionInfo(
                section_id=f"sec_{idx:02d}_{_slugify(title)}",
                title=title,
                level=lvl,
                heading_path=[t for _, t in stack],
                start=hs,
                end=sec_end,
                line_start=line_index.line_of(hs),
                line_end=line_index.line_of(max(hs, sec_end - 1)),
            )
        )

    # Restrict math scanning to body after \begin{document} if present
    body_match = re.search(r"\\begin\{document\}", text)
    if body_match:
        scan_ignored = _merge_ranges(ignored + [(0, body_match.end())])
    else:
        scan_ignored = ignored

    raw_spans = _scan_delimiters(text, scan_ignored, allow_latex_envs=True)

    # Paragraph blocks separated by blank lines in body
    body_start = body_match.end() if body_match else 0
    paragraphs: list[ParagraphInfo] = []
    cur = body_start

    def _sec_for(off: int) -> SectionInfo:
        for sec in reversed(sections):
            if sec.start <= off:
                return sec
        return sections[0]

    for m in re.finditer(r"(?:\r?\n){2,}", text[body_start:]):
        pend = body_start + m.start()
        chunk = text[cur:pend].strip()
        if chunk and not chunk.startswith("\\end{document}"):
            sec = _sec_for(cur)
            pidx = len(paragraphs)
            paragraphs.append(
                ParagraphInfo(
                    para_id=f"p_{pidx:04d}",
                    para_index=pidx,
                    section_id=sec.section_id,
                    heading_path=list(sec.heading_path),
                    start=cur,
                    end=pend,
                    line_start=line_index.line_of(cur),
                    line_end=line_index.line_of(max(cur, pend - 1)),
                    word_count=len(re.findall(r"[A-Za-z0-9']+", chunk)),
                    text=chunk,
                )
            )
        cur = body_start + m.end()
    tail = text[cur:].strip()
    if tail and not tail.startswith("\\end{document}"):
        sec = _sec_for(cur)
        pidx = len(paragraphs)
        paragraphs.append(
            ParagraphInfo(
                para_id=f"p_{pidx:04d}",
                para_index=pidx,
                section_id=sec.section_id,
                heading_path=list(sec.heading_path),
                start=cur,
                end=len(text),
                line_start=line_index.line_of(cur),
                line_end=line_index.line_of(max(cur, len(text) - 1)),
                word_count=len(re.findall(r"[A-Za-z0-9']+", tail)),
                text=tail,
            )
        )

    return sections, paragraphs, raw_spans, ignored


def parse_document(
    text: str,
    *,
    source_path: str = "<memory>",
    source_format: str | None = None,
) -> ParsedDocument:
    """Deterministically parse Markdown, HTML, or LaTeX into sections, paragraphs, and math spans."""
    fmt = source_format or detect_format(source_path, text)
    line_index = _LineIndex(text)

    if fmt == "html":
        sections, paragraphs, raw_spans, ignored = _parse_html(text, line_index)
    elif fmt == "latex":
        sections, paragraphs, raw_spans, ignored = _parse_latex(text, line_index)
    else:
        ignored = _find_markdown_ignored_ranges(text)
        sections, paragraphs = _extract_markdown_sections_and_paragraphs(text, ignored, line_index)
        raw_spans = _scan_delimiters(text, ignored, allow_latex_envs=False)

    macros = extract_macros(text, ignored)

    def _find_section(offset: int) -> SectionInfo:
        for sec in reversed(sections):
            if sec.start <= offset:
                return sec
        return sections[0]

    def _find_paragraph(offset: int) -> ParagraphInfo | None:
        for p in paragraphs:
            if p.start <= offset <= p.end:
                return p
        # Nearest preceding paragraph fallback
        best: ParagraphInfo | None = None
        for p in paragraphs:
            if p.start <= offset:
                best = p
            else:
                break
        return best or (paragraphs[0] if paragraphs else None)

    math_spans: list[MathSpan] = []
    for idx, (start, end, inner_start, inner_end, delim, display) in enumerate(raw_spans, start=1):
        raw_tex = text[inner_start:inner_end].strip()
        if not raw_tex:
            continue
        # Adjust inner_start/inner_end to match stripped raw_tex exactly
        lead_ws = len(text[inner_start:inner_end]) - len(text[inner_start:inner_end].lstrip())
        adj_inner_start = inner_start + lead_ws
        adj_inner_end = adj_inner_start + len(raw_tex)

        expr_id = f"eq_{idx:04d}" if display else f"m_{idx:04d}"
        sec = _find_section(start)
        para = _find_paragraph(start)
        para_id = para.para_id if para else "p_0000"
        para_index = para.para_index if para else 0
        if para is not None:
            para.math_ids.append(expr_id)

        math_spans.append(
            MathSpan(
                expr_id=expr_id,
                raw_tex=raw_tex,
                delimiter=delim,
                display=display,
                start=start,
                end=end,
                inner_start=adj_inner_start,
                inner_end=adj_inner_end,
                line_start=line_index.line_of(start),
                line_end=line_index.line_of(max(start, end - 1)),
                section_id=sec.section_id,
                heading_path=list(sec.heading_path),
                para_id=para_id,
                para_index=para_index,
            )
        )

    return ParsedDocument(
        source_path=source_path,
        source_format=fmt,
        text=text,
        macros=macros,
        sections=sections,
        paragraphs=paragraphs,
        math_spans=math_spans,
        ignored_ranges=ignored,
    )
