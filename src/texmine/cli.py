"""texmine command line. Every subcommand takes the document path; state lives in
``.texmine/<stem>/`` next to it (override with ``--workdir``)."""

from __future__ import annotations

import argparse
import concurrent.futures as cf
import json
import os
import re
import shlex
import subprocess
import sys

from . import __version__
from .catalog import load_catalog, scan, workdir
from .merge import Report, extract_json, job_status, merge
from .plan import load_glossary, plan, render_prompt


def _wd(a) -> str:
    return a.workdir or workdir(a.doc)


def _job(wd: str, jid: str) -> dict:
    p = os.path.join(wd, "jobs", f"{jid}.json")
    if not os.path.exists(p):
        sys.exit(f"no job {jid} (run `texmine plan` first; jobs: {', '.join(r['id'] for r in job_status(wd))})")
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


# ------------------------------------------------------------------ commands

def cmd_scan(a) -> int:
    cat, wd = scan(a.doc, out_dir=a.workdir, macros=a.macros)
    st = cat["stats"]
    print(f"{a.doc}: {st['spans']} spans ({st['display']} display), {st['families']} symbol families "
          f"({st['families_needing_llm']} need annotation), {st['occurrences']} occurrences, "
          f"{st['subexprs']} sub-expression candidates, {st['parse_errors']} parse errors")
    for e in cat["errors"]:
        print(f"  parse error line {e['line']} [{e['span']}]: {e['message']}: {e['tex'][:60]!r}")
    print(f"→ {os.path.relpath(os.path.join(wd, 'catalog.json'))}")
    return 0


def _confusables(keys: list[str]) -> list[tuple[str, str]]:
    pairs = []
    norm = {}
    for k in keys:
        n = k.translate(str.maketrans({"0": "o", "O": "o", "1": "l", "I": "l"}))
        n = n.replace("\\varepsilon", "\\epsilon").replace("\\varphi", "\\phi").replace("\\vartheta", "\\theta")
        norm.setdefault(n, []).append(k)
    for _n, ks in norm.items():
        if len(ks) > 1:
            pairs.append(tuple(sorted(ks))[:2])
    return pairs


def cmd_lint(a) -> int:
    wd = _wd(a)
    if a.rescan or not os.path.exists(os.path.join(wd, "catalog.json")):
        scan(a.doc, out_dir=a.workdir, macros=a.macros)
    cat = load_catalog(wd)
    issues = []
    for e in cat["errors"]:
        issues.append(("error", f"line {e['line']}", f"does not parse: {e['message']}"))
    first_line = {s["id"]: s["line"] for s in cat["spans"]}
    variants = []
    for f in cat["families"].values():
        loc = f"line {first_line[f['first_span']]}"
        for fl in f["flags"]:
            if fl == "font-collision":
                issues.append(("warn", loc, f"{f['key']} shares its letter with {', '.join(f['collisions'])}: are they different objects?"))
            elif fl == "multi-section-definitions":
                issues.append(("warn", loc, f"{f['key']} is defined in several sections: overloaded notation?"))
            elif fl == "used-before-defined":
                issues.append(("info", loc, f"{f['key']} is used before its first definition"))
            elif fl == "no-definition-found" and f["count_top"] >= 3:
                issues.append(("info", loc, f"{f['key']} is used {f['count_top']}× with no detectable definition"))
        variants += list(f["variants"])
    for x, y in _confusables(sorted(set(variants))):
        issues.append(("warn", "", f"confusable notation: {x} vs {y}"))
    rels = {o["family"] for o in cat["occurrences"].values() if o["category"] == "operator"}
    for pair in (("\\leq", "\\leqslant"), ("\\geq", "\\geqslant"), ("\\epsilon", "\\varepsilon"), ("\\phi", "\\varphi")):
        fams = set(cat["families"]) | rels
        if pair[0] in fams and pair[1] in fams:
            issues.append(("warn", "", f"mixed variants {pair[0]} and {pair[1]}"))
    order = {"error": 0, "warn": 1, "info": 2}
    for lvl, loc, msg in sorted(issues, key=lambda t: order[t[0]]):
        print(f"{lvl:5} {loc:9} {msg}")
    if not issues:
        print("no notation issues found")
    return 1 if any(i[0] == "error" for i in issues) else 0


