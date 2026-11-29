"""Find math spans and prose structure in Markdown or HTML sources.

Delimiters recognised (configurable through ``delims``):

=============  ======================  ========
name           syntax                  kind
=============  ======================  ========
``gitlab``     ``$`...`$``             inline   (GitLab Flavored Markdown)
``mathfence``  ```` ```math ... ``` ````  display  (GitLab / GitHub)
``dollars``    ``$$...$$``             display
``dollar``     ``$...$``               inline   (pandoc rule: no space inside the delimiters,
                                                 closing ``$`` not followed by a digit)
``paren``      ``\\(...\\)``             inline
``bracket``    ``\\[...\\]``             display
``katex``      rendered KaTeX HTML     either   (HTML only: ``<span class="katex">`` with its
                                                 ``<annotation encoding="application/x-tex">``)
=============  ======================  ========

Never scanned: fenced/inline code, HTML comments, the inside of ``<script>``, ``<style>``,
``<pre>``, ``<code>``, ``<svg>``, ``<math>``, and tag attributes. Indented code blocks are
*not* treated as code, because list/definition-list continuations would otherwise be
swallowed.
"""

from __future__ import annotations

import bisect
import html
import re
from dataclasses import asdict, dataclass, field

ALL_DELIMS = ("gitlab", "mathfence", "dollars", "dollar", "paren", "bracket", "katex")
SKIP_TAGS = ("script", "style", "pre", "code", "svg", "math", "textarea")


@dataclass
class Span:
    id: str
    kind: str  # inline | display
    delim: str
    start: int  # outer offsets (including delimiters) into the source
    end: int
    tex_start: int  # offsets of the TeX body in the source
    tex_end: int
    tex: str  # decoded TeX (html-unescaped in HTML mode)
    section: int  # index into Document.sections
    block: int  # index into Document.blocks
    line: int
    entity_encoded: bool = False


@dataclass
class Section:
    index: int
    level: int
    title: str
    path: list[str]
    start: int
    anchor: str = ""


@dataclass
class Document:
    path: str
    fmt: str  # md | html
    source: str
    title: str
    spans: list[Span] = field(default_factory=list)
    sections: list[Section] = field(default_factory=list)
    blocks: list[tuple[int, int]] = field(default_factory=list)  # (start, end) of paragraphs/blocks
    front_matter_end: int = 0
    #: site-wide user macros (KaTeX's ``macros`` option); document definitions are read from
    #: the spans themselves when the catalogue is built (see :mod:`texmine.macros`)
    macros: dict = field(default_factory=dict)

    # ----------------------------------------------------------- derived helpers
    def section_label(self, idx: int) -> str:
        if not self.sections:
            return ""
        return " › ".join(self.sections[idx].path) or self.sections[idx].title

    def block_text(self, b: int) -> str:
        s, e = self.blocks[b]
        return self.source[s:e]

    def to_dict(self) -> dict:
        return {
            "path": self.path,
            "fmt": self.fmt,
            "title": self.title,
            "sections": [asdict(s) for s in self.sections],
            "blocks": self.blocks,
            "spans": [asdict(s) for s in self.spans],
        }


# ============================================================== scanning

_FENCE = re.compile(r"^( {0,3})(`{3,}|~{3,})([^\n]*)$", re.M)
_ATX = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t#]*$", re.M)
_HTML_H = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>", re.I | re.S)
_TAG = re.compile(r"<[^>]*>")


def _strip_inline(s: str) -> str:
    s = _TAG.sub("", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"[*_`]+", "", s)
    return html.unescape(s).strip()


def _slug(s: str) -> str:
    s = re.sub(r"[^\w\s-]", "", s.lower())
    return re.sub(r"[\s]+", "-", s).strip("-")


