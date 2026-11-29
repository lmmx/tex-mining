"""Render a glossary back into the document by insertion only.

Two modes, chosen per span by how the math was found:

* **source** (``$…$`` etc. in Markdown/HTML): insertion into the TeX. Invariant (tested):
  removing every inserted ``\\htmlData{tm-…}{`` … ``}`` wrapper, the empty
equation markers, and the appended data/asset block returns the source byte for byte.
* **postrender** (already-rendered KaTeX in HTML, found by its ``<annotation>``): the annotated
  TeX is re-rendered with Node KaTeX and the element is swapped. The invariant there is
  weaker: the re-rendered element's annotation, stripped, equals the original TeX. Use the
  same KaTeX minor version as the site (``js/package.json``).

Wrapping policy
---------------
* occurrences of identifiers/names/labels/constants outside scripts → ``\\htmlData{tm-o=oN}{…}``
  (the whole scripts node, so ``x_i^2`` keeps KaTeX's stacked scripts)
* glossed sub-expressions → ``\\htmlData{tm-x=xN}{…}`` (properly nested, or dropped)
* each glossed span → an *empty* leading marker ``\\htmlData{tm-e=sN}{}``. KaTeX treats it as
  transparent (unary minus, ``\\tag`` and top-level ``\\\\`` are unaffected; see lines/katex-verify)
* an occurrence that is an unbraced macro/script argument (``\\frac ab``) is wrapped as
  ``{\\htmlData{…}{a}}`` so the macro still sees one argument
* intervals that would cross an alignment ``&`` or row break ``\\\\`` are never wrapped
"""

from __future__ import annotations

import html
import json
import os
import re
from importlib import resources

from .catalog import load_catalog
from .document import load
from .plan import load_glossary

WRAP_CATEGORIES = {"identifier", "name", "label", "constant"}
SUP_SUFFIX = {"inverse": "inverse", "transpose": "transpose", "complement": "complement",
              "orthogonal complement": "orthogonal complement"}
BACKENDS = {"katex": "\\htmlData", "mathjax": "\\data"}
MARK = "texmine"  # used in the appended block's comment fences


# ------------------------------------------------------------------ gloss selection

def pick_sense(entry: dict, section: int) -> tuple[int, dict]:
    senses = entry.get("senses") or [{"gloss": entry.get("gloss", ""), "scope": "all"}]
    for i, s in enumerate(senses):
        sc = s.get("scope", "all")
        if sc != "all" and section in sc:
            return i, s
    for i, s in enumerate(senses):
        if s.get("scope", "all") == "all":
            return i, s
    return 0, senses[0]


_SLOT = re.compile(r"\{(sub|sup|arg|base)(?:\.(\d+))?\}")


def fill_template(tpl: str, occ: dict) -> str | None:
    """Fill ``{sub.0}``-style slots from an occurrence; None if a slot can't be filled."""
    vals = {
        "sub": occ.get("sub"), "sup": occ.get("sup"), "arg": occ.get("arg"), "base": occ.get("family"),
    }
    parts = {"sub": occ.get("sub_parts") or [], "sup": occ.get("sup_parts") or []}
    missing = False

    def rep(m: re.Match) -> str:
        nonlocal missing
        kind, idx = m.group(1), m.group(2)
        if idx is None:
            v = vals.get(kind)
            if kind == "sup" and v and v.startswith("(") and v.endswith(")"):
                v = v[1:-1]
        else:
            lst = parts.get(kind, [])
            v = lst[int(idx)] if int(idx) < len(lst) else None
        if not v:
            missing = True
            return ""
        return f"${v}$"

    out = _SLOT.sub(rep, tpl)
    return None if missing else out