def cmd_plan(a) -> int:
    wd = _wd(a)
    if not os.path.exists(os.path.join(wd, "catalog.json")) or a.rescan:
        scan(a.doc, out_dir=a.workdir, macros=a.macros)
    cat = load_catalog(wd)
    stages = tuple(int(s) for s in a.stages.split(","))
    jobs = plan(cat, wd, batch_size=a.batch_size, budget=a.budget, isolate_at=a.isolate_at,
                eq_batch_size=a.eq_batch_size, stages=stages, force=a.force, grouping=a.grouping,
                aside_budget=a.aside_budget)
    with open(os.path.join(wd, "jobs", "index.json"), encoding="utf-8") as fh:
        idx = json.load(fh)
    tot = sum(r["approx_prompt_tokens"] for r in idx)
    for r in idx:
        print(f"{r['id']}  stage {r['stage']}  {'isolated' if r['isolated'] else 'batch   '}  {r['items']:2} items  ~{r['approx_prompt_tokens']} tok")
    print(f"{len(jobs)} jobs, ~{tot} prompt tokens → {os.path.relpath(os.path.join(wd, 'jobs'))}/")
    if any(j["stage"] == 2 for j in jobs) and any(j["stage"] == 1 for j in jobs):
        print("note: stage 2 (equations) prompts embed stage-1 glosses: merge stage 1 first, then `texmine prompt` stage 2")
    return 0