_HTML_TAG_RE = re.compile(
    r"</[A-Za-z][\w-]*\s*>"
    r"|<[A-Za-z][\w-]*(?:\s+[A-Za-z_:][\w.:-]*(?:\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s\"'=<>`]+))?)*\s*/?>"
    r"|<(?:https?://|mailto:)[^\s<>]+>",
    re.S,
)
_KATEX_ANN_RE = re.compile(
    r'<annotation\b[^>]*encoding=["\']application/x-tex["\'][^>]*>(.*?)</annotation\s*>',
    re.I | re.S,
)


class _Scanner:
    def __init__(self, src: str, fmt: str, delims: tuple[str, ...]):
        self.src = src
        self.fmt = fmt
        self.delims = set(delims)
        self.found: list[tuple[str, str, int, int, int, int]] = []  # kind, delim, s, e, ts, te
        self.masked: list[tuple[int, int]] = []  # regions excluded from prose (code etc.)

    def run(self, start: int) -> None:
        src, n = self.src, len(self.src)
        i = start
        line_start = True
        katex_display_depth = 0
        while i < n:
            c = src[i]
            # ---------------------------------------------------- fenced blocks (md)
            if self.fmt == "md" and line_start:
                m = _FENCE.match(src, i)
                if m:
                    fence, info = m.group(2), m.group(3).strip()
                    close_re = re.compile(r"^ {0,3}" + re.escape(fence[0]) + "{" + str(len(fence)) + r",}[ \t]*$", re.M)
                    body_start = m.end() + 1
                    cm = close_re.search(src, body_start)
                    body_end = cm.start() if cm else n
                    end = cm.end() if cm else n
                    if info.split()[:1] == ["math"] and "mathfence" in self.delims:
                        body_start = min(body_start, n)
                        tex_end = body_end - 1 if body_end > body_start and src[body_end - 1] == "\n" else body_end
                        self.found.append(("display", "mathfence", i, end, body_start, tex_end))
                    else:
                        self.masked.append((i, end))
                    i = end
                    line_start = False
                    continue
            if c == "\n":
                line_start = True
                i += 1
                continue
            line_start = line_start and c in " \t"
            # ---------------------------------------------------- html constructs
            if c == "<" and i + 1 < n and (src[i + 1].isalpha() or src[i + 1] in "/!"):
                if src.startswith("<!--", i):
                    j = src.find("-->", i + 4)
                    j = n if j < 0 else j + 3
                    self.masked.append((i, j)); i = j
                    continue
                if self.fmt == "html" and "katex" in self.delims:
                    km = _KATEX_OPEN.match(src, i)
                    if km:
                        end = _span_end(src, i)
                        ann = _ANNOT.search(src, i, end)
                        if ann:
                            kind = "display" if (km.group(1) or katex_display_depth > 0) else "inline"
                            self.found.append((kind, "katex", i, end, ann.start(1), ann.end(1)))
                            self.masked.append((i, end))
                            i = end
                            continue
                m = _HTML_TAG_RE.match(src, i)
                if not m:
                    # Bare '<' in prose (e.g. "a<b and $x > 0$"), not a valid HTML tag
                    i += 1
                    continue
                tag_text = m.group(0)
                if self.fmt == "html":
                    if re.search(r'\bclass=["\'][^"\']*\bkatex-display\b', tag_text, re.I):
                        katex_display_depth += 1
                    elif tag_text.lower().startswith("</div") and katex_display_depth > 0:
                        katex_display_depth -= 1
                open_m = re.match(r"<([A-Za-z][\w-]*)\b", tag_text)
                if open_m and open_m.group(1).lower() in SKIP_TAGS and not tag_text.endswith("/>"):
                    tag = open_m.group(1).lower()
                    close = re.compile(r"</" + tag + r"\s*>", re.I).search(src, m.end())
                    j = close.end() if close else n
                    self.masked.append((i, j)); i = j
                    continue
                self.masked.append((i, m.end())); i = m.end()
                continue
            # ---------------------------------------------------- markdown code / gitlab math
            if c == "`" and self.fmt == "md":
                run = 1
                while i + run < n and src[i + run] == "`":
                    run += 1
                if run == 1 and i > 0 and src[i - 1] == "$" and "gitlab" in self.delims and not self._escaped(i - 1):
                    j = src.find("`$", i + 1)
                    if j >= 0 and "\n\n" not in src[i:j]:
                        self.found.append(("inline", "gitlab", i - 1, j + 2, i + 1, j))
                        i = j + 2
                        continue
                close = src.find("`" * run, i + run)
                while close >= 0 and close + run < n and src[close + run] == "`":
                    close = src.find("`" * run, close + run + 1)
                if close >= 0 and re.search(r"\n[ \t]*\n", src[i:close]):
                    close = -1  # code spans never cross a blank line
                if close < 0:
                    i += run
                    continue
                self.masked.append((i, close + run)); i = close + run
                continue
            # ---------------------------------------------------- backslash delimiters / escapes
            if c == "\\":
                nxt = src[i + 1] if i + 1 < n else ""
                if nxt == "(" and "paren" in self.delims:
                    j = self._find_close(i + 2, "\\)")
                    if j >= 0:
                        self.found.append(("inline", "paren", i, j + 2, i + 2, j)); i = j + 2
                        continue
                if nxt == "[" and "bracket" in self.delims:
                    j = self._find_close(i + 2, "\\]")
                    if j >= 0:
                        self.found.append(("display", "bracket", i, j + 2, i + 2, j)); i = j + 2
                        continue
                i += 2  # escaped char (incl. \$)
                continue
            # ---------------------------------------------------- dollars
            if c == "$":
                if i + 1 < n and src[i + 1] == "`" and "gitlab" in self.delims:
                    i += 1  # handled by the backtick branch
                    continue
                if src.startswith("$$", i) and "dollars" in self.delims:
                    j = self._find_close(i + 2, "$$")
                    if j >= 0:
                        body = src[i + 2 : j].strip("\r\n")
                        if not re.search(r"\r?\n[ \t]*\r?\n", body):
                            self.found.append(("display", "dollars", i, j + 2, i + 2, j))
                            i = j + 2
                            continue
                        # Avoid pairing the closing $$ of a rejected multi-paragraph block with the next equation
                        if not re.search(r"^ {0,3}#{1,6}[ \t]", body, re.M) and re.search(r"[=\\^_{}]", body):
                            i = j + 2
                            continue
                    i += 2
                    continue
                if "dollar" in self.delims:
                    j, skip_to = self._pandoc_dollar(i)
                    if j >= 0:
                        self.found.append(("inline", "dollar", i, j + 1, i + 1, j)); i = j + 1
                        continue
                    if skip_to > i:
                        i = skip_to
                        continue
            i += 1

    def _escaped(self, i: int) -> bool:
        k, b = i - 1, 0
        while k >= 0 and self.src[k] == "\\":
            b += 1; k -= 1
        return b % 2 == 1

    def _find_close(self, i: int, tok: str) -> int:
        src = self.src
        while True:
            j = src.find(tok, i)
            if j < 0:
                return -1
            if tok[0] != "\\" and self._escaped(j):
                i = j + 1
                continue
            return j

    def _pandoc_dollar(self, i: int) -> tuple[int, int]:
        """Return (close_index, skip_to) for inline `$...$`.

        If a currency range like ``$5-$10`` is detected, ``close_index == -1`` and
        ``skip_to`` advances past the second currency literal so ``$10`` cannot
        pair with a later math delimiter.
        """
        src, n = self.src, len(self.src)
        if i + 1 >= n or src[i + 1].isspace() or src[i + 1] == "$":
            return -1, i + 1
        cm = _CURRENCY.match(src, i + 1)
        if cm:
            # "$5 and $10" or "$5-$10" is a price; "$1 = \lambda_1$" is math.
            k = src.find("$", i + 1)
            body = src[i + 1:k] if k > 0 else ""
            if not re.search(r"[\\^_{}=<>]", body):
                return -1, cm.end()
        j = i + 1
        brace_depth = 0
        while j < n:
            ch = src[j]
            if ch == "\\":
                j += 2
                continue
            if ch == "{":
                brace_depth += 1
                j += 1
                continue
            if ch == "}":
                if brace_depth > 0:
                    brace_depth -= 1
                j += 1
                continue
            if ch == "`" and brace_depth == 0:
                return -1, i + 1  # never span across a code span boundary
            if ch == "\n" and re.match(r"\n[ \t]*\n", src[j:j + 64]):
                return -1, i + 1
            if ch == "$" and brace_depth == 0:
                if j + 1 < n and src[j + 1].isdigit():
                    # Hit a second currency literal like "$5-$10"; skip past its digits
                    end_cur = j + 1
                    while end_cur < n and (src[end_cur].isdigit() or src[end_cur] in ".,"):
                        end_cur += 1
                    return -1, end_cur
                if src[j - 1].isspace():
                    j += 1
                    continue
                return j, j + 1
            j += 1
        return -1, i + 1


