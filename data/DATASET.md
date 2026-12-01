# Dataset — Negative Results NR-001

Every number in `paper/REPORT-NR-001-v1.tex` that the manuscript *rests on* is
registered in this directory and asserted by `bin/check_numbers.py`. Nothing here is a
copy of a raw model output, a weight, a transcript or a corpus; this directory carries
**measured numbers and their provenance**, not the artefacts that produced them.

    $ python3 bin/check_numbers.py --manuscript paper/REPORT-NR-001-v1.tex

Each `*.json` file in this directory is one of two things: an **experiment block** (the
`raw` + `numbers` shape described below) or one of the **three gate registries**
(`registry.json`, `tables.json`, `bibliography.json`), which bind the blocks to the
manuscript and to the literature and carry no `numbers` of their own. Every number in
a block has four fields:

| field | what it is |
|---|---|
| `id` | stable name, `block.name`; the gate prints it |
| `value` | the number, at the precision the receipt gives it |
| `derivation` | a Python expression over that file's `raw` block. `bin/check_numbers.py` evaluates it and **fails if it does not equal `value`** |
| `render` | the literal form(s) the manuscript may print. The gate **fails if none appears** in the normalised manuscript |

`raw` holds the receipt's own field names and values, so a reader can diff a `raw`
block against the receipt without running anything. `source` names the originating
receipt and its **sha256**, taken at read time on 2026-12-01.

Receipt paths are relative to the Project Mnemosyne repository
(`engram-transplant`), which is **not** published here. The digests are what let a
reader who does have that repository confirm the exact bytes these numbers came from:
all of them were re-hashed on 2026-12-01 and matched the digests published in the
programme draft's own receipt appendix, which is an independent check that the
receipts have not moved since the draft was written.

## The eleven blocks

| file | numbers | what it is | derives from |
|---|---|---|---|
| `m5a.json` | 23 | The positive control: a table built for the recipient, read by a trained reader. Gate-4 margin, Gate-5 recall, Gate-6 retention, the table's geometry, the reader's size, Gate-3 training, the leak scan. | `m5a/matrix/gate4_verdict.json`, `gate5_verdict.json`, `m5a/receipts/gate6_seed7.json`, `gate3.json`, `leak_scan.json`, and the table layout recorded in `d026/matrix/results.json → plan.receipt.table` |
| `m5b0.json` | 10 | One head, order 2. The content effect on held-out NLL and the capacity controls beside it. | `m5b0/matrix/verdict.json` |
| `m5b1.json` | 11 | Three heads, one per n-gram order; the head count unconfounded from order. | `m5b1/matrix/verdict.json` |
| `m5b2a.json` | 9 | Attribution: layer 1 vs layer 14 vs block swap. The two pre-registered conditions and the block-swap-vs-permuted diagnostic. | `m5b2a/matrix/verdict.json`, `m5b2a/address_layer_diff.json` (0 of 140,820 addresses agree) |
| `m5b2b.json` | 40 | Eight heads, PopQA factual recall. Five arm means and per-seed values, the four paired margins and their intervals, the screen funnel, the tercile behaviour, the run cost. | `m5b2b/matrix/verdict.json`, `m5b2b/matrix/run_metrics.json` (per-run wall clock), `tests/data/popqa_popqa/fixture.json` (the one-token funnel) |
| `d026.json` | 42 | Real facts written from text by gradient over a coverage corpus: recall, both controls, the frame × coverage partition, the write's NLL descent, Gate-6 retention, the per-fact breakdown. | `d026/matrix/verdict.json`, `results.json`, `report.json` (fact-clustered interval) |
| `d027-knowledge.json` | 44 | The same write on a second domain (gfx1151/ROCm kernel facts): recall, controls, frames, cells, the base-ignorance screen, the answer-token histogram, per-domain novel-frame recall. | `d027/knowledge/verdict.json`, `results.json`, `screen.json`, `report_fact_clustered.json`, `corpus_tokenized.receipt.json` |
| `d027-kernelgen.json` | 28 | 50 generated HIP kernels, five arms: correctness, `fast_1`, median speedup, stage-A delivery, the 20-of-7,123 injection census, the 24.0-nat deposit probe, and two counts scanned from the kernels themselves. | `d027/kernelgen/verdict.json`, `results.json`, `consult.json`, `probes/probe4.log`, and a scan of the 50 generated `*.py` files |
| `d028.json` | 50 | Four broad benchmark blocks, three arms: accuracies, per-block deltas and exact McNemar p, the composites, the injection census, and the wiring gate. | `d028/host/verdict.json`, `results.json`, `gate.json` |
| `donor.json` | 26 | The donor acquisition battery: row counts, addressing occupancy against the uniform null, row non-degeneracy, τ per n-gram order, dequantisation checks, sabotage-audit shape, and the cross-tokenizer addressing results. | `donor/m3b1_battery.json`, `alignment_probe.json` |
| `programme.json` | 16 | The recipient's architecture constants, the donor's size, the pre-registration record count, and the graft's fixed parameters. | `m4/receipts/gate0_manifest.json`, `m5b2b/run.log`, `m5a/receipts/leak_scan.json`, `docs/DECISIONS.md`, `research/DONOR-MECHANISM.md`, `AGENTS.md` |