def cmd_anchors(a) -> int:
    from .anchors import mine_anchors
    wd = _wd(a)
    if not os.path.exists(os.path.join(wd, "catalog.json")) or a.rescan:
        scan(a.doc, out_dir=a.workdir, macros=a.macros)
    cat = load_catalog(wd)
    report = mine_anchors(cat, recall_gap_blocks=a.recall_gap, words_per_aside=a.words_per_aside)
    if a.output:
        with open(a.output, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    else:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


def cmd_prompt(a) -> int:
    wd = _wd(a)
    cat = load_catalog(wd)
    job = _job(wd, a.job)
    gl = load_glossary(wd)
    if job["stage"] == 2:
        missing = [k for it in job["items"] for k in it["symbols"] if k not in gl.get("families", {})
                   and cat["families"].get(k, {}).get("needs_llm")]
        if missing and not a.allow_missing:
            sys.exit(f"stage-1 glosses missing for {sorted(set(missing))[:8]}: merge stage 1 first (or --allow-missing)")
    print(render_prompt(cat, job, gl))
    return 0


def cmd_status(a) -> int:
    wd = _wd(a)
    rows = job_status(wd)
    for r in rows:
        print(f"{r['id']}  stage {r['stage']}  {'isolated' if r['isolated'] else 'batch'}  {r['items']} items  {'✓ result' if r['result'] else '· pending'}")
    print(f"{sum(r['result'] for r in rows)}/{len(rows)} results present")
    return 0


def cmd_run(a) -> int:
    """Pipe each pending job's prompt to an external command and store its stdout as the result."""
    wd = _wd(a)
    cat = load_catalog(wd)
    gl = load_glossary(wd)
    stage = a.stage
    todo = [r for r in job_status(wd) if r["stage"] == stage and (a.redo or not r["result"])]

    def one(r):
        job = _job(wd, r["id"])
        prompt = render_prompt(cat, job, gl)
        for attempt in range(a.retries + 1):
            p = subprocess.run(shlex.split(a.exec), input=prompt, text=True, capture_output=True, timeout=a.timeout)
            try:
                obj = extract_json(p.stdout)
                obj.setdefault("agent", a.agent or a.exec.split()[0])
                with open(os.path.join(wd, "results", f"{job['id']}.json"), "w", encoding="utf-8") as fh:
                    json.dump(obj, fh, ensure_ascii=False, indent=1)
                return r["id"], "ok"
            except (ValueError, json.JSONDecodeError) as e:
                err = f"attempt {attempt + 1}: {e}; stderr: {p.stderr.strip()[:200]}"
        return r["id"], err

    with cf.ThreadPoolExecutor(max_workers=a.parallel) as ex:
        for jid, st in ex.map(one, todo):
            print(f"{jid}: {st}")
    return 0


def cmd_merge(a) -> int:
    wd = _wd(a)
    cat = load_catalog(wd)
    gl, rep = merge(cat, wd, strict=a.strict)
    _print_report(rep)
    nf = sum(1 for v in gl["families"].values() if v.get("source") != "builtin")
    print(f"glossary: {nf} annotated families, {len(gl['equations'])} equations → {os.path.relpath(os.path.join(wd, 'glossary.json'))}")
    return 1 if rep.errors else 0


def _print_report(rep: Report) -> None:
    for e in rep.errors:
        print(f"ERROR {e['job']} [{e['item']}] {e['field']}: {e['message']}")
    for w in rep.warnings:
        print(f"warn  {w['job']} [{w['item']}] {w['field']}: {w['message']}")


def cmd_render(a) -> int:
    from .render import render
    wd = _wd(a)
    out = a.output or re.sub(r"(\.\w+)$", r".annotated\1", a.doc)
    r = render(a.doc, wd, out=out, display=tuple(a.display.split(",")), backend=a.backend,
               assets=a.assets, assets_url=a.assets_url, wrap_scripts=a.wrap_scripts,
               operators=a.operators, mentions=a.mentions,
               data_file=a.data_file, data_url=a.data_url, aside_style=a.aside_style)
    print(f"{r['edits']} spans rewritten, {r['wrapped']} symbol occurrences wrapped → {out}")
    if a.backend == "katex":
        print("KaTeX must allow \\htmlData: trust: (c) => c.command === '\\\\htmlData', strict: 'ignore'")
    return 0


def cmd_marginalia(a) -> int:
    from .document import load
    from .marginalia import render_marginalia
    doc = load(a.doc)
    with open(a.asides, encoding="utf-8") as fh:
        raw = json.load(fh)
    asides = raw["asides"] if isinstance(raw, dict) and "asides" in raw else raw
    rendered = render_marginalia(doc, asides, style=a.style)
    if a.output:
        os.makedirs(os.path.dirname(os.path.abspath(a.output)), exist_ok=True)
        with open(a.output, "w", encoding="utf-8") as fh:
            fh.write(rendered)
    else:
        sys.stdout.write(rendered)
    return 0


def cmd_strip(a) -> int:
    from .marginalia import strip_marginalia
    from .render import strip_annotations
    with open(a.doc, encoding="utf-8") as fh:
        sys.stdout.write(strip_marginalia(strip_annotations(fh.read())))
    return 0


def cmd_verify(a) -> int:
    from .verify import verify
    return verify(a.doc, _wd(a), annotated=a.annotated, pixels=a.pixels)


def cmd_eval(a) -> int:
    from .evaluate import evaluate, format_report, load_gold
    wd = _wd(a)
    cat = load_catalog(wd)
    gl = load_glossary(wd)
    with open(a.doc, encoding="utf-8") as fh:
        source = fh.read()
    gold_path = a.gold or os.path.join(os.path.dirname(os.path.abspath(a.doc)), "gold.json")
    gold = load_gold(gold_path) if os.path.exists(gold_path) else None
    rep = evaluate(source, cat, gl, gold)
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        print(format_report(rep))
    return 1 if rep["gold"] and rep["gold"]["failed"] else 0


def cmd_setup_js(a) -> int:
    from .verify import js_dir, setup_js
    d = setup_js()
    print(f"KaTeX installed for texmine at {d}" if js_dir() else "setup-js ran but KaTeX was not found afterwards")
    return 0 if js_dir() else 1


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="texmine", description=__doc__)
    ap.add_argument("--version", action="version", version=__version__)
    sp = ap.add_subparsers(dest="cmd", required=True)

    def add(name, fn, help_):
        p = sp.add_parser(name, help=help_)
        p.add_argument("doc")
        p.add_argument("--workdir")
        p.add_argument("--macros", metavar="JSON",
                       help="site-wide KaTeX macros (the `macros` option as JSON), for symbol identity only")
        p.set_defaults(fn=fn)
        return p

    add("scan", cmd_scan, "deterministic catalogue (no inference)")
    p = add("lint", cmd_lint, "notation hygiene report (no inference)")
    p.add_argument("--rescan", action="store_true")
    p = add("plan", cmd_plan, "write annotation jobs (batched / isolated)")
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--budget", type=int, default=9000, help="max evidence chars per batch job")
    p.add_argument("--isolate-at", type=int, default=2, help="ambiguity score at which a family gets its own job")
    p.add_argument("--eq-batch-size", type=int, default=6)
    p.add_argument("--stages", default="1,2",
                   help="1 symbols, 2 equations (after 1 merged), 3 aside triage, 4 aside drafts (after 3 merged)")
    p.add_argument("--aside-budget", type=int, help="max asides (default: ~1 per 350 words)")
    p.add_argument("--grouping", choices=["cooccur", "section"], default="cooccur", help="stage-1 batch grouping")
    p.add_argument("--force", action="store_true", help="ignore cached glossary entries")
    p.add_argument("--rescan", action="store_true")
    p = add("anchors", cmd_anchors, "mine readability-bottleneck anchors for marginalia (no inference)")
    p.add_argument("--recall-gap", type=int, default=6)
    p.add_argument("--words-per-aside", type=int, default=350)
    p.add_argument("--rescan", action="store_true")
    p.add_argument("-o", "--output")
    p = add("prompt", cmd_prompt, "print the self-contained prompt for one job")
    p.add_argument("job")
    p.add_argument("--allow-missing", action="store_true")
    add("status", cmd_status, "which jobs have results")
    p = add("run", cmd_run, "pipe prompts to an LLM CLI, e.g. --exec 'claude -p' or --exec 'llm -m gpt-x'")
    p.add_argument("--exec", required=True)
    p.add_argument("--stage", type=int, default=1)
    p.add_argument("--parallel", type=int, default=4)
    p.add_argument("--retries", type=int, default=1)
    p.add_argument("--timeout", type=int, default=600)
    p.add_argument("--agent")
    p.add_argument("--redo", action="store_true")
    p = add("merge", cmd_merge, "validate results and merge into glossary.json")
    p.add_argument("--strict", action="store_true", help="don't write glossary.json if any error")
    p = add("render", cmd_render, "write the annotated document")
    p.add_argument("-o", "--output")
    p.add_argument("--display", default="tooltip", help="comma list: tooltip,margin,legend,nomenclature,asides")
    p.add_argument("--backend", choices=["katex", "mathjax"], default="katex")
    p.add_argument("--assets", choices=["inline", "link", "none"], default="inline")
    p.add_argument("--assets-url")
    p.add_argument("--aside-style", choices=["auto", "aside-block", "tufte-html", "markdown-admonition"], default="auto",
                   help="how merged asides render when --display includes asides (auto: per-aside placement)")
    p.add_argument("--data-file", help="write payload JSON to an external sidecar file instead of inline <script>")
    p.add_argument("--data-url", help="URL for data-texmine-src when --data-file is used")
    p.add_argument("--wrap-scripts", action="store_true", help="also wrap symbols inside sub/superscripts")
    p.add_argument("--operators", action="store_true", help="also wrap relations/operators (builtin glosses)")
    p.add_argument("--mentions", action="store_true", help="wrap prose mentions like 'the graph G'")
    p = add("marginalia", cmd_marginalia, "inject contextual marginalia / block asides from JSON")
    p.add_argument("asides", help="JSON file containing aside entries anchored by block index")
    p.add_argument("--style", choices=["aside-block", "tufte-html", "markdown-admonition"], default="aside-block")
    p.add_argument("-o", "--output")
    add("strip", cmd_strip, "remove texmine annotations from a rendered document (prints to stdout)")
    p = add("verify", cmd_verify, "KaTeX-render every annotated span; optional pixel parity (needs Node)")
    p.add_argument("--annotated", help="annotated document (default: <doc>.annotated.<ext>)")
    p.add_argument("--pixels", action="store_true")
    p = add("eval", cmd_eval, "measure annotation faithfulness: grounding in the text, plus gold checks if present")
    p.add_argument("--gold", help="gold.json (default: next to the document)")
    p.add_argument("--json", action="store_true")
    p = sp.add_parser("setup-js", help="install the pinned KaTeX that verify/postrender/pre-rendering use (needs npm)")
    p.set_defaults(fn=cmd_setup_js)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