def occurrence_gloss(entry: dict, occ: dict, section: int) -> tuple[int, str]:
    si, sense = pick_sense(entry, section)
    variants = entry.get("variants") or {}
    if occ["variant"] in variants:
        g = variants[occ["variant"]]
    else:
        g = None
        if sense.get("template"):
            g = fill_template(sense["template"], occ)
        if g is None:
            g = sense.get("gloss", "")
    role = occ.get("sup_role")
    used_sup = bool(sense.get("template") and "{sup" in sense["template"])
    if role and not used_sup and occ.get("sup"):
        if role in SUP_SUFFIX:
            g += f" ({SUP_SUFFIX[role]})"
        elif role == "power":
            g += " (squared)" if occ["sup"] == "2" else f" (to the power ${occ['sup']}$)"
    if occ.get("primes"):
        pass  # primes are identity-bearing: the variant gloss (if any) already covers them
    return si, g


# ------------------------------------------------------------------ TeX insertion

def _crosses_alignment(tex: str, a: int, b: int) -> bool:
    seg = tex[a:b]
    if "\\begin" in seg:
        return False  # a whole environment inside the interval is fine
    return bool(re.search(r"(?<!\\)&|\\\\", seg))


def annotate_tex(tex: str, occs: list[dict], subs: list[dict], span_id: str, *,
                 eq_marker: bool, glossed_subs: set[str], backend: str = "katex",
                 wrap_scripts: bool = False, operators: bool = False) -> tuple[str, list[str]]:
    """Return (annotated TeX, list of occurrence ids actually wrapped)."""
    cmd = BACKENDS[backend]
    iv: list[tuple[int, int, str, bool]] = []  # start, end, attr, needs_braces
    for o in occs:
        if o["in_script"] and not wrap_scripts:
            continue
        if o["category"] not in WRAP_CATEGORIES and not (operators and o["category"] == "operator"):
            continue
        if o["end"] <= o["start"] or _crosses_alignment(tex, o["start"], o["end"]):
            continue
        iv.append((o["start"], o["end"], f"tm-o={o['id']}", bool(o.get("bare_arg"))))
    for x in subs:
        if x["id"] not in glossed_subs or _crosses_alignment(tex, x["start"], x["end"]):
            continue
        iv.append((x["start"], x["end"], f"tm-x={x['id']}", False))

    # merge identical intervals (an application f(x) that is also an occurrence, etc.)
    merged: dict[tuple[int, int], list] = {}
    for s, e, attr, br in iv:
        m = merged.setdefault((s, e), [[], False])
        m[0].append(attr)
        m[1] = m[1] or br
    # keep a properly nested subset (outer first)
    ordered = sorted(merged.items(), key=lambda kv: (kv[0][0], -kv[0][1]))
    kept: list[tuple[int, int, str, bool]] = []
    stack: list[tuple[int, int]] = []
    for (s, e), (attrs, br) in ordered:
        while stack and stack[-1][1] <= s:
            stack.pop()
        if stack and e > stack[-1][1]:
            continue  # partial overlap with an enclosing interval: drop the inner one
        kept.append((s, e, ",".join(attrs), br))
        stack.append((s, e))

    inserts: list[tuple[int, int, int, str]] = []  # pos, order (0=close,1=open), tiebreak, text
    for s, e, attr, br in kept:
        # tm-b marks braces *we* added (bare macro argument), so stripping is unambiguous
        open_t = ("{" if br else "") + f"{cmd}{{{attr}{',tm-b=1' if br else ''}}}{{"
        close_t = "}" + ("}" if br else "")
        inserts.append((s, 1, -e, open_t))
        inserts.append((e, 0, -s, close_t))
    if eq_marker:
        lead = len(tex) - len(tex.lstrip())
        # before a numbered \begin{equation|align|…} the empty marker widens KaTeX's render (it
        # adds an equation-number column); right after \begin{env}{args} it is invisible in every
        # environment (tests/test_katex_parity.py)
        m = _ENV_HEAD.match(tex, lead)
        if m and not any(lead <= s < m.end() for s, _, _, _ in kept):
            lead = m.end()
        inserts.append((lead, -1, 0, f"{cmd}{{tm-e={span_id}}}{{}}"))
    inserts.sort(key=lambda t: (t[0], t[1], t[2]))
    out, pos = [], 0
    for p, _, _, t in inserts:
        out.append(tex[pos:p])
        out.append(t)
        pos = p
    out.append(tex[pos:])
    wrapped = [a.split("=", 1)[1] for _, _, attrs, _ in kept for a in attrs.split(",") if a.startswith("tm-o=")]
    return "".join(out), wrapped