**Total: 299 registered numbers.** `bin/check_numbers.py` PASS 2b compares the ids the
blocks define against `registry.json`, the exact manifest of those 299 ids: a missing
id, a renamed id or a silently added id each fail the build, so a truncated or missing
`data/` file cannot pass as a green gate.

## The three gate registries

These three files are not experiment blocks. They are the registries that bind the
blocks to the manuscript and to the literature, and each one is checked by its own pass.

| file | checked by | what it is | how it was made |
|---|---|---|---|
| `registry.json` | PASS 2b | The exact manifest: `count` plus the sorted list of all 299 metric ids. | Generated, never hand-typed: `python3 bin/gen_registry.py` writes it from `data/*.json`; `python3 bin/gen_registry.py --check` fails if it is stale. |
| `tables.json` | PASS 4 | Cell-by-cell binding of every float table in `paper/REPORT-NR-001-v1.tex` to the metric ids, the receipt fields in `raw`, or a documented exemption. 13 floats, 71 data rows, 118 cells. The schema is documented in the file's `_schema_doc`. | Read out of the manuscript: every label, row key, column index and cell kind comes from the `.tex` as built (`data/tables.json` was filled from the same extraction code the gate runs, not from memory), and each binding names the metric id whose rendering the cell must print. A cell that prints a number and has no entry fails the gate, so the registry is exhaustive rather than selective. |
| `bibliography.json` | PASS 5 | For every `\bibitem` in the manuscript: the verified arXiv id or repository URL, the title, the first three author surnames and the year, plus a provenance note. The fifteen arXiv entries are the ones the API returned on 2026-12-01 and are recorded verbatim in `docs/LITERATURE-VERIFICATION.md`; the nine repository/dataset works are resolved from the URLs the bibitem itself prints, and a field the bibitem does not state is left empty rather than guessed. | `--online` re-fetches each arXiv id and compares title and surnames; it is off by default so a fresh clone works offline. |

The reason `tables.json` exists is entry 6 of `docs/CORRECTIONS-LOG.md`: PASS 2 proves a
number appears *somewhere* in the manuscript, which is how a kernel table printed the
zeroed arm's `fast_1` as 0.10 while the data said 0.20 and the prose said 0.20. PASS 4
proves the number appears in the right cell, and `--self-test` reproduces that exact
defect against the current manuscript and requires the gate to fail it.

## Three numbers that needed a second source, recorded rather than smoothed

1. **The M5b-2b run cost (10.16 h).** Two receipts give different totals for the same
   15 runs: `matrix/run_metrics.json` sums `wall_seconds_total` to **36,568.5 s =
   10.158 h**, and `matrix/manifest.json` sums its own `wall_seconds` field to
   **36,831.1 s = 10.231 h**. The manuscript states 10.16 h, which is the
   `run_metrics` total (the per-run totals including evaluation). The manifest figure
   is a different accounting of the same runs, not a contradiction; both are recorded
   here so a reader can see which one the paper quotes.
