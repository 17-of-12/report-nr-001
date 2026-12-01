#!/usr/bin/env python3
"""check_numbers.py — the number gate for 17 of 12 Research Negative Results NR-001.

What it does, in three independent passes over `data/*.json`:

  PASS 1  recompute   Every number in `data/` carries a `derivation`: a Python
                      expression over that file's `raw` block (dotted attribute
                      access and indexing both work). The script evaluates it and
                      asserts it equals the stored `value`. This catches a value
                      that was transcribed wrongly out of the receipt.
  PASS 2  render      Every number carries `render`: the literal form(s) the
                      manuscript is allowed to print. The manuscript is normalised
                      (see `normalise`) and each form must appear as a substring.
                      This catches a number that was dropped, or changed in the
                      prose after the data file was frozen.
  PASS 3  deny        A deny-list of withdrawn and superseded claims. Each entry is
                      a regex. An entry whose `scope` is "correction_ok" is allowed
                      to appear only in a paragraph that also names the defect
                      (VOID / invalid / withdrawn / retracted / bug / defect …), so
                      a corrections section may describe a void while a results
                      paragraph may not quote it as evidence.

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

Fresh-clone contract
--------------------
    python3 bin/check_numbers.py                        # paper/REPORT-NR-001-v1.tex
    python3 bin/check_numbers.py --manuscript PATH
    python3 bin/check_numbers.py --self-test            # normaliser + derivation unit checks

Standard library only. Exit 0 iff every pass succeeds; exit 1 on any FAIL; exit 2
if the manuscript or a data file is missing or unparseable.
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


# --------------------------------------------------------------------------- main passes
def load_blocks():
    files = sorted(DATA.glob("*.json"))
    if not files:
        print(f"check_numbers: no data/*.json under {DATA}", file=sys.stderr)
        sys.exit(2)
    out = []
    for path in files:
        try:
            out.append((path, json.loads(path.read_text())))
        except json.JSONDecodeError as exc:
            print(f"check_numbers: {path.name} is not valid JSON: {exc}", file=sys.stderr)
            sys.exit(2)
    return out


def run(manuscript, quiet=False):
    norm = normalise(manuscript)
    blocks = load_blocks()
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

    deny_rows = check_deny(norm)
    for entry_id, status, detail in deny_rows:
        if status == "FAIL":
            failures.append(f"deny-list {entry_id}: {detail}")

    # PASS 2b — the manuscript must not be empty of numbers
    if len(rows) < 50:
        failures.append(f"only {len(rows)} numbers registered; expected the full registry")

    width = max((len(r[0]) for r in rows), default=10)
    if not quiet:
        print(f"{'result':6}  {'number id'.ljust(width)}  value / rendered form")
        print(f"{'-'*6}  {'-'*width}  {'-'*40}")
    for nid, val, rendered, status in rows:
        if quiet and status == "PASS":
            continue
        print(f"{status:6}  {nid.ljust(width)}  {val}   <- {rendered}")
    if not quiet:
        print()
        print(f"{'result':6}  deny-list entry")
        print(f"{'-'*6}  {'-'*40}")
    for entry_id, status, detail in deny_rows:
        if quiet and status == "PASS":
            continue
        print(f"{status:6}  {entry_id.ljust(width)}  {detail}")

    n_pass = sum(1 for r in rows if r[3] == "PASS")
    print()
    print(f"numbers: {len(rows)} checked, {n_pass} PASS, {len(rows) - n_pass} FAIL")
    print(f"deny-list: {len(deny_rows)} entries, "
          f"{sum(1 for d in deny_rows if d[1] == 'PASS')} PASS")
    if failures:
        print(f"\nFAIL: {len(failures)} check(s) failed", file=sys.stderr)
        for f in failures:
            print(" -", f, file=sys.stderr)
        return 1
    print("OK: every registered number recomputes from data/ and renders in the manuscript; "
          "no dismissed claim appears.")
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


def self_test():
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
    print("self-test:", "OK" if bad == 0 else f"{bad} MISMATCH(ES)")
    return 0 if bad == 0 else 1


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--manuscript", default=str(DEFAULT_MANUSCRIPT),
                    help="manuscript to check (default: paper/REPORT-NR-001-v1.tex)")
    ap.add_argument("--quiet", action="store_true", help="print only failures")
    ap.add_argument("--self-test", action="store_true",
                    help="run the normaliser and derivation unit checks and exit")
    args = ap.parse_args(argv)

    if args.self_test:
        return self_test()

    path = Path(args.manuscript)
    if not path.is_absolute():
        candidate = (Path.cwd() / path)
        path = candidate if candidate.exists() else (ROOT / path)
    if not path.exists():
        print(f"check_numbers: manuscript not found: {path}", file=sys.stderr)
        print("check_numbers: pass --manuscript PATH (the manuscript is written by the "
              "controller at paper/REPORT-NR-001-v1.tex)", file=sys.stderr)
        return 2
    return run(path.read_text(encoding="utf-8", errors="replace"), quiet=args.quiet)


if __name__ == "__main__":
    sys.exit(main())