# \begin{env} plus the mandatory argument of the environments that take one
_ENV_HEAD = re.compile(r"\\begin\{(?:(alignat\*?|alignedat|array|darray|subarray)|[^{}]*)\}(?(1)\{[^{}]*\})")

# a leading "{" belongs to the wrapper only when the wrapper says so (tm-b=1); otherwise
# it is the author's group brace or TeX's escaped "\{"
_STRIP = re.compile(r"(?:(?<!\\)\{(?=\\(?:htmlData|data)\{tm-[^{}]*tm-b=1\}))?\\(?:htmlData|data)\{tm-[^{}]*\}\{")


def strip_annotations(text: str) -> str:
    """Inverse of :func:`render` for the TeX layer (used by tests and ``texmine strip``)."""
    text = re.sub(r"\n?<!-- " + MARK + r":begin -->.*?<!-- " + MARK + r":end -->\n?", "", text, flags=re.S)
    from .marginalia import strip_marginalia
    text = strip_marginalia(text)
    text = re.sub(re.escape(ASIDE_OPEN) + r".*?" + re.escape(ASIDE_CLOSE) + r"\n\n", "", text, flags=re.S)
    text = re.sub(r"\n\n" + re.escape(ASIDE_OPEN) + r".*?" + re.escape(ASIDE_CLOSE), "", text, flags=re.S)
    text = re.sub(r'<span class="tm-(?:anchor|mention)" data-tm-[af]="[^"]*">(.*?)</span>', r"\1", text, flags=re.S)
    text = re.sub(r"\\(?:htmlData|data)\{tm-e=[^{}]*\}\{\}", "", text)
    out = []
    i = 0
    # remove wrapper opens and their matching closes, honouring the optional outer brace
    while True:
        m = _STRIP.search(text, i)
        if not m:
            out.append(text[i:])
            break
        out.append(text[i:m.start()])
        braced = text[m.start()] == "{"
        j, depth = m.end(), 1
        while j < len(text) and depth:
            c = text[j]
            if c == "\\":
                j += 2
                continue
            if c == "{":
                depth += 1
            elif c == "}":
                depth -= 1
            j += 1
        inner = strip_annotations(text[m.end():j - 1])
        out.append(inner)
        i = j + (1 if braced and j < len(text) and text[j] == "}" else 0)
    return "".join(out)


# ------------------------------------------------------------------ page data

def build_payload(cat: dict, gl: dict, wrapped: dict[str, list[str]], display: list[str]) -> dict:
    fams = gl.get("families", {})
    fam_index: dict[str, int] = {}
    f_out = []
    span_by_id = {s["id"]: s for s in cat["spans"]}
    sec_label = {s["index"]: (s["title"] or "") for s in cat["sections"]}

    def fidx(key: str) -> int | None:
        if key not in fams:
            return None
        if key not in fam_index:
            fam_index[key] = len(f_out)
            e, f = fams[key], cat["families"].get(key, {})
            f_out.append({
                "k": key,
                "s": [{"g": s.get("gloss", ""), "i": s.get("intent", ""), "d": s.get("defined_at"),
                       "sc": s.get("scope", "all")} for s in e.get("senses", [])],
                "n": f.get("count", 0),
                "first": f.get("first_span"),
                "sec": [sec_label.get(i, "") for i in f.get("sections", [])],
                "c": e.get("confidence"),
                "src": e.get("source"),
            })
        return fam_index[key]

    o_out = {}
    for sid, oids in wrapped.items():
        sec = span_by_id[sid]["section"]
        for oid in oids:
            occ = cat["occurrences"][oid]
            fi = fidx(occ["family"])
            if fi is None:
                continue
            si, g = occurrence_gloss(fams[occ["family"]], occ, sec)
            o_out[oid] = [fi, si, g, occ["variant"], sid]
    e_out, x_out = {}, {}
    for sid, e in gl.get("equations", {}).items():
        if sid not in span_by_id:
            continue
        sp = span_by_id[sid]
        fam_list = []
        for oid in sp.get("occurrences", []):
            o = cat["occurrences"][oid]
            if not o["in_script"] and o["category"] in WRAP_CATEGORIES:
                fi = fidx(o["family"])
                if fi is not None and fi not in fam_list:
                    fam_list.append(fi)
        e_out[sid] = {"g": e.get("gloss", ""), "i": e.get("intent", ""), "f": fam_list,
                      "d": sp["kind"] == "display", "sec": sec_label.get(sp["section"], "")}
        if sp["kind"] == "display" and _author_wrote_where(cat, sp):
            e_out[sid]["nl"] = 1  # the author already explains it: no generated legend
        for xid, xv in e.get("subexpressions", {}).items():
            x_out[xid] = xv["gloss"]
    return {"v": 1, "display": display, "f": f_out, "o": o_out, "e": e_out, "x": x_out,
            "spans": {sid: sec_label.get(span_by_id[sid]["section"], "") for sid in wrapped}}