2. **The 0-of-50 and 45-of-50 kernel counts.** These come from a scan of the 50
   generated kernels, not from a verdict field. The scan was:
   ```sh
   cd research/evidence/d027/kernelgen
   python3 - <<'EOF'
   import glob, re
   files = [f for f in glob.glob('*/*.py') if '/probes/' not in f]
   print(len(files),                                            # 50 kernels
         sum(1 for f in files if '__shared__' in open(f).read()),   #  0
         sum(1 for f in files if re.search(r'block_size\s*=\s*256', open(f).read())))  # 45
   EOF
   ```
   Result: `50 0 45`. The kernels are **not** redistributed (they are generated code
   that echoes the fixture and the one-shot), so the gate asserts the frozen counts
   against the manuscript and cannot re-scan them from a clone. That is a limit of this
   dataset, stated rather than hidden.
3. **The 33,792,232,320 bytes of resident fp8 rows.** Stored as the receipt's byte
   count and cross-checkable as `128,000,880 rows × 264 B` (256 fp8 bytes + 8 scale
   bytes). The rows are the contiguous block `[0, 128,000,880)` of layer 1, heads 0–7.

## Redaction

Applied to every file in this directory before it was written:

| what | how |
|---|---|
| absolute home paths | none present. Receipt paths are repository-relative; the two receipts that record a container-internal artifact path are quoted only for their numbers, never for their path fields |
| LAN addresses | none present |
| fleet host names | removed. No file in this directory names a machine. Where a number came from a host, the provenance is carried by the receipt path and digest only; the manuscript renders the same provenance as **local-gpu** (the training host), **local-host** (the serving host) and **local-model-host** (the model artifact) |
| ports and service names | not present |
| operator identity | the author's professional address appears in `CITATION.cff` and the manuscript front matter only, by house style; no other personal identifier appears |
| credentials | none present |

`docs/SECURITY-AUDIT.md` records the scan that was run over this tree and what it
cannot see.

## What is deliberately not published

- **The fixtures.** The M5a synthetic fact table, the D-026 and D-027 corpora, the
  PopQA-derived fixture, the MMLU/ARC/HumanEval/Lean fixtures and the KernelBench task
  set. The D-026 and D-027 corpora are first-party but they contain answers; the PopQA
  fixture is derived from a dataset whose card declares no licence field, so only the
  derived counts ship (1,471 eligible of 14,267, 892 screened, 452 kept, 337
  measurement). The manuscript reports what the fixtures *did*, not what they contain.
- **Weights, adapters, readers and tables.** Including the trained reader checkpoints
  (their sha256 values are in the receipts) and the written row sets.
- **Generated kernels and completions.** 50 HIP kernels and every benchmark completion
  are excluded; the scored outcomes ship as counts.
- **Raw transcripts and session logs.** None are used by this report.
- **The receipts themselves.** They live in the programme repository and are named here
  by path and sha256. Copying them would have required copying the fields this dataset
  exists to redact.
- **Prose-only numbers.** A number that appears in the manuscript's running text but is
  not part of a headline claim — a count of pre-registration records in a sentence, an
  incidental ratio — is not registered, because registering it would pin prose that a
  copy-edit may legitimately change. The gate's job is the claims, not every digit.
  This exemption covers prose only: a number in a **table cell** is bound in
  `tables.json` (or carries a documented exemption) or the gate fails.
  Two specific numbers fall in this class and are stated **only** in the programme's
  research notes, not in this dataset: the 136-of-432 phrasings rejected by the D-027
  standalone-space-token convention, and the 6 facts with 5–13-token answers removed
  before the write. If the manuscript quotes either, it is quoting a research note, and
  the gate will not catch a typo in it. That is a stated gap, not an oversight.
- **Any number the manuscript does not print.** A registered number that no longer
  appears in the manuscript fails the gate, which is how this directory stays honest as
  the manuscript is edited: the two move together or the build breaks.