_KATEX_OPEN = re.compile(r'<span class="katex(-display)?"[^>]*>')
_ANNOT = re.compile(r'<annotation encoding="application/x-tex">(.*?)</annotation>', re.S)
_SPAN_TAG = re.compile(r"<span\b[^>]*>|</span\s*>", re.I)


def _span_end(src: str, i: int) -> int:
    """End offset of the <span> element opening at ``i`` (counts nested spans)."""
    depth = 0
    for m in _SPAN_TAG.finditer(src, i):
        if m.group(0)[1] == "/":
            depth -= 1
            if depth == 0:
                return m.end()
        elif not m.group(0).endswith("/>"):
            depth += 1
    return len(src)


_CURRENCY = re.compile(r"\d[\d.,]*(?:[kKmMbB]\b|(?=\s|[-–—),.;:!?]|$))")


def _front_matter(src: str) -> tuple[int, str]:
    m = re.match(r"\A(---|\+\+\+)[ \t]*\r?\n(.*?)\r?\n\1[ \t]*(?:\r?\n|\Z)", src, re.S)
    if not m:
        return 0, ""
    fm = m.group(2)
    tm = re.search(r"^title\s*[:=]\s*(.+)$", fm, re.M)
    return m.end(), (tm.group(1).strip().strip("\"'") if tm else "")