def prerender_fragments(payload: dict) -> dict[str, str]:
    """Render every TeX fragment the page will show (symbol heads, ``$…$`` in glosses) with
    Node KaTeX, so tooltips look right on sites that pre-render math and don't load KaTeX's
    JS. Returns ``{}`` (the JS then falls back to window.katex, then to code) if Node is absent."""
    frags: set[str] = set()

    def scan_text(t: str | None) -> None:
        if t:
            parts = re.split(r"(?<!\\)\$", t)
            frags.update(parts[i] for i in range(1, len(parts), 2))

    for f in payload["f"]:
        frags.add(f["k"])
        for sn in f["s"]:
            scan_text(sn.get("g")); scan_text(sn.get("i"))
    for o in payload["o"].values():
        frags.add(o[3]); scan_text(o[2])
    for e in payload["e"].values():
        scan_text(e.get("g")); scan_text(e.get("i"))
    for g in payload["x"].values():
        scan_text(g)
    frags.discard("")
    try:
        from .verify import _node
        res = _node("katex_check.mjs", [{"id": str(i), "tex": t, "display": False} for i, t in enumerate(sorted(frags))])
    except (RuntimeError, OSError):
        return {}
    keys = sorted(frags)
    return {keys[int(r["id"])]: r["html"] for r in res if r["ok"]}


ASIDE_OPEN, ASIDE_CLOSE = "<!-- texmine:aside -->", "<!-- /texmine:aside -->"


def _rich_html(text: str, frag_html: dict[str, str]) -> str:
    parts = re.split(r"(?<!\\)\$", text)
    out = []
    for i, p in enumerate(parts):
        if i % 2:
            out.append(frag_html.get(p) or html.escape(f"${p}$", quote=False))
        else:
            out.append(html.escape(p, quote=False))
    return "".join(out)


