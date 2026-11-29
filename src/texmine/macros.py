"""User macros: definitions in the document and a site's KaTeX ``macros`` option.

Macros matter for *identity*, never for the source. ``\\R`` and ``\\mathbb{R}`` are one symbol
family; ``\\abs{x}`` is a one-argument command whose argument is ordinary math. The parser
(:func:`texmine.texparse.parse`) uses the arities known here to read arguments; the miner
(:mod:`texmine.symbols`) expands an invocation only to compute the family it denotes, and
records occurrences at the invocation's own offsets. Nothing is ever written back expanded,
so rendering stays insertion-only.

Recognised definitions (inside math spans, as MathJax and KaTeX-with-``globalGroup`` read
them): ``\\newcommand``, ``\\renewcommand``, ``\\providecommand`` (with ``*``, ``[n]`` and
``[default]``), ``\\DeclareMathOperator`` (and ``*``), ``\\def``/``\\gdef``/``\\edef``/``\\xdef``
with undelimited ``#1#2…`` parameters, and ``\\let``. A ``\\def`` with delimited parameters
(``\\def\\foo#1.{…}``) is recorded as unsupported and left opaque rather than guessed at.

Site macros are KaTeX's ``macros`` object as JSON: ``{"\\\\R": "\\\\mathbb{R}",
"\\\\abs": "\\\\left|#1\\\\right|"}``; the arity is the highest ``#n`` in the body.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass

NEWCOMMANDS = {"\\newcommand", "\\renewcommand", "\\providecommand"}
DEFS = {"\\def", "\\gdef", "\\edef", "\\xdef"}
OPERATOR_DEFS = {"\\DeclareMathOperator"}
DEF_CMDS = NEWCOMMANDS | DEFS | OPERATOR_DEFS | {"\\let"}

MAX_DEPTH = 16  # nested expansion limit (guards \def\a{\a})

# KaTeX's own 0-ary alias macros (katex/src/macros.js, 0.16.22) whose name texmine's builtin table
# does not know and whose target it does: a page can write \R or \infin with no macro config at
# all, and KaTeX renders them. Without this layer they were dropped from the catalogue entirely.
# The lowest layer: site and document macros override it. Identity only, like every macro here.
KATEX_BUILTINS: dict[str, str] = {
    "\\dotsb": "\\cdots", "\\dotsm": "\\cdots", "\\colonequals": "\\coloneqq",
    "\\equalscolon": "\\eqqcolon", "\\darr": "\\downarrow", "\\lang": "\\langle", "\\rang": "\\rangle",
    "\\uarr": "\\uparrow", "\\N": "\\mathbb{N}", "\\R": "\\mathbb{R}", "\\Z": "\\mathbb{Z}",
    "\\alef": "\\aleph", "\\alefsym": "\\aleph", "\\Alpha": "\\mathrm{A}", "\\Beta": "\\mathrm{B}",
    "\\bull": "\\bullet", "\\Chi": "\\mathrm{X}", "\\cnums": "\\mathbb{C}", "\\Complex": "\\mathbb{C}",
    "\\empty": "\\emptyset", "\\Epsilon": "\\mathrm{E}", "\\Eta": "\\mathrm{H}", "\\exist": "\\exists",
    "\\harr": "\\leftrightarrow", "\\hArr": "\\Leftrightarrow", "\\Harr": "\\Leftrightarrow",
    "\\image": "\\Im", "\\infin": "\\infty", "\\Iota": "\\mathrm{I}", "\\isin": "\\in",
    "\\Kappa": "\\mathrm{K}", "\\larr": "\\leftarrow", "\\lArr": "\\Leftarrow",
    "\\Larr": "\\Leftarrow", "\\lrarr": "\\leftrightarrow", "\\lrArr": "\\Leftrightarrow",
    "\\Lrarr": "\\Leftrightarrow", "\\Mu": "\\mathrm{M}", "\\natnums": "\\mathbb{N}",
    "\\Nu": "\\mathrm{N}", "\\Omicron": "\\mathrm{O}", "\\plusmn": "\\pm", "\\rarr": "\\rightarrow",
    "\\rArr": "\\Rightarrow", "\\Rarr": "\\Rightarrow", "\\real": "\\Re", "\\reals": "\\mathbb{R}",
    "\\Reals": "\\mathbb{R}", "\\Rho": "\\mathrm{P}", "\\sdot": "\\cdot", "\\sub": "\\subset",
    "\\sube": "\\subseteq", "\\supe": "\\supseteq", "\\Tau": "\\mathrm{T}", "\\thetasym": "\\vartheta",
    "\\weierp": "\\wp", "\\Zeta": "\\mathrm{Z}"
}


@dataclass
class Macro:
    name: str  # "\\R"
    nargs: int
    body: str  # with #1..#9 placeholders
    default: str | None = None  # default of an optional first argument (\newcommand[n][default])
    origin: str = "document"  # document | site
    supported: bool = True  # False: a definition we recognise but will not expand (delimited \def)
    provide: bool = False  # \providecommand: defines the name only if nothing already does

    def expand(self, args: list[str]) -> str:
        """Substitute ``args`` (canonical TeX, already braced or atomic) for ``#1``…``#n``."""
        def sub(m: re.Match) -> str:
            k = int(m.group(1)) - 1
            return args[k] if 0 <= k < len(args) else ""
        return re.sub(r"#([1-9])", sub, self.body)

    def to_dict(self) -> dict:
        d = asdict(self)
        if not d["provide"]:
            del d["provide"]  # the catalogue's macro rows keep their shape for ordinary definitions
        return d


