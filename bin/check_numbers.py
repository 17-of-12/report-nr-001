#!/usr/bin/env python3
"""check_numbers.py — the number gate for 17 of 12 Research Negative Results NR-001.

What it does, in seven independent passes over `data/*.json`, the manuscript and the README:

  PASS 1   recompute    Every number in `data/` carries a `derivation`: a Python
                        expression over that file's `raw` block (dotted attribute
                        access and indexing both work). The script evaluates it and
                        asserts it equals the stored `value`. This catches a value
                        that was transcribed wrongly out of the receipt.
  PASS 2   render       Every number carries `render`: the literal form(s) the
                        manuscript is allowed to print. The manuscript is normalised
                        (see `normalise`) and each form must appear as a substring.
                        This catches a number that was dropped, or changed in the
                        prose after the data file was frozen.
  PASS 2b  registry     `data/registry.json` is the exact manifest of metric ids.
                        The gate fails on any id missing from the data files or any
                        id present in the data files but absent from the manifest, so
                        a deleted, renamed or silently added number cannot pass.
  PASS 2c  readme       `README.md` may quote only numbers that come from the
                        registry: every numeric token in the README must be a
                        rendering (or the value) of a registered number, or an entry
                        in the documented `README_EXEMPT` allow-list below.
  PASS 3   deny         A deny-list of withdrawn and superseded claims. Each entry is
                        a regex. An entry whose `scope` is "correction_ok" is allowed
                        to appear only in a paragraph that also names the defect
                        (VOID / invalid / withdrawn / retracted / bug / defect …), so
                        a corrections section may describe a void while a results
                        paragraph may not quote it as evidence.
  PASS 4   tables       `data/tables.json` binds every float table in the manuscript
                        to its metric ids cell by cell. The gate extracts each
                        `table` float, splits its tabular body into rows and cells,
                        and asserts that each bound cell prints its metric's number.
                        PASS 2 only proves a number appears *somewhere*; a value in
                        the wrong cell used to pass (the `fast_1` defect, see
                        docs/CORRECTIONS-LOG.md entry 6). PASS 4 is the fix.
  PASS 5   bibliography `data/bibliography.json` holds the verified identifier,
                        title, first three authors and year for every work in the
                        manuscript's `thebibliography`. Every `\\bibitem` must have an
                        entry and every entry must be cited; the entry text must
                        contain the first-author surname, the title words, the year
                        and the identifier. `--online` re-fetches each arXiv id and
                        compares title and surnames (off by default: a clone works
                        offline).

Rendered forms and rounding, declared
-------------------------------------
`value` is the full-precision number the receipt gives. `render` lists the exact
strings the manuscript may print for it, which is where all rounding lives: a
number stored as 0.02572574966502338 renders as "0.02573" in a table and
"+0.0257 nats" in the abstract, and both forms are listed. The normaliser accepts
the house-style and LaTeX spellings of the same rendering:

    {,}          -> ,           1{,}048{,}576      == 1,048,576
    \\%           -> %           85.7\\%            == 85.7%
    \\,           -> (nothing)    0.58\\, 0.14       == 0.58 0.14
    $...$        -> ...          $p = 0.63$       == p = 0.63
    \\pm          -> ±           0.9842$\\pm$0.01  == 0.9842±0.01
    \\textbf{..}  -> ..           \\textbf{52/337}  == 52/337
    U+2212       -> -            −0.0198          == -0.0198
    U+2009/202F  -> space        7 123             == 7 123
    remaining braces are dropped, whitespace runs collapse to one space.

A percentage/fraction pair (0.2551 vs 25.51 %) is *not* converted automatically:
both spellings are listed in `render`, because the choice of spelling is a claim
about the column heading (a fraction of 328 phrasings, a percent of 337 items).
The PASS 4 cell check compares numeric *tokens*, so a cell may print either
spelling when the registry says so; see `data/tables.json` for that schema.

Fresh-clone contract
--------------------
    python3 bin/check_numbers.py                        # paper/REPORT-NR-001-v1.tex + README.md
    python3 bin/check_numbers.py --manuscript PATH
    python3 bin/check_numbers.py --readme PATH
    python3 bin/check_numbers.py --self-test            # normaliser, derivation,
                                                        # table and mutation unit checks
    python3 bin/check_numbers.py --online               # also re-fetch the arXiv ids (network)

Standard library only. Exit 0 iff every pass succeeds; exit 1 on any FAIL; exit 2
if the manuscript, the README or a data file is missing or unparseable.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
DEFAULT_MANUSCRIPT = ROOT / "paper" / "REPORT-NR-001-v1.tex"
DEFAULT_README = ROOT / "README.md"
REGISTRY = DATA / "registry.json"
TABLES = DATA / "tables.json"
BIBLIOGRAPHY = DATA / "bibliography.json"

# Files in data/ that are gate metadata, not experiment blocks.
META_FILES = {REGISTRY.name, TABLES.name, BIBLIOGRAPHY.name}


class GateInputError(Exception):
    """A file the gate needs is missing, unreadable or unparseable (exit 2)."""


def load_json(path):
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise GateInputError(f"missing {path}") from None
    except json.JSONDecodeError as exc:
        raise GateInputError(f"{path} is not valid JSON: {exc}") from None


# --------------------------------------------------------------------------- data access
class Bag(dict):
    """A dict whose keys are also attributes, so a derivation can be written
    `raw.gate4.per_arm_means.real` or `raw.comparisons["mmlu:real_vs_base"].delta`."""

    def __getattr__(self, key):
        try:
            return self[key]
        except KeyError as exc:
            raise AttributeError(key) from exc


def bagify(obj):
    if isinstance(obj, dict):
        return Bag({k: bagify(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return [bagify(v) for v in obj]
    return obj


SAFE_ENV = {"min": min, "max": max, "abs": abs, "round": round, "sum": sum, "len": len}


def evaluate(expr, raw):
    """Evaluate a derivation. `eval` is deliberate and its scope is small: no
    builtins are reachable, only five pure functions are visible, and the expression
    comes from a data/*.json file in this repository — the same trust boundary as the
    numbers themselves. A derivation that fails to parse or raises is reported as a
    FAIL, never swallowed."""
    return eval(expr, {"__builtins__": {}}, {**SAFE_ENV, "raw": bagify(raw)})


def same(a, b, tol=1e-9):
    if isinstance(a, bool) or isinstance(b, bool):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        if a == b:
            return True
        return abs(a - b) <= tol * max(1.0, abs(a), abs(b))
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(same(x, y, tol) for x, y in zip(a, b))
    return a == b


def show(v):
    if isinstance(v, float):
        return f"{v:.10g}"
    if isinstance(v, list):
        return "[" + ", ".join(show(x) for x in v) + "]"
    return str(v)


# --------------------------------------------------------------------------- normalisation
_UNICODE = {
    "\u2212": "-",    # minus sign
    "\u2013": "-",    # en dash (used for numeric ranges)
    "\u2014": "-",    # em dash
    "\u2192": "-",    # right arrow (markdown "and then" between numbers)
    "\u2009": " ",    # thin space
    "\u202f": " ",    # narrow no-break space
    "\u00a0": " ",    # nbsp
    "\u200b": "",     # zero-width space
}


def _normalise_block(text):
    """Strip the LaTeX/house-style/markdown spelling of a number so a rendered
    form matches, then collapse all whitespace (including line breaks inside a
    paragraph) to one space."""
    for bad, good in _UNICODE.items():
        text = text.replace(bad, good)
    text = text.replace("{,}", ",")
    text = text.replace("\\%", "%")
    text = text.replace("\\,", "")
    text = text.replace("\\;", "")
    text = text.replace("\\!", "")
    text = text.replace("\\ ", " ")
    text = text.replace("\\pm", "±")
    text = re.sub(r"\\+(textbf|emph|texttt|tw|textit|text|mbox|mathrm|textsc)\s*\{", "", text)
    text = text.replace("$", "")
    text = text.replace("`", "")            # markdown code span
    text = text.replace("**", "")           # markdown bold
    text = text.replace("~", " ")
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"(?m)^\s*%.*$", "", text)   # a LaTeX comment line is not prose
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s+%", "%", text)           # "85.7 %" and "85.7%" are one rendering
    return text.strip()


def normalise(text):
    """Normalise paragraph by paragraph: a paragraph becomes one long line, so a
    number broken across a source line still matches, while paragraph boundaries
    survive for the deny-list's correction-context rule."""
    blocks = re.split(r"\n\s*\n", text)
    return "\n\n".join(b for b in (_normalise_block(x) for x in blocks) if b)


def paragraphs(normalised):
    return [p for p in re.split(r"\n\s*\n", normalised) if p.strip()]


# --------------------------------------------------------------------------- numeric tokens
_TOKEN_RX = re.compile(
    r"(?<![\w.,/\-])[+-]?\d+(?:,\d{3})*(?:\.\d+)?(?:/\d+(?:,\d{3})*(?:\.\d+)?)?%?(?!\w)"
)


def numeric_tokens(text):
    """The numeric tokens of a cell, a rendered form or a README line, in order.

    A token is digits with optional thousands commas, a decimal point, a
    ``/denominator`` and a leading minus sign. A trailing ``%`` and a leading ``+``
    are dropped: PASS 4 compares the number a cell prints, and the same quantity
    legitimately prints as 0.28 % and 0.28\\%, or as +0.02573 in a table and 0.02573
    in a rendered form. A minus sign is significant and is kept.
    Identifiers are not numbers — the lookbehind rejects a digit
    glued to a word character, ``.``, ``,``, ``/`` or ``-``, so ``M5b-0``,
    ``D-026``, ``p95``, ``MMLU-1000``, ``arXiv:2601.07372`` and ``NR-001``
    contribute no token."""
    return [_clean_token(m.group(0)) for m in _TOKEN_RX.finditer(_normalise_block(text))]


def _clean_token(tok):
    """Drop the spellings that are not part of the number: a trailing % and an
    explicit +. A leading - is kept."""
    if tok.endswith("%"):
        tok = tok[:-1]
    if tok.startswith("+"):
        tok = tok[1:]
    return tok


def _fmt(value, fmt=None, scale=None):
    """Format one number for a cell comparison. `scale` multiplies first (100 turns
    a fraction into a percentage); `fmt` is a printf spec; with neither, an int is
    printed as-is and a float at 10 significant digits."""
    if isinstance(value, bool):
        value = int(value)
    if scale is not None:
        value = value * scale
    if fmt:
        try:
            return fmt % value
        except (TypeError, ValueError) as exc:
            raise GateInputError(f"bad fmt {fmt!r} for {value!r}: {exc}") from None
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return show(value)
    raise GateInputError(f"cannot format {value!r}")


def _as_list(v):
    return v if isinstance(v, list) else [v]


def tokens_match(cell_tokens, expected):
    """True iff `expected` appears in `cell_tokens` in order and every token in the
    cell is accounted for by `expected`. Order catches a swapped column; coverage
    catches a number the registry does not know about."""
    it = iter(cell_tokens)
    for want in expected:
        if not any(got == want for got in it):
            return False
    return all(got in expected for got in cell_tokens)


# --------------------------------------------------------------------------- deny list
MARKERS = re.compile(
    r"(?i)\b(void|voided|invalid|withdrawn|retract\w*|bug|defect|"
    r"must not be cited|never be cited|not citable|dead)\b"
)

DENY = [
    {
        "id": "voided.m5b2b.zeroed_at_real",
        "pattern": r"(?i)zeroed[^.\n]{0,60}(52/337|0\.1543)",
        "why": "the voided first M5b-2b matrix trained the zeroed arm on real rows; "
               "the published zeroed arm is 5/337 = 0.0148",
        "scope": "correction_ok",
    },
    {
        "id": "voided.m5b2b.permuted_at_real",
        "pattern": r"(?i)permuted[^.\n]{0,60}52/337",
        "why": "the voided first matrix trained the permuted arm on real rows; "
               "the published permuted arm is 51/337 = 0.1523",
        "scope": "correction_ok",
    },
    {
        "id": "voided.m5b2b.triple",
        "pattern": r"(?i)52/337[^.\n]{0,40}\b(each|all three|in every arm)\b",
        "why": "all three content arms at 52/337 is the voided run's signature, not a result",
        "scope": "correction_ok",
    },
    {
        "id": "voided.m5b2b.identical_numbers",
        "pattern": r"(?i)identi\w+[^.\n]{0,40}\b(numbers|arms|results)\b[^.\n]{0,60}(52/337|0\.1543)",
        "why": "bit-identical content arms are the audit-view bug, not a finding",
        "scope": "correction_ok",
    },
    {
        "id": "retracted.h1_converged_reference",
        "pattern": r"(?i)(h[ _']?1\b[^.\n]{0,20}\b(is|as)\b[^.\n]{0,10}\b(a\s+)?converged)"
                 r"|(\bconverged reference\b)",
        "why": "retracted in docs/DECISIONS.md D-027 addendum 2: cos(h_1, h_R) = 0.101, "
               "the state space is not converged",
        "scope": "correction_ok",
    },
    {
        "id": "superseded.h1_as_reference",
        "pattern": r"(?i)\bh[ _']?1\b[^.\n]{0,40}\breference\b[^.\n]{0,40}\b(converged|stable|reliable)\b",
        "why": "same retraction, second phrasing the first pattern can miss",
        "scope": "correction_ok",
    },
]


def check_deny(norm_text):
    """Return [(entry_id, status, detail)]. A pattern that matches only inside a
    paragraph naming the defect is reported as PASS-CORRECTION, not FAIL."""
    results = []
    paras = paragraphs(norm_text)
    for entry in DENY:
        rx = re.compile(entry["pattern"])
        hit_paras = [p for p in paras if rx.search(p)]
        if not hit_paras:
            results.append((entry["id"], "PASS", "absent"))
            continue
        bad = [p for p in hit_paras if not MARKERS.search(p)]
        if bad:
            frag = rx.search(bad[0]).group(0)[:80]
            results.append((entry["id"], "FAIL", f"{len(bad)} paragraph(s) cite it: {frag!r}"))
        else:
            results.append((entry["id"], "PASS", f"{len(hit_paras)} correction-context mention(s)"))
    return results


# --------------------------------------------------------------------------- PASS 4: tables
def _consume_group(text, i):
    """`text[i]` is '{'; return the index just past its matching '}'."""
    depth = 0
    while i < len(text):
        ch = text[i]
        if ch == "\\":
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise GateInputError("unbalanced braces in the manuscript's tabular")


def _tabular_body(inner):
    """Return the body of the first tabular/tabularx environment in a float body,
    with the column spec stripped (nested braces included)."""
    m = re.search(r"\\begin\{(tabularx|tabular)\}", inner)
    if not m:
        return None
    env = m.group(1)
    i = m.end()
    for _ in range(2 if env == "tabularx" else 1):
        while i < len(inner) and inner[i].isspace():
            i += 1
        if i < len(inner) and inner[i] == "{":
            i = _consume_group(inner, i)
    end = inner.find("\\end{%s}" % env, i)
    if end < 0:
        return None
    return inner[i:end]


def _split_top(text, sep="&"):
    """Split on `sep` at brace depth 0; `\\&` and `\\\\` are not separators."""
    cells, depth, cur, i = [], 0, [], 0
    while i < len(text):
        ch = text[i]
        if ch == "\\" and i + 1 < len(text):
            nxt = text[i + 1]
            if nxt == "&":
                cur.append("\\&")
            elif nxt == "\\":
                cur.append("\\\\")
            else:
                cur.append(ch + nxt)
            i += 2
            continue
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
        if ch == sep and depth == 0:
            cells.append("".join(cur))
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    cells.append("".join(cur))
    return cells


def _split_rows(body):
    """Split a tabular body on `\\\\` into rows."""
    rows, cur, i = [], [], 0
    while i < len(body):
        if body.startswith("\\\\", i):
            rows.append("".join(cur))
            cur = []
            i += 2
            continue
        cur.append(body[i])
        i += 1
    tail = "".join(cur)
    if tail.strip():
        rows.append(tail)
    return rows


_RULE_RX = re.compile(r"\\(toprule|midrule|bottomrule|hline|cmidrule(?:\([^)]*\))?\{[^}]*\})")
_MULTICOL_RX = re.compile(r"\\multicolumn\s*\{")


def _row_cells(raw_row):
    """Return [(col, text, span)] for one row, col 1-based, `\\multicolumn` collapsed
    to one cell with its span."""
    raw_row = _RULE_RX.sub(" ", raw_row)
    out = []
    for idx, cell in enumerate(_split_top(raw_row)):
        cell = cell.strip()
        span = 1
        m = _MULTICOL_RX.match(cell)
        if m:
            i = m.end() - 1                      # at the '{' of {n}
            j = _consume_group(cell, i)
            span = int(cell[i + 1:j - 1].strip() or 1)
            while j < len(cell) and cell[j].isspace():
                j += 1
            if j < len(cell) and cell[j] == "{":
                j = _consume_group(cell, j)      # the alignment spec
            while j < len(cell) and cell[j].isspace():
                j += 1
            if j < len(cell) and cell[j] == "{":
                k = _consume_group(cell, j)
                cell = cell[j + 1:k - 1].strip()
        out.append((idx + 1, cell, span))
    return out


def _plain(text):
    """Normalised text with the LaTeX escapes of identifiers resolved."""
    n = _normalise_block(text)
    for bad, good in (("\\_", "_"), ("\\%", "%"), ("\\&", "&"), ("\\#", "#")):
        n = n.replace(bad, good)
    return n


def row_key(text):
    """The registry key for a row: its first cell, normalised, with the LaTeX
    escapes of identifiers resolved (`\\_` -> `_`, `\\%` -> `%`)."""
    return re.sub(r"\s+", " ", _plain(text)).strip()


def extract_tables(tex):
    """Every `table` float in the manuscript, in document order.

    Returns [{"label": str|None, "occurrence": int, "rows": [[(col, text, span)]]}]
    where `occurrence` is the 1-based index among floats sharing that label; the
    manuscript currently defines `tab:ladder` twice (a defect recorded in the run
    summary, not repaired here — repairing it would rename a published label)."""
    floats = []
    seen = {}
    for m in re.finditer(r"\\begin\{table\}(.*?)\\end\{table\}", tex, re.S):
        inner = m.group(1)
        lab = re.search(r"\\label\{(tab:[^}]*)\}", inner)
        label = lab.group(1) if lab else None
        body = _tabular_body(inner)
        if body is None:
            raise GateInputError(f"table float {label or '(no label)'} has no tabular body")
        rows = []
        for raw_row in _split_rows(body):
            cells = _row_cells(raw_row)
            if not any(c[1].strip() for c in cells):
                continue                         # a rule-only line, not a row
            rows.append(cells)
        occurrence = 1 + seen.get(label, 0)
        seen[label] = occurrence
        floats.append({"label": label, "occurrence": occurrence, "rows": rows})
    return floats


def _raw_value(pathspec, raws):
    """Resolve `<file-stem>:<derivation expression>` against that block's raw."""
    if isinstance(pathspec, dict):
        path = pathspec["path"]
        fmt = pathspec.get("fmt")
        scale = pathspec.get("scale")
    else:
        path, fmt, scale = pathspec, None, None
    if ":" not in path:
        raise GateInputError(f"raw binding {path!r} is not '<file>:<expression>'")
    stem, expr = path.split(":", 1)
    if stem not in raws:
        raise GateInputError(f"raw binding {path!r}: no data block named {stem!r}")
    value = evaluate(expr, raws[stem])
    return [[_fmt(v, fmt, scale) for v in _as_list(value)]], value


def _source_alternatives(source, metrics, raws):
    """All acceptable token sequences for one cell source.

    A source is either a metric id (optionally {"metric": id, "fmt": .., "scale": ..})
    or a raw pointer ("file:raw.path"). A metric contributes one alternative per
    rendered form, because the manuscript may print any of its declared renderings;
    with a fmt the value is formatted instead and there is exactly one alternative.
    """
    if isinstance(source, str) and ":" in source:
        return _raw_value(source, raws)
    if isinstance(source, dict) and "path" in source:
        return _raw_value(source, raws)
    if isinstance(source, dict):
        mid = source["metric"]
        fmt, scale = source.get("fmt"), source.get("scale")
    else:
        mid, fmt, scale = source, None, None
    if mid not in metrics:
        raise GateInputError(f"unknown metric id {mid!r} in data/tables.json")
    if fmt or scale is not None:
        value = metrics[mid]["value"]
        if isinstance(value, list):
            return [[_fmt(v, fmt, scale) for v in value]], value
        return [[_fmt(value, fmt, scale)]], value
    alts = []
    for render in metrics[mid]["renders"]:
        toks = numeric_tokens(render)
        if toks:
            alts.append(toks)
    return (alts or [[]]), metrics[mid]["value"]


def check_cell(spec, text, metrics, raws):
    """Return (status, detail) for one bound cell. status in {PASS, FAIL, EXEMPT}."""
    if "exempt" in spec:
        return "EXEMPT", spec["exempt"]
    if "metric" in spec and "tokens" not in spec and "raw" not in spec:
        mid = spec["metric"]
        if mid not in metrics:
            return "FAIL", f"unknown metric id {mid!r} in data/tables.json"
        cell_n = _normalise_block(text)
        renders = [_normalise_block(r) for r in metrics[mid]["renders"]]
        if "repeat" in spec:
            want = [" / ".join([r] * int(spec["repeat"])) for r in renders]
        else:
            want = renders
        if cell_n in want:
            return "PASS", mid
        return "FAIL", (f"cell reads {cell_n!r}; {mid} = {show(metrics[mid]['value'])} "
                        f"renders {want[0]!r}")

    cell_tokens = numeric_tokens(text)
    for ignore in spec.get("ignore") or []:
        if ignore not in cell_tokens:
            return "FAIL", f"the 'ignore' entry {ignore!r} is not in this cell"
    cell_tokens = [tok for tok in cell_tokens if tok not in (spec.get("ignore") or [])]
    seqs = [[]]
    for group in (spec.get("tokens") or [], spec.get("raw") or []):
        for source in group:
            opts, _value = _source_alternatives(source, metrics, raws)
            seqs = [s + o for s in seqs for o in opts]
    if spec.get("all_equal"):
        flat = [tok for seq in seqs for tok in seq]
        if len(set(flat)) != 1:
            return "FAIL", f"all_equal cell but the bound values differ: {sorted(set(flat))}"
        seqs = [[flat[0]]]
    for seq in seqs:
        if tokens_match(cell_tokens, seq):
            return "PASS", spec.get("why") or "tokens " + " ".join(seq)
    detail = (f"cell prints {cell_tokens}; registry expects "
              f"{' | '.join(' '.join(s) for s in seqs[:4])}")
    return "FAIL", detail


def metric_and_raw_maps():
    """(metrics, raws) exactly as run() builds them, for the self-test."""
    blocks = load_blocks()
    return metric_table(blocks), raw_blocks(blocks)


def check_tables(tex, tables_doc, metrics, raws):
    """PASS 4. Returns (rows, failures, counters)."""
    floats = extract_tables(tex)
    by_key = {}
    for f in floats:
        by_key.setdefault(f["label"], []).append(f)

    registered = tables_doc.get("tables") or []
    if not registered:
        raise GateInputError("data/tables.json declares no tables")
    # every float must be registered, and in the same multiplicity
    wanted = {}
    for entry in registered:
        wanted.setdefault(entry["label"], []).append(entry)

    rows, failures = [], []
    counters = {"floats": len(floats), "metric": 0, "tokens": 0, "raw": 0, "exempt": 0,
                "exempt_rows": 0, "cells": 0}
    for label, entries in sorted(wanted.items()):
        if label not in by_key:
            failures.append(f"tables: {label} is registered in data/tables.json but no such "
                            f"float exists in the manuscript")
        elif len(by_key[label]) < len(entries):
            failures.append(f"tables: {label} has {len(by_key[label])} float(s) in the "
                            f"manuscript but {len(entries)} registry entries")
    for label, found in by_key.items():
        if label is None:
            failures.append("tables: a table float has no \\label{tab:...}; it cannot be bound")
        elif label not in wanted:
            failures.append(f"tables: float {label} is not registered in data/tables.json")
        elif len(found) != len(wanted[label]):
            failures.append(f"tables: {label} appears {len(found)}x in the manuscript but the "
                            f"registry has {len(wanted[label])} entr(y/ies)")

    for entry in registered:
        label = entry["label"]
        spec_rows = entry.get("rows") or []
        occurrence = int(entry.get("occurrence", 1))
        name = label if occurrence == 1 else f"{label}#{occurrence}"
        found = by_key.get(label) or []
        if len(found) < occurrence:
            # A binding that binds nothing must fail. Otherwise a registry entry with a
            # stale `occurrence` silently drops its cells from the check and the gate stays
            # green while covering less of the table (found 2026-12-01).
            failures.append(
                f"{name}: registry entry {name} matches no float; the manuscript has "
                f"{len(found)} float(s) with that label, the entry asks for occurrence "
                f"{occurrence} -> {len(spec_rows)} cell(s) would go unchecked")
            rows.append((name, "-", "registry entry matches no float", "FAIL"))
            continue
        float_ = found[occurrence - 1]
        header = {c[0]: _plain(c[1]) for c in float_["rows"][0]}
        rows_by_key = {}
        for cells in float_["rows"][1:]:          # row 0 is the column header
            rows_by_key.setdefault(row_key(cells[0][1]), []).append(cells)
        spec_rows = entry.get("rows") or []
        seen_spec = set()
        for spec_row in spec_rows:
            key = spec_row["key"]
            if key in seen_spec:
                failures.append(f"{name}: duplicate registry row key {key!r}")
            seen_spec.add(key)
            if key not in rows_by_key:
                rows.append((f"{name}:{key}", "-", "row not found in the manuscript", "FAIL"))
                failures.append(f"{name}: row {key!r} is registered but not in the table")
                continue
            cells = rows_by_key[key].pop(0)
            colmap = {c[0]: c for c in cells}
            if spec_row.get("exempt_row"):
                rows.append((f"{name}:{key}", "-", "exempt row: " + spec_row["exempt_row"],
                             "EXEMPT"))
                counters["exempt_rows"] += 1
                continue
            bound = set()
            for spec in spec_row.get("cells") or []:
                col = int(spec["col"])
                bound.add(col)
                counters["cells"] += 1
                if col not in colmap:
                    rows.append((f"{name}:{key}:c{col}", "-", "no such column", "FAIL"))
                    failures.append(f"{name}: row {key!r} has no column {col}")
                    continue
                status, detail = check_cell(spec, colmap[col][1], metrics, raws)
                if status in ("PASS", "EXEMPT"):
                    kind = ("metric" if "metric" in spec and "tokens" not in spec
                            else "raw" if spec.get("raw") else "tokens")
                    counters["exempt" if status == "EXEMPT" else kind] += 1
                where = (f"{name} row {key!r} column {col} (header {header.get(col, '?')!r})")
                rows.append((f"{name}:{key}:c{col}", "-", detail, status))
                if status == "FAIL":
                    failures.append(f"{where}: {detail}")
            # an unregistered numeric cell is a number no check would have looked at
            for col, cell, span in cells:
                if col == 1 and span == 1:
                    continue                         # the row key, matched as a key
                if col in bound or span > 1 and col + span - 1 in bound:
                    continue
                if numeric_tokens(cell):
                    where = (f"{name} row {key!r} column {col} "
                             f"(header {header.get(col, '?')!r})")
                    rows.append((f"{name}:{key}:c{col}", "-",
                                 "unregistered cell carrying a number: "
                                 + _normalise_block(cell)[:70], "FAIL"))
                    failures.append(
                        f"{where} prints a number but has no data/tables.json entry: "
                        f"{_normalise_block(cell)[:90]!r}")
        for key, leftover in rows_by_key.items():
            if leftover:
                failures.append(f"{name}: the table has a row {key!r} that the registry "
                                f"does not bind")

    # a duplicated label is a manuscript defect the gate must make visible
    dups = {label: len(v) for label, v in by_key.items() if label and len(v) > 1}
    for label, n in sorted(dups.items()):
        rows.append((f"note:{label}", "-",
                     f"NOTE: label defined {n}x in the manuscript (LaTeX warns "
                     f"'multiply defined'); bound by occurrence", "NOTE"))
    return rows, failures, counters


# --------------------------------------------------------------------------- PASS 2b: registry
def check_registry(registry_doc, blocks):
    """PASS 2b. The manifest must list exactly the metric ids the data files define."""
    expected = registry_doc.get("ids")
    if not isinstance(expected, list) or not expected:
        raise GateInputError(f"{REGISTRY} has no 'ids' list")
    actual = [nid for _p, doc in blocks for nid in
              (n["id"] for n in doc.get("numbers", []))]
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    dupes = sorted({i for i in expected if expected.count(i) > 1})
    count_declared = registry_doc.get("count")
    detail = (f"declared {len(expected)}, data/ defines {len(actual)}, "
              f"{len(missing)} missing, {len(extra)} extra")
    failures = []
    if count_declared is not None and count_declared != len(expected):
        failures.append(f"registry: 'count' says {count_declared} but 'ids' lists "
                        f"{len(expected)}")
    for nid in missing:
        failures.append(f"registry: {nid} is in data/registry.json but no data file defines it")
    for nid in extra:
        failures.append(f"registry: {nid} is defined in data/ but absent from "
                        f"data/registry.json (add it, then regenerate the manifest)")
    for nid in dupes:
        failures.append(f"registry: {nid} is listed more than once")
    status = "FAIL" if failures else "PASS"
    return [("registry.json", "exact manifest", detail, status)], failures


# --------------------------------------------------------------------------- PASS 2c: README
# Numbers a README may quote that are not experiment results. Every entry is a token
# the gate would otherwise reject, with the reason it is legitimate. An entry that
# names a `metric` is a *re-spelling* of a registered number and is verified against
# the registry (a percentage of a fraction, a rounded form), so it cannot drift away
# from the data. The run summary counts exemptions, and an unused entry is printed as
# a note so the list cannot rot unnoticed.
README_EXEMPT = [
    {"tokens": ["17", "12"],
     "why": "publisher name '17 of 12 Research' — a proper noun, not a quantity"},
    {"tokens": ["2026"],
     "why": "publication year, in the date line and the revision line"},
    {"tokens": ["25"],
     "why": "page count of the built PDF — a property of the artefact, not a result"},
    {"tokens": ["001"],
     "why": "artefact numbering: 'Technical Reports 001-002', the sibling report line"},
    {"tokens": ["4.0"],
     "why": "licence identifier in 'CC BY 4.0'"},
    {"tokens": ["3.0", "5.0", "3.7", "12.8", "0.2"],
     "why": "the published Engram deltas quoted in \"The premise\" (MMLU +3.0, BBH +5.0, "
            "ARC-Challenge +3.7, HumanEval +3.0, multi-query NIAH +12.8, per-fact +0.2, "
            "arXiv:2601.07372): literature values, not measurements of this report, and "
            "deliberately not registered because they are not ours to derive"},
    {"tokens": ["299"],
     "why": "the count of registered measurements. It is not an experiment result but a "
            "property of the registry, and it is checked exactly rather than exempted in "
            "practice: PASS 2b fails unless data/registry.json lists exactly the ids "
            "defined in data/, so a stale 299 in the README would be caught the moment the "
            "registry changed"},
]


def _readme_prose(text):
    """Strip the parts of a README where digits are identifiers rather than prose:
    fenced code, inline code spans, markdown link targets, bare URLs, HTML comments."""
    text = re.sub(r"```.*?```", " ", text, flags=re.S)
    text = re.sub(r"`[^`\n]*`", " ", text)
    text = re.sub(r"\]\([^)]*\)", "] ", text)
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"<!--.*?-->", " ", text, flags=re.S)
    return text


def registered_token_set(metrics):
    """Every numeric token the README may print without an exemption: the tokens of
    all declared renderings, plus the integer values. A *re-spelling* of a registered
    number (a fraction printed as a percentage) is not admitted here — it is an
    explicit, verified exemption in README_EXEMPT, because a blanket percentage rule
    would admit numbers no reader could trace to a metric."""
    allowed = set()
    for m in metrics.values():
        for render in m["renders"]:
            allowed.update(numeric_tokens(render))
        for v in _as_list(m["value"]):
            if isinstance(v, bool):
                continue
            if isinstance(v, int):
                allowed.add(str(v))
    return allowed


def check_readme(text, metrics, name="README.md"):
    """PASS 2c. Returns (rows, failures, counters)."""
    allowed = registered_token_set(metrics)
    exempt, failures = {}, []
    for entry in README_EXEMPT:
        expected = None
        if entry.get("metric"):
            mid = entry["metric"]
            if mid not in metrics:
                raise GateInputError(f"README_EXEMPT names unknown metric {mid!r}")
            expected = _fmt(metrics[mid]["value"], entry.get("fmt"), entry.get("scale"))
            if [expected] != entry["tokens"]:
                failures.append(
                    f"readme: the exemption {entry['tokens']} is stale — the registry now "
                    f"renders {mid} as {expected!r}, so the README must say that or the "
                    f"exemption must be withdrawn")
        for tok in entry["tokens"]:
            exempt[tok] = (entry["why"], expected)
    prose = normalise(_readme_prose(text))
    tokens = numeric_tokens(prose)
    used = set()
    rows = []
    counters = {"tokens": len(tokens), "registered": 0, "exempt": 0}
    normalised_prose = _normalise_block(prose)
    for m in _TOKEN_RX.finditer(normalised_prose):
        tok = _clean_token(m.group(0))
        span = normalised_prose
        lo, hi = max(0, m.start() - 45), min(len(span), m.end() + 45)
        context = span[lo:hi].strip()
        if tok in allowed:
            counters["registered"] += 1
            rows.append((tok, "-", "registered", "PASS"))
        elif tok in exempt:
            why, expected = exempt[tok]
            used.add(tok)
            if expected is not None and expected != tok:
                rows.append((tok, "-", f"exemption out of date: the registry now renders "
                                       f"{expected!r}", "FAIL"))
                failures.append(
                    f"readme: {tok!r} is exempted as a re-spelling of a registered number, "
                    f"but the registry now renders it {expected!r} (in {name}: ...{context}...)")
            else:
                counters["exempt"] += 1
                rows.append((tok, "-", "exempt: " + why, "EXEMPT"))
        else:
            rows.append((tok, "-", f"unregistered number in README: ...{context}...", "FAIL"))
            failures.append(f"readme: the unregistered number {tok!r} appears in "
                            f"{name}: ...{context}...")
    for entry in README_EXEMPT:
        unused = [t for t in entry["tokens"] if t not in used]
        if unused:
            rows.append((f"note:{','.join(unused)}", "-",
                         "NOTE: README exemption not needed on this pass ("
                         + entry["why"][:60] + "); withdraw it or the number it guards is "
                         "unchecked", "NOTE"))
    return rows, failures, counters


# --------------------------------------------------------------------------- PASS 5: bibliography
def parse_bibitems(tex):
    """[(key, text)] for every \\bibitem in the manuscript, in order."""
    m = re.search(r"\\begin\{thebibliography\}.*?\\end\{thebibliography\}", tex, re.S)
    if not m:
        raise GateInputError("the manuscript has no thebibliography environment")
    body = m.group(0)
    parts = re.split(r"\\bibitem(?:\[[^\]]*\])?\{([^}]*)\}", body)
    out = []
    for i in range(1, len(parts) - 1, 2):
        out.append((parts[i].strip(), parts[i + 1]))
    return out


def _flatten(text):
    """Case- and punctuation-insensitive form for title/surname containment."""
    text = text.replace("\\url{", " ")
    text = text.replace("\\'", "").replace('\\"', "")
    n = _normalise_block(text).lower()
    return re.sub(r"[^a-z0-9 ]+", " ", n).replace("  ", " ")


def arxiv_metadata(arxiv_id, timeout=20):
    """Fetch one arXiv id and return (title, [author names]). Network, --online only."""
    import urllib.request
    import xml.etree.ElementTree as ET

    url = f"http://export.arxiv.org/api/query?id_list={arxiv_id}&max_results=1"
    with urllib.request.urlopen(url, timeout=timeout) as resp:   # noqa: S310 - fixed host
        payload = resp.read()
    ns = {"a": "http://www.w3.org/2005/Atom"}
    root = ET.fromstring(payload)
    entries = root.findall("a:entry", ns)
    if not entries:
        raise ValueError(f"arXiv returned no entry for {arxiv_id}")
    title = " ".join((entries[0].findtext("a:title", default="", namespaces=ns) or "").split())
    authors = []
    for a in entries[0].findall("a:author", ns):
        name = a.findtext("a:name", default="", namespaces=ns) or ""
        if name:
            authors.append(name.strip())
    return title, authors


def check_bibliography(tex, bib_doc, online=False, fetcher=arxiv_metadata):
    """PASS 5. Returns (rows, failures)."""
    works = bib_doc.get("works")
    if not isinstance(works, list) or not works:
        raise GateInputError(f"{BIBLIOGRAPHY} has no 'works' list")
    by_key = {}
    for w in works:
        if w["key"] in by_key:
            raise GateInputError(f"{BIBLIOGRAPHY} lists {w['key']!r} twice")
        by_key[w["key"]] = w
    items = parse_bibitems(tex)
    cited = {k for k, _ in items}
    rows, failures = [], []
    for key, raw_text in items:
        text = _flatten(raw_text)
        work = by_key.get(key)
        if work is None:
            rows.append((key, "-", "no entry in data/bibliography.json", "FAIL"))
            failures.append(f"bibliography: \\bibitem{{{key}}} has no verified entry in "
                            f"data/bibliography.json")
            continue
        problems = []
        for surname in work.get("authors") or []:
            if _flatten(surname) and _flatten(surname) not in text:
                problems.append(f"author {surname!r} not in the entry text")
        title = work.get("title") or ""
        if title and _flatten(title) not in text:
            problems.append(f"title {title!r} not in the entry text")
        year = work.get("year")
        if year and str(year) not in text:
            problems.append(f"year {year} not in the entry text")
        ident = work.get("arxiv_id")
        if ident and ident not in _normalise_block(raw_text):
            problems.append(f"arXiv id {ident} not in the entry text")
        url = work.get("repo")
        if url and url not in _normalise_block(raw_text).replace("\\url", " "):
            problems.append(f"repo {url} not in the entry text")
        if online and ident:
            try:
                got_title, got_authors = fetcher(ident)
            except Exception as exc:                     # noqa: BLE001 - report, do not crash
                problems.append(f"--online: fetch of {ident} failed: {exc!r}")
            else:
                fam = [_flatten(a.split()[-1]) for a in got_authors if a.split()]
                for surname in (work.get("authors") or [])[:3]:
                    if _flatten(surname) not in fam:
                        problems.append(f"--online: {ident} authors {got_authors[:3]} do not "
                                        f"include {surname!r}")
                if _flatten(got_title) != _flatten(title):
                    problems.append(f"--online: {ident} title is {got_title!r}, registry has "
                                    f"{title!r}")
        if problems:
            rows.append((key, ident or url or "-", "; ".join(problems), "FAIL"))
            failures.append(f"bibliography {key}: " + "; ".join(problems))
        else:
            rows.append((key, ident or url or "-",
                         "title, authors, year and identifier match", "PASS"))
    for key in sorted(set(by_key) - cited):
        rows.append((key, "-", "registered but not cited in the manuscript", "FAIL"))
        failures.append(f"bibliography: {key} is in data/bibliography.json but no \\bibitem "
                        f"cites it (orphan registry entry)")
    return rows, failures


# --------------------------------------------------------------------------- main passes
def load_blocks():
    files = sorted(p for p in DATA.glob("*.json") if p.name not in META_FILES)
    if not files:
        raise GateInputError(f"no data/*.json under {DATA}")
    out = []
    for path in files:
        out.append((path, load_json(path)))
    return out


def metric_table(blocks):
    """id -> {value, renders, block} for every registered number."""
    metrics = {}
    for path, doc in blocks:
        for num in doc.get("numbers", []):
            metrics[num["id"]] = {
                "value": num["value"],
                "renders": num.get("render") or [],
                "block": doc.get("block") or path.stem,
            }
    return metrics


def raw_blocks(blocks):
    return {doc.get("block") or path.stem: doc.get("raw", {}) for path, doc in blocks}


def _print_section(title, rows, quiet, width):
    if not quiet:
        print()
        print(f"{'result':6}  {title}")
        print(f"{'-'*6}  {'-'*40}")
    for name, extra, detail, status in rows:
        if quiet and status in ("PASS", "EXEMPT", "NOTE"):
            continue
        print(f"{status:6}  {name.ljust(width)}  {detail}")


def run(manuscript, quiet=False, readme_text=None, online=False, fetcher=arxiv_metadata,
        readme_name="README.md"):
    norm = normalise(manuscript)
    blocks = load_blocks()
    metrics = metric_table(blocks)
    raws = raw_blocks(blocks)
    rows, failures = [], []

    for path, doc in blocks:
        raw = doc.get("raw", {})
        for num in doc.get("numbers", []):
            nid = num["id"]
            value = num["value"]
            deriv = num.get("derivation")
            renders = num.get("render") or []
            # PASS 1 — recompute
            if deriv is None:
                rows.append((nid, show(value), "(no derivation)", "FAIL"))
                failures.append(f"{nid}: no derivation to recompute from")
                continue
            try:
                got = evaluate(deriv, raw)
            except Exception as exc:  # noqa: BLE001 - report, do not crash
                rows.append((nid, show(value), deriv, "FAIL"))
                failures.append(f"{nid}: derivation {deriv!r} raised {exc!r}")
                continue
            if not same(got, value):
                rows.append((nid, show(value), deriv, "FAIL"))
                failures.append(f"{nid}: data value {show(value)} != {deriv} = {show(got)}")
                continue
            # PASS 2 — render
            found = next((r for r in renders if normalise(r) in norm), None)
            if found is None:
                rows.append((nid, show(value), " | ".join(renders) or "(none)", "FAIL"))
                failures.append(
                    f"{nid}: none of {renders!r} appears in the manuscript (value {show(value)})"
                )
            else:
                rows.append((nid, show(value), found, "PASS"))

    reg_rows, reg_failures = check_registry(load_json(REGISTRY), blocks)
    failures += reg_failures

    readme_rows, readme_failures, readme_counts = [], [], {"tokens": 0, "registered": 0,
                                                           "exempt": 0}
    if readme_text is not None:
        readme_rows, readme_failures, readme_counts = check_readme(
            readme_text, metrics, name=readme_name)
        failures += readme_failures

    deny_rows = check_deny(norm)
    for entry_id, status, detail in deny_rows:
        if status == "FAIL":
            failures.append(f"deny-list {entry_id}: {detail}")

    table_rows, table_failures, table_counts = check_tables(
        manuscript, load_json(TABLES), metrics, raws)
    failures += table_failures

    bib_rows, bib_failures = check_bibliography(manuscript, load_json(BIBLIOGRAPHY),
                                                online=online, fetcher=fetcher)
    failures += bib_failures

    width = max((len(r[0]) for r in rows + reg_rows + readme_rows + deny_rows +
                 table_rows + bib_rows), default=10)
    if not quiet:
        print(f"{'result':6}  {'number id'.ljust(width)}  value / rendered form")
        print(f"{'-'*6}  {'-'*width}  {'-'*40}")
    for nid, val, rendered, status in rows:
        if quiet and status == "PASS":
            continue
        print(f"{status:6}  {nid.ljust(width)}  {val}   <- {rendered}")
    _print_section("PASS 2b  exact registry manifest (data/registry.json)", reg_rows, quiet, width)
    _print_section("PASS 2c  README coverage (numbers quoted must come from data/)",
                   readme_rows, quiet, width)
    _print_section("PASS 3  deny-list entry", deny_rows and
                   [(e, "", d, s) for e, s, d in deny_rows], quiet, width)
    _print_section("PASS 4  table cells (data/tables.json)", table_rows, quiet, width)
    _print_section("PASS 5  bibliography (data/bibliography.json)", bib_rows, quiet, width)

    n_pass = sum(1 for r in rows if r[3] == "PASS")
    print()
    print(f"numbers: {len(rows)} checked, {n_pass} PASS, {len(rows) - n_pass} FAIL")
    print(f"registry (PASS 2b): {reg_rows[0][2]}")
    if readme_text is not None:
        print(f"readme (PASS 2c): {readme_counts['tokens']} numeric tokens, "
              f"{readme_counts['registered']} registered, {readme_counts['exempt']} exempt, "
              f"{len(readme_failures)} FAIL")
    print(f"deny-list: {len(deny_rows)} entries, "
          f"{sum(1 for d in deny_rows if d[1] == 'PASS')} PASS")
    print(f"tables (PASS 4): {table_counts['floats']} float(s), {table_counts['cells']} cells "
          f"bound ({table_counts['metric']} exact metric, {table_counts['tokens']} token, "
          f"{table_counts['raw']} raw-field, {table_counts['exempt']} exempt), "
          f"{table_counts['exempt_rows']} rule row(s) exempt, {len(table_failures)} FAIL")
    print(f"bibliography (PASS 5): {len(bib_rows)} bibitem(s), "
          f"{sum(1 for r in bib_rows if r[3] == 'PASS')} PASS, {len(bib_failures)} FAIL")
    if failures:
        print(f"\nFAIL: {len(failures)} check(s) failed", file=sys.stderr)
        for f in failures:
            print(" -", f, file=sys.stderr)
        return 1
    note = ("PASS 4 binds every numeric table cell to its metric; PASS 5 binds every "
            "citation; PASS 2c binds every number the README quotes. ")
    print("OK: every registered number recomputes from data/ and renders in the manuscript; "
          "no dismissed claim appears; " + note)
    return 0


# --------------------------------------------------------------------------- self-test
SELF_TEST_CASES = [
    ("1{,}048{,}576", "1,048,576"),
    ("85.7\\%", "85.7%"),
    ("0.58\\, 0.14", "0.58 0.14"),
    ("$p = 0.63$", "p = 0.63"),
    ("$0.9842 \\pm 0.0092$", "0.9842 ± 0.0092"),
    ("\\textbf{52/337}", "52/337"),
    ("\u22120.0198", "-0.0198"),
    ("20 of 7\u2009123", "20 of 7 123"),
    ("\\tw{--require-env-match}", "--require-env-match"),
    ("leaving **32 facts**", "leaving 32 facts"),
]

TOKEN_TEST_CASES = [
    ("5/10", ["5/10"]),
    ("1.50 recipient tokens (p95 = 3)", ["1.50", "3"]),
    # a leading + is not significant (the table prints +0.02573, the render 0.02573)
    ("\\textbf{+0.02573} [+0.01690, +0.03432]", ["0.02573", "0.01690", "0.03432"]),
    ("99,092 / 99,092", ["99,092", "99,092"]),
    ("61,776/61,776", ["61,776/61,776"]),
    ("M5b-0, D-026, p95, MMLU-1000, NR-001", []),
    ("\\textbf{0.9975} (1.0, 1.0, 1.0, 1.0, 0.9875)",
     ["0.9975", "1.0", "1.0", "1.0", "1.0", "0.9875"]),
    ("10.7\\%", ["10.7"]),
    ("2{,}270", ["2,270"]),
]


DENY_SELF_TEST = [
    # (text, expected statuses keyed by entry id)
    ("The zeroed arm reached 52/337 on the measurement set.",
     {"voided.m5b2b.zeroed_at_real": "FAIL"}),
    ("The first matrix is void: real, permuted and zeroed trained into 52/337 for each.",
     {"voided.m5b2b.triple": "PASS"}),
    ("h_1 is a converged reference for the contrast.",
     {"retracted.h1_converged_reference": "FAIL"}),
    ("We retract the phrase converged reference: cos(h_1, h_R) = 0.101.",
     {"retracted.h1_converged_reference": "PASS"}),
    ("The zeroed arm reached 52/337; that run is invalid and must not be cited.",
     {"voided.m5b2b.zeroed_at_real": "PASS"}),
]

# The historical defect, verbatim: the kernel table printed the zeroed arm's fast_1
# as 0.10 while data/d027-kernelgen.json holds 0.2 and the prose says 0.20. PASS 2
# passed it because "0.20" (or "0.10") appeared elsewhere in the manuscript. PASS 4
# must fail it, naming the table, row and column.
HISTORICAL_DEFECT = {
    "cell_old": "\\tw{zeroed} & 5/10 & 0.20 & 0.658",
    "cell_new": "\\tw{zeroed} & 5/10 & 0.10 & 0.658",
    "label": "tab:kernelgen",
    "row": "zeroed",
    "col": 3,          # column 3 of that row: \\tw{fast\\_1}, the cell that was wrong
}


def _mutated_manuscript(tex):
    old, new = HISTORICAL_DEFECT["cell_old"], HISTORICAL_DEFECT["cell_new"]
    if tex.count(old) != 1:
        raise GateInputError(f"the historical-defect mutation anchor appears {tex.count(old)}x "
                             f"(expected 1): {old!r}")
    return tex.replace(old, new)


def self_test(manuscript_path=None):
    bad = 0
    for text, want in DENY_SELF_TEST:
        got = {k: v for k, v in ((r[0], r[1]) for r in check_deny(normalise(text)))}
        for entry_id, status in want.items():
            ok = got.get(entry_id) == status
            if not ok:
                bad += 1
            print(f"{'ok' if ok else 'MISMATCH':9} deny {entry_id} on {text!r} -> "
                  f"{got.get(entry_id)} (want {status})")
    for src, want in SELF_TEST_CASES:
        got = re.sub(r"\s+", " ", normalise(src)).strip()
        status = "ok" if got == want else "MISMATCH"
        if got != want:
            bad += 1
        print(f"{status:9} {src!r} -> {got!r} (want {want!r})")
    for src, want in TOKEN_TEST_CASES:
        got = numeric_tokens(src)
        status = "ok" if got == want else "MISMATCH"
        if got != want:
            bad += 1
        print(f"{status:9} tokens {src!r} -> {got!r} (want {want!r})")
    # derivation evaluation
    raw = {"a": {"b": [0.1, 0.2]}, "c": {"d: e": 4}}
    checks = [
        ("raw.a.b[1]", 0.2),
        ('raw.c["d: e"] / 2', 2.0),
        ("max(raw.a.b)", 0.2),
    ]
    for expr, want in checks:
        got = evaluate(expr, raw)
        ok = same(got, want)
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} {expr} -> {got!r} (want {want!r})")

    # table extraction on a synthetic float: header, \\multicolumn, \textbf, \tw
    synthetic = r"""
\begin{table}[t]
\centering
\begin{tabular}{lcc}
\toprule
arm & hits & p \\
\midrule
\tw{a\_b} & \textbf{5/10} & 0.10 \\
\multicolumn{2}{l}{paired: +0.25 [-0.1, 0.6]} & 0.63 \\
\bottomrule
\end{tabular}
\label{tab:synthetic}
\end{table}
"""
    floats = extract_tables(synthetic)
    got = (len(floats), floats[0]["label"], len(floats[0]["rows"]),
           [c[1] for c in floats[0]["rows"][1]],
           [(c[0], c[2]) for c in floats[0]["rows"][2]])
    want = (1, "tab:synthetic", 3, ["\\tw{a\\_b}", "\\textbf{5/10}", "0.10"],
            [(1, 2), (2, 1)])
    ok = got == want
    if not ok:
        bad += 1
    print(f"{'ok' if ok else 'MISMATCH':9} table extraction -> {got!r} (want {want!r})")

    # token matching: order and coverage
    match_cases = [
        ((numeric_tokens("0.20"), ["0.20"]), True),
        ((numeric_tokens("0.10"), ["0.20"]), False),           # the cell defect
        ((numeric_tokens("4.51698 / 4.54548"), ["4.51698", "4.54548"]), True),
        ((numeric_tokens("4.54548 / 4.51698"), ["4.51698", "4.54548"]), False),  # swapped
        ((numeric_tokens("0.20 and 0.10"), ["0.20"]), False),  # extra number in the cell
    ]
    for (got_tokens, want_tokens), want_ok in match_cases:
        got_ok = tokens_match(got_tokens, want_tokens)
        ok = got_ok == want_ok
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} tokens_match {got_tokens} vs {want_tokens} -> "
              f"{got_ok} (want {want_ok})")

    # PASS 4 regression on the real manuscript: clean passes, the historical defect fails
    path = Path(manuscript_path or DEFAULT_MANUSCRIPT)
    if not path.exists():
        raise GateInputError(f"--self-test needs the manuscript for the mutation regression; "
                             f"not found at {path} (pass --manuscript PATH)")
    else:
        tex = path.read_text(encoding="utf-8", errors="replace")
        blocks = load_blocks()
        metrics = metric_table(blocks)
        raws = raw_blocks(blocks)
        tables_doc = load_json(TABLES)
        _rows, clean_failures, _counts = check_tables(tex, tables_doc, metrics, raws)
        ok = not clean_failures
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 4 on the published manuscript: "
              f"{len(clean_failures)} failure(s) (want 0)"
              + ("" if ok else f" {clean_failures[:2]}"))
        mutated = _mutated_manuscript(tex)
        rows, failures, _counts = check_tables(mutated, tables_doc, metrics, raws)
        want_frag = f"{HISTORICAL_DEFECT['label']} row {HISTORICAL_DEFECT['row']!r} " \
                    f"column {HISTORICAL_DEFECT['col']}"
        hit = [f for f in failures if want_frag in f]
        ok = bool(hit) and "0.10" in hit[0] and "0.20" in hit[0]
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} historical defect (kernelgen zeroed fast_1 "
              f"0.20 -> 0.10) FAILS: {hit[0] if hit else failures[:3]}")
        # the same mutation must be invisible to PASS 2 alone, which is why it was missed
        norm = normalise(mutated)
        visible = any(normalise(r) in norm for r in metrics["d027p2.zeroed_fast1"]["renders"])
        ok = visible
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 2 alone still green on the defect "
              f"(renders {metrics['d027p2.zeroed_fast1']['renders']} found elsewhere): {visible}")

        # PASS 2c: a README that quotes a number the registry does not hold must fail
        readme_bad = "the graft reaches **0.30** of the items"
        _r, rm_failures, _c = check_readme(readme_bad, metrics)
        ok = any("0.30" in f for f in rm_failures)
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 2c rejects an unregistered README number: "
              f"{rm_failures[:1]}")
        # and a registered one passes
        _r, rm_failures, _c = check_readme("the real arm reaches **0.1543** of 337 items",
                                          metrics)
        ok = not rm_failures
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 2c accepts a registered README number: "
              f"{rm_failures}")
        # a re-spelled README exemption that drifts from the registry must fail.
        # The exemption is injected for this check only: once the percentage renderings were
        # registered, no *live* exemption of this kind remained, and a test bound to one would
        # have gone quiet when that exemption was withdrawn (found 2026-12-01).
        probe = {"tokens": ["25.5"], "metric": "d026.real", "scale": 100, "fmt": "%.1f",
                 "why": "self-test probe"}
        README_EXEMPT.append(probe)
        try:
            drifted = {k: dict(v) for k, v in metrics.items()}
            drifted["d026.real"] = {**drifted["d026.real"], "value": 0.26}
            _r, drift_failures, _c = check_readme("the real arm reaches 25.5 % of phrasings",
                                                  drifted)
        finally:
            README_EXEMPT.remove(probe)
        ok = any("stale" in f or "out of date" in f for f in drift_failures)
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 2c fails when a verified exemption drifts "
              f"from the registry: {drift_failures[:1]}")
        # PASS 5: deleting a bibitem must fail
        bib_doc = load_json(BIBLIOGRAPHY)
        cut = tex.replace("\\bibitem{melt}", "\\bibitem{melt-renamed}")
        _r, bib_failures = check_bibliography(cut, bib_doc)
        ok = any("melt" in f for f in bib_failures)
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 5 fails on a deleted bibitem: "
              f"{bib_failures[:1]}")
        _r, bib_failures = check_bibliography(tex, bib_doc)
        ok = not bib_failures
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 5 on the published manuscript: "
              f"{len(bib_failures)} failure(s) (want 0)")
        # PASS 2b: dropping an id from the manifest must fail
        reg = load_json(REGISTRY)
        trimmed = {"ids": reg["ids"][:-1], "count": reg["count"]}
        _r, reg_failures = check_registry(trimmed, blocks)
        want_id = reg["ids"][-1]
        ok = any(want_id in f for f in reg_failures)
        if not ok:
            bad += 1
        print(f"{'ok' if ok else 'MISMATCH':9} PASS 2b fails on a missing registry id "
              f"({want_id}): {reg_failures[:1]}")

    # PASS 4: a table binding whose occurrence matches nothing must fail, otherwise a
    # stale occurrence silently drops its cells from the check (closed 2026-12-01).
    doc = load_json(TABLES)
    for entry in doc["tables"]:
        if entry["label"] == "tab:recon":
            entry["occurrence"] = 7
    _rows, tbl_failures, _c = check_tables(
        DEFAULT_MANUSCRIPT.read_text(), doc, *metric_and_raw_maps())
    ok = any("matches no float" in f for f in tbl_failures)
    bad += 0 if ok else 1
    print(f"{'ok' if ok else 'MISMATCH':9} PASS 4 fails a binding that matches no float: "
          f"{tbl_failures[:1]}")

    print("self-test:", "OK" if bad == 0 else f"{bad} MISMATCH(ES)")
    return 0 if bad == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manuscript", default=str(DEFAULT_MANUSCRIPT),
                    help="manuscript to check (default: paper/REPORT-NR-001-v1.tex)")
    ap.add_argument("--readme", default=str(DEFAULT_README),
                    help="README to check for unregistered numbers (default: README.md)")
    ap.add_argument("--quiet", action="store_true", help="print only failures")
    ap.add_argument("--online", action="store_true",
                    help="re-fetch every arXiv id in data/bibliography.json and compare "
                         "title and author surnames (network; off by default)")
    ap.add_argument("--self-test", action="store_true",
                    help="run the normaliser, token, table, mutation, README and "
                         "bibliography unit checks and exit")
    args = ap.parse_args(argv)

    def resolve(p):
        path = Path(p)
        if path.is_absolute():
            return path
        candidate = Path.cwd() / path
        return candidate if candidate.exists() else (ROOT / path)

    manuscript = resolve(args.manuscript)
    readme = resolve(args.readme)

    try:
        if args.self_test:
            return self_test(manuscript)
        if not manuscript.exists():
            print(f"check_numbers: manuscript not found: {manuscript}", file=sys.stderr)
            print("check_numbers: pass --manuscript PATH (the manuscript is written by the "
                  "controller at paper/REPORT-NR-001-v1.tex)", file=sys.stderr)
            return 2
        readme_text = None
        if readme.exists():
            readme_text = readme.read_text(encoding="utf-8", errors="replace")
        else:
            print(f"check_numbers: README not found: {readme}", file=sys.stderr)
            print("check_numbers: pass --readme PATH (default README.md at the repository "
                  "root)", file=sys.stderr)
            return 2
        return run(manuscript.read_text(encoding="utf-8", errors="replace"),
                   quiet=args.quiet, readme_text=readme_text, online=args.online,
                   readme_name=str(readme))
    except GateInputError as exc:
        print(f"check_numbers: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())