def _aside_edits(doc, cat: dict, asides: dict, style: str = "auto") -> list[tuple[int, int, str]]:
    if style != "auto":
        # portable styles from marginalia.py (e.g. Markdown admonitions that need no HTML pass-through)
        from .marginalia import _format_aside
        out = []
        for i, a in enumerate(sorted(asides.values(), key=lambda a: a["block"]), 1):
            if a["block"] < len(doc.blocks):
                spec = {"id": a["anchor"], "type": a["kind"], "title": a.get("title") or "", "body": a["body"],
                        "placement": "inline" if a.get("placement") == "inline" else "collapsible"}
                out.append((doc.blocks[a["block"]][1], doc.blocks[a["block"]][1], _format_aside(spec, style=style, idx=i)))
        return out
    frags = sorted({p for a in asides.values() for t in (a.get("title", ""), a["body"])
                    for i, p in enumerate(re.split(r"(?<!\\)\$", t)) if i % 2})
    frag_html: dict[str, str] = {}
    if frags:
        try:
            from .verify import _node
            res = _node("katex_check.mjs", [{"id": str(i), "tex": t, "display": False} for i, t in enumerate(frags)])
            frag_html = {frags[int(r["id"])]: r["html"] for r in res if r["ok"]}
        except (RuntimeError, OSError):
            pass
    math = [(sp.start, sp.end) for sp in doc.spans]
    edits = []
    for a in sorted(asides.values(), key=lambda a: a["block"]):
        if a["block"] >= len(doc.blocks):
            continue
        b0, b1 = doc.blocks[a["block"]]
        aid = html.escape(a["anchor"], quote=True)
        kind = html.escape(a["kind"], quote=True)
        title = _rich_html(a.get("title") or "", frag_html)
        body = _rich_html(a["body"], frag_html)
        if a.get("placement") == "details":
            el = (f'<details class="tm-aside tm-aside-{kind}" data-tm-a="{aid}"><summary>{title or kind}</summary>'
                  f"<p>{body}</p></details>")
        else:
            cls = "tm-aside-inline" if a.get("placement") == "inline" else "tm-aside-margin"
            head = f'<strong class="tm-aside-title">{title}</strong> ' if title else ""
            el = f'<aside class="tm-aside {cls} tm-aside-{kind}" data-tm-a="{aid}" aria-label="{kind} note">{head}{body}</aside>'
        # keep it a separate HTML block (blank lines around it) so Markdown leaves it alone.
        # Margin notes float right, so they go *before* their paragraph to sit level with it.
        if a.get("placement", "margin") == "margin":
            edits.append((b0, b0, f"{ASIDE_OPEN}\n{el}\n{ASIDE_CLOSE}\n\n"))
        else:
            edits.append((b1, b1, f"\n\n{ASIDE_OPEN}\n{el}\n{ASIDE_CLOSE}"))
        t = a.get("anchor_text") or ""
        if t:
            src = doc.source[b0:b1]
            hits = [m.start() for m in re.finditer(re.escape(t), src)
                    if not any(s0 <= b0 + m.start() < s1 for s0, s1 in math)]
            if len(hits) == 1:
                s0 = b0 + hits[0]
                edits.append((s0, s0 + len(t), f'<span class="tm-anchor" data-tm-a="{aid}">{t}</span>'))
    return edits


def _author_wrote_where(cat: dict, sp: dict) -> bool:
    """True if the prose right after a display equation starts with "where"/"here"."""
    nxt = next((r for r in cat["sentences"] if r["block"] > sp["block"]), None)
    return bool(nxt and re.match(r"\s*(where|here|in which|with)\b", nxt["text"], re.I))


def asset(name: str) -> str:
    return resources.files("texmine").joinpath("assets", name).read_text(encoding="utf-8")


def _data_block(
    payload: dict,
    assets: str,
    assets_url: str | None,
    *,
    data_url: str | None = None,
) -> str:
    lines = [f"<!-- {MARK}:begin -->"]
    if data_url is None:
        data = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        lines.append(f'<script type="application/json" id="texmine-data">{data}</script>')
    if assets == "inline":
        lines.append(f"<style>{asset('texmine.css')}</style>")
        src_attr = f' data-texmine-src="{html.escape(data_url, quote=True)}"' if data_url else ""
        lines.append(f"<script{src_attr}>{asset('texmine.js')}</script>")
    elif assets == "link":
        base = (assets_url or "").rstrip("/")
        prefix = f"{base}/" if base else ""
        lines.append(f'<link rel="stylesheet" href="{prefix}texmine.css">')
        src_attr = f' data-texmine-src="{html.escape(data_url, quote=True)}"' if data_url else ""
        lines.append(f'<script src="{prefix}texmine.js"{src_attr} defer></script>')
    lines.append(f"<!-- {MARK}:end -->")
    return "\n" + "\n".join(lines) + "\n"


# ------------------------------------------------------------------ entry points