def arity(body: str) -> int:
    return max((int(d) for d in re.findall(r"#([1-9])", body)), default=0)


def from_definition(cmd: str, name: str, spec: str, body: str) -> Macro | None:
    """Interpret a definition node the parser produced: ``cmd`` is the defining command,
    ``spec`` the raw text between the name and the body (``[2][x]`` or ``#1#2``)."""
    name = name.strip()
    if not re.fullmatch(r"\\(?:[A-Za-z]+|.)", name):
        return None
    body = body.strip()
    if cmd in OPERATOR_DEFS:
        star = "*" if spec.strip() == "*" else ""
        return Macro(name, 0, f"\\operatorname{star}{{{body}}}")
    if cmd == "\\let":
        return Macro(name, 0, body)
    if cmd in NEWCOMMANDS:
        opts = re.findall(r"\[([^\]]*)\]", spec)
        n = int(opts[0]) if opts and opts[0].strip().isdigit() else 0
        default = opts[1] if len(opts) > 1 else None
        return Macro(name, n, body, default=default, provide=cmd == "\\providecommand")
    # \def family: parameter text must be exactly #1#2...#n to be undelimited
    p = re.sub(r"\s+", "", spec)
    if p == "":
        return Macro(name, 0, body)
    if re.fullmatch(r"(#[1-9])+", p) and [int(d) for d in p[1::2]] == list(range(1, len(p) // 2 + 1)):
        return Macro(name, len(p) // 2, body)
    return Macro(name, 0, body, supported=False)


def load_site(path_or_obj: str | dict) -> dict[str, Macro]:
    """Read KaTeX's ``macros`` option (a JSON file path or an already-loaded dict)."""
    if isinstance(path_or_obj, dict):
        obj = path_or_obj
    else:
        with open(path_or_obj, encoding="utf-8") as fh:
            obj = json.load(fh)
    if isinstance(obj, dict) and isinstance(obj.get("macros"), dict):
        obj = obj["macros"]  # a whole KaTeX options object
    out: dict[str, Macro] = {}
    for name, body in obj.items():
        if not isinstance(name, str) or not name.startswith("\\"):
            continue
        n = None
        if isinstance(body, dict):  # KaTeX's {"tokens": ..., "numArgs": n} form, rare in configs
            n = body.get("numArgs")
            body = body.get("tokens") if isinstance(body.get("tokens"), str) else None
        if not isinstance(body, str):
            continue
        out[name] = Macro(name, int(n) if isinstance(n, int) else arity(body), body, origin="site")
    return out


def is_defined(name: str, table: dict[str, Macro]) -> bool:
    """Whether ``name`` already means something before a definition is applied: an earlier or
    site macro, one of KaTeX's own aliases, or a command texmine's builtin tables know. KaTeX's
    check also covers every function it implements; commands texmine does not know are a residual
    gap (a ``\\providecommand`` of one is applied)."""
    from . import builtin  # local: builtin is a leaf table, imported lazily to keep this module light
    return (name in table or name in KATEX_BUILTINS or builtin.lookup(name) is not None
            or builtin.is_letterlike(name))


def define(table: dict[str, Macro], m: Macro) -> bool:
    """Apply one definition to ``table`` in place, as KaTeX and LaTeX do; return whether it took.

    ``\\providecommand`` never replaces an existing name: ``\\providecommand{\\R}{\\mathcal{R}}``
    on a KaTeX page still renders (and so still means) ``\\mathbb{R}``."""
    if m.provide and is_defined(m.name, table):
        return False
    table[m.name] = m
    return True


def katex_builtins() -> dict[str, Macro]:
    return {k: Macro(k, 0, v, origin="katex") for k, v in KATEX_BUILTINS.items()}


def table_summary(table: dict[str, Macro]) -> dict[str, dict]:
    return {k: m.to_dict() for k, m in sorted(table.items())}