def _blocks(src: str, start: int, masked: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Paragraph-ish blocks: separated by blank lines (blank lines inside masked regions don't count)."""
    out = []
    pos = start
    for m in re.finditer(r"\n[ \t]*\n", src[start:]):
        a = start + m.start()
        if any(s <= a < e for s, e in masked):
            continue
        if src[pos:a].strip():
            out.append((pos, a))
        pos = start + m.end()
    if src[pos:].strip():
        out.append((pos, len(src)))
    return out


def load(path: str, text: str | None = None, fmt: str | None = None,
         delims: tuple[str, ...] = ALL_DELIMS, macros: str | dict | None = None) -> Document:
    """``macros``: a site's KaTeX macros (a JSON path or dict), used for symbol identity only."""
    if text is None:
        with open(path, encoding="utf-8") as fh:
            text = fh.read()
    if fmt is None:
        fmt = "html" if path.lower().endswith((".html", ".htm")) else "md"
    fm_end, fm_title = _front_matter(text) if fmt == "md" else (0, "")
    sc = _Scanner(text, fmt, delims)
    sc.run(fm_end)
    doc = Document(path=path, fmt=fmt, source=text, title=fm_title, front_matter_end=fm_end)
    if macros:
        from .macros import load_site
        doc.macros = load_site(macros)

    # sections
    heads: list[tuple[int, int, str]] = []
    if fmt == "md":
        for m in _ATX.finditer(text, fm_end):
            if any(s <= m.start() < e for s, e in sc.masked if text[s:s + 1] != "<"):
                continue
            heads.append((m.start(), len(m.group(1)), _strip_inline(m.group(2))))
    else:
        for m in _HTML_H.finditer(text):
            heads.append((m.start(), int(m.group(1)), _strip_inline(m.group(2))))
        if not doc.title:
            t = re.search(r"<title>(.*?)</title>", text, re.I | re.S)
            doc.title = _strip_inline(t.group(1)) if t else ""
    stack: list[tuple[int, str]] = []
    doc.sections.append(Section(0, 0, doc.title or "(preamble)", [], fm_end))
    for pos, lvl, title in heads:
        while stack and stack[-1][0] >= lvl:
            stack.pop()
        stack.append((lvl, title))
        doc.sections.append(Section(len(doc.sections), lvl, title, [t for _, t in stack], pos, _slug(title)))
    if not doc.title:
        h1 = [s for s in doc.sections if s.level == 1]
        doc.title = h1[0].title if h1 else ""

    doc.blocks = _blocks(text, fm_end, [(s, e) for s, e in sc.masked if text[s:s + 3] in ("```", "~~~")])
    sec_starts = [s.start for s in doc.sections]
    blk_starts = [b[0] for b in doc.blocks]
    for k, (kind, delim, s, e, ts, te) in enumerate(sorted(sc.found, key=lambda t: t[2])):
        raw = text[ts:te]
        tex = html.unescape(raw) if fmt == "html" else raw
        doc.spans.append(Span(
            id=f"s{k + 1}", kind=kind, delim=delim, start=s, end=e, tex_start=ts, tex_end=te,
            tex=tex, section=max(0, bisect.bisect_right(sec_starts, s) - 1),
            block=max(0, bisect.bisect_right(blk_starts, s) - 1), line=text.count("\n", 0, s) + 1,
            entity_encoded=(tex != raw),
        ))
    # display-ness heuristic: an inline span that is alone in its block acts as display
    return doc


# ============================================================== prose views

_ABBREV = re.compile(r"(?:\b(?:e\.g|i\.e|cf|vs|resp|etc|Fig|Figs|Eq|Eqs|eq|fig|no|pp|p|Prof|Dr|Mr|Mrs|Ms|St|al|ibid|op|viz|approx|ch|sec|Sec|Ch|Thm|Def|Lem|Prop|Cor)\.|\b[A-Z]\.)$")


def prose_with_placeholders(doc: Document, b: int) -> tuple[str, dict[str, str]]:
    """Return block ``b`` as plain prose with each math span replaced by ``⟦sN⟧``."""
    s0, e0 = doc.blocks[b]
    spans = [sp for sp in doc.spans if s0 <= sp.start < e0]
    out, pos, mapping = [], s0, {}
    for sp in spans:
        out.append(doc.source[pos:sp.start])
        out.append(f"⟦{sp.id}⟧")
        mapping[sp.id] = sp.tex
        pos = sp.end
    out.append(doc.source[pos:e0])
    text = "".join(out)
    text = re.sub(r"<sup[^>]*>.*?</sup>", "", text, flags=re.S)  # footnote markers
    text = re.sub(r"<a class=\"folio\"[^>]*>.*?</a>", "", text, flags=re.S)  # page folios etc.
    text = _TAG.sub("", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"(?<![\w⟧])[*_]{1,3}|[*_]{1,3}(?![\w⟦])", "", text)
    text = re.sub(r"^\s*(?:[-+*]|\d+\.|#{1,6}|>|:)\s+", "", text, flags=re.M)
    text = html.unescape(text)
    return re.sub(r"\s+", " ", text).strip(), mapping


def sentences(text: str) -> list[str]:
    parts, buf = [], ""
    for tok in re.split(r"(?<=[.!?…])(\s+)", text):
        buf += tok
        if tok.strip() == "" and buf.strip():
            stripped = buf.rstrip()
            if _ABBREV.search(stripped):
                continue
            parts.append(stripped)
            buf = ""
    if buf.strip():
        parts.append(buf.strip())
    return parts


def render_placeholders(text: str, mapping: dict[str, str]) -> str:
    """Turn ``⟦sN⟧`` back into ``$tex$`` for prompts."""
    return re.sub(r"⟦(s\d+)⟧", lambda m: f"${' '.join(mapping.get(m.group(1), '?').split())}$", text)
