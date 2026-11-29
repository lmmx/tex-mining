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


@dataclass
class Macro:
    name: str  # "\\R"
    nargs: int
    body: str  # with #1..#9 placeholders
    default: str | None = None  # default of an optional first argument (\newcommand[n][default])
    origin: str = "document"  # document | site
    supported: bool = True  # False: a definition we recognise but will not expand (delimited \def)

    def expand(self, args: list[str]) -> str:
        """Substitute ``args`` (canonical TeX, already braced or atomic) for ``#1``…``#n``."""
        def sub(m: re.Match) -> str:
            k = int(m.group(1)) - 1
            return args[k] if 0 <= k < len(args) else ""
        return re.sub(r"#([1-9])", sub, self.body)

    def to_dict(self) -> dict:
        return asdict(self)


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
        return Macro(name, n, body, default=default)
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


def table_summary(table: dict[str, Macro]) -> dict[str, dict]:
    return {k: m.to_dict() for k, m in sorted(table.items())}