## Invariants the gate enforces

1. Every registered number equals its own `derivation` over `raw`.
2. Every registered number appears in the manuscript in one of its declared rendered
   forms, after normalisation for `{,}`, `\%`, `\,`, `$…$`, `\pm`, `\textbf{}`, the
   Unicode minus, thin spaces, markdown code spans and bold, and line breaks inside a
   paragraph.
3. No withdrawn or superseded claim appears, subject to the correction-context rule:
   the six deny-list entries may appear only in a paragraph that also names the defect
   (`void`, `invalid`, `withdrawn`, `retract*`, `bug`, `defect`, `must not be cited`).
4. `registry.json` and the ids defined in `data/*.json` are the same set, in both
   directions (PASS 2b).
5. Every float table in the manuscript is registered in `tables.json` at the same
   multiplicity, every one of its data rows is bound, every bound cell prints the
   number its metric renders, and no unregistered cell prints a number (PASS 4).
6. Every `\bibitem` has a `bibliography.json` entry whose title, first three author
   surnames, year and identifier appear in the entry text, and every entry is cited —
   an orphan registry entry fails (PASS 5).
7. Every numeric token in `README.md` is a rendering (or an integer value) of a
   registered number, or an entry in the `README_EXEMPT` allow-list in
   `bin/check_numbers.py`. An exemption that names a metric is verified against the
   registry, so a re-spelled number cannot drift; an unused exemption is printed as a
   note (PASS 2c).
8. `bin/check_numbers.py --self-test` exercises the normaliser, the derivation
   evaluator, the numeric tokeniser, the table extractor, the deny list and the
   README and bibliography passes — including a mutation of the real manuscript that
   restores the historical `fast_1` cell (0.20 → 0.10), which PASS 4 must fail and
   which PASS 2 alone still passes.

### What the gate cannot catch, stated rather than implied

Two different weaknesses remain, and they are not the same size.

**Inside a table, the substring weakness is closed.** PASS 4 reads each cell and
compares it with the metric it is bound to, so the twelve occurrences of 0.2551 in D-026
are now checked where they sit: the recall cell, the per-seed cell, the margin cell and
the CI cell are each bound, and a corrupted one fails with the label, row key, column
and both values named. The same is true of every other numeric cell in all 13 floats: 118 cells are bound, 10 of
them by a documented per-cell exemption (rule text, a verdict word, a fraction a
registered rendering cannot express) and 3 whole rule rows are exempted for the same
reason. The run summary counts both.

**In running prose, every occurrence is still a substring test.** PASS 2 proves that the
manuscript prints the registered number somewhere; a value repeated in paragraphs — a
number quoted in the abstract, again in a section, again in the conclusion — passes as
long as one occurrence is intact. This was tested before PASS 4 existed: renaming one
of twelve occurrences left the gate green, while removing the only occurrence of
`+0.9842` failed it. Prose is not cell-bounded, so the mitigation there is still review
plus the deny list plus the receipt digest in `data/`. A gate that claimed more than
this would be lying about what it does.
## What PASS 2c does not do (README binding)

PASS 2c establishes that **every number the README prints exists in the registry**. It does not
establish that a number is used in the **right context**: a claim could quote a registered value that
belongs to a different metric and pass, because the check is per-token, not per-sentence-to-metric.

Cell-level context binding exists for the manuscript's tables (`data/tables.json`, PASS 4), where each
number is bound to a metric id and a named row and column. The README has no equivalent, and adding one
means writing the prose claims and their metric ids into a registry by hand:

```json
{"claim": "pretrained memory did not transfer factual recall",
 "metric": "m5b2b.margin_permuted", "renders": ["+0.0020"], "context": "PopQA, 337 items, 3 seeds"}
```

That is the right next step for this gate and it is **not done**. Until it is, treat PASS 2c as a
typo-and-drift check on the README, not a semantic one. An external reader found a misused number that
the manuscript table check would have caught and the README check would not.