def render(path: str, wd: str, out: str | None = None, display: tuple[str, ...] = ("tooltip",),
           backend: str = "katex", assets: str = "inline", assets_url: str | None = None,
           wrap_scripts: bool = False, operators: bool = False, mentions: bool = False,
           prerender: bool = True, data_file: str | None = None, data_url: str | None = None,
           aside_style: str = "auto") -> dict:
    cat = load_catalog(wd)
    gl = load_glossary(wd)
    doc = load(path)
    if doc.source and cat["doc"]["sha"] and _sha_changed(doc, cat):
        raise SystemExit("document changed since `scan`; run `texmine scan` (and plan/merge) again")
    fams = gl.get("families", {})
    eqs = gl.get("equations", {})
    glossed_subs = {x for e in eqs.values() for x in e.get("subexpressions", {})}
    occ_by_span: dict[str, list[dict]] = {}
    for o in cat["occurrences"].values():
        if o["family"] in fams:
            occ_by_span.setdefault(o["span"], []).append(o)
    sub_by_span: dict[str, list[dict]] = {}
    for x in cat["subexprs"].values():
        sub_by_span.setdefault(x["span"], []).append(x)

    src = doc.source
    edits: list[tuple[int, int, str]] = []
    wrapped: dict[str, list[str]] = {}
    rerender: list[tuple[dict, str]] = []
    for sp in cat["spans"]:
        if "error" in sp:
            continue
        occs = occ_by_span.get(sp["id"], [])
        subs = sub_by_span.get(sp["id"], [])
        has_eq = sp["id"] in eqs
        if not occs and not has_eq:
            continue
        new, w = annotate_tex(sp["tex"], occs, subs, sp["id"], eq_marker=has_eq, glossed_subs=glossed_subs,
                              backend=backend, wrap_scripts=wrap_scripts, operators=operators)
        if new == sp["tex"]:
            continue
        if w:
            wrapped[sp["id"]] = w
        if sp["delim"] == "katex":
            rerender.append((sp, new))  # postrender: re-render this element with Node KaTeX
            continue
        if sp.get("entity_encoded"):
            new = html.escape(new, quote=False)
        edits.append((sp["tex_start"], sp["tex_end"], new))
    if rerender:
        from .verify import _node
        res = _node("katex_check.mjs", [{"id": sp["id"], "tex": t, "display": sp["kind"] == "display"}
                                        for sp, t in rerender])
        by_id = {r["id"]: r for r in res}
        for sp, _t in rerender:
            r = by_id[sp["id"]]
            if not r["ok"]:
                wrapped.pop(sp["id"], None)  # leave the original element untouched
                continue
            out_html = r["html"]
            # KaTeX's displayMode output already carries its own katex-display wrapper; add one
            # only if it is missing, or display margins double on the page
            if sp["kind"] == "display" and not out_html.startswith('<span class="katex-display"'):
                out_html = f'<span class="katex-display">{out_html}</span>'
            edits.append((sp["start"], sp["end"], out_html))
    if "asides" in display and gl.get("asides"):
        edits.extend(_aside_edits(doc, cat, gl["asides"], aside_style))
    if mentions:
        for m in cat.get("mentions", []):
            if m["family"] in fams:
                fi_key = m["family"]
                edits.append((m["start"], m["end"],
                              f'<span class="tm-mention" data-tm-f="{html.escape(fi_key, quote=True)}">{src[m["start"]:m["end"]]}</span>'))
    edits.sort(key=lambda t: t[0], reverse=True)
    text = src
    for s, e, new in edits:
        text = text[:s] + new + text[e:]
    payload = build_payload(cat, gl, wrapped, list(display))
    if prerender:
        payload["h"] = prerender_fragments(payload)
    resolved_data_url = data_url
    if data_file:
        os.makedirs(os.path.dirname(os.path.abspath(data_file)), exist_ok=True)
        with open(data_file, "w", encoding="utf-8") as fh:
            json.dump(payload, fh, ensure_ascii=False, separators=(",", ":"))
        if resolved_data_url is None:
            resolved_data_url = os.path.basename(data_file)
    block = _data_block(payload, assets, assets_url, data_url=resolved_data_url)
    body_close = text.lower().rfind("</body>") if doc.fmt == "html" else -1
    if body_close >= 0:
        text = text[:body_close] + block + text[body_close:]
    else:
        text = text.rstrip("\n") + "\n" + block
    if out:
        os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
    return {"text": text, "payload": payload, "edits": len(edits),
            "wrapped": sum(len(v) for v in wrapped.values())}


def _sha_changed(doc, cat) -> bool:
    from .catalog import _sha
    return _sha(doc.source) != cat["doc"]["sha"]
