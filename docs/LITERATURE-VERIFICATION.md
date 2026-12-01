# Literature verification — NR-001

Run 2026-12-01 against `http://export.arxiv.org/api/query?id_list=…` (one batched
request, 15 identifiers) and the GitHub REST API v3 for the three non-arXiv
repositories. This file records **what each identifier actually returns**, not what
the manuscript says it returns. A title that differs from the manuscript's claim is a
retraction; none was needed on this pass.

## Method

```sh
IDS="2601.07372,2610.35985,2605.20948,2608.17050,2607.29065,2610.31125,\
2610.14921,2610.10533,2606.19172,2611.34762,2609.29269,2610.02185,\
2502.01600,2605.07721,2502.10517"
curl -sL "http://export.arxiv.org/api/query?id_list=${IDS}&max_results=20" -o arxiv.xml
```

The response (39,113 bytes) contains **15 `entry` elements, one per requested
identifier**, no missing entries and no substitutes. Titles below are the `title`
element with whitespace collapsed; dates are `published`; author counts are
`entry/author` elements.

## arXiv identifiers

| # | id (returned version) | published | title as returned | authors | what the manuscript calls it |
|---|---|---|---|---|---|
| 1 | 2601.07372v2 | 2026-01-12 | Conditional Memory via Scalable Lookup: A New Axis of Sparsity for Large Language Models | Xin Cheng et al. (21) | Engram primary |
| 2 | 2610.35985v2 | 2026-10-26 | Let the Gate Decide: Per-Lookup Precision for Quantized Conditional Memory in LLMs | Tianqi Chen et al. (7) | GateRQ |
| 3 | 2605.20948v1 | 2026-05-20 | Memory Grafting: Scaling Language Model Pre-training via Offline Conditional Memory | Runxi Cheng et al. (10) | Memory Grafting |
| 4 | 2608.17050v6 | 2026-08-17 | Frozen Memory Is Not Enough: Rethinking External Memory as Extraction | Mingyuan Li et al. (4) | Frozen Memory Is Not Enough (R1) |
| 5 | 2607.29065v1 | 2026-07-31 | Tokenizer-Agnostic Engram Module | Jia Peng Lim et al. (2) | Tokenizer-Agnostic Engram |
| 6 | 2610.31125v1 | 2026-10-22 | Delta N-gram: Forward-Only Continual Writing into a Language Model's Native N-gram Memory | Hao Wu (1) | Delta N-gram |
| 7 | 2610.14921v1 | 2026-10-10 | Representation Drift in Continual Learning: LoRA versus N-gram Memory | Hao Wu (1) | Representation Drift |
| 8 | 2610.10533v1 | 2026-10-07 | EngramEdit: Decoupled Knowledge Updates in LLMs through Conditional Memory | Hongru Cai et al. (7) | EngramEdit |
| 9 | 2606.19172v1 | 2026-06-17 | User as Engram: Internalizing Per-User Memory as Local Parametric Edits | Bojie Li (1) | User as Engram |
| 10 | 2611.34762v2 | 2026-11-25 | TASK Memory: Beyond Text-Only Memory with Activation Steering and Knowledge Editing against Memory Hallucination | Jinkun Zhao et al. (4) | TASK Memory |
| 11 | 2609.29269v1 | 2026-09-24 | ALOE: Semantically Addressed Low-Rank Operators for Knowledge Editing | Zeyan Li et al. (3) | ALOE |
| 12 | 2610.02185v1 | 2026-10-01 | Decoding Looped Transformers Better for (Almost) Free | Weihao Liu et al. (8) | LoopCD |
| 13 | 2502.01600v3 | 2025-02-03 | Reinforcement Learning for Long-Horizon Interactive LLM Agents | Kevin Chen et al. (7) | LOOP |
| 14 | 2605.07721v3 | 2026-05-08 | Memory-Efficient Looped Transformer: Decoupling Compute from Memory in Looped Language Models | Victor Conchello Vendrell et al. (6) | MELT |
| 15 | 2502.10517v1 | 2025-02-14 | KernelBench: Can LLMs Write Efficient GPU Kernels? | Anne Ouyang et al. (7) | KernelBench |

**15 of 15 resolve. 0 retracted.** Two identifier-level facts worth recording:

- **2608.17050 is at v6**, which the manuscript's "arXiv:2608.17050 v6" already says.
  The version is load-bearing there because the R1 control table (random memory
  matches transferred memory on perplexity; a fresh target-trained table matches
  transfer on QA) is quoted from that version.
- **2502.01600 (LOOP) and 2502.10517 (KernelBench) are 2025 papers**; every other
  cited work is 2026. That is the manuscript's own framing — LOOP is cited as the
  "later agent-use RL recipe" relative to the looped-transformer decoding line, and
  KernelBench as the pre-existing harness this programme adapted.

### What the arXiv API did not tell us

The API returned **no `arxiv:license` element for any of the 15 entries**, so this
pass does not verify licence terms for the papers themselves. Licences quoted in the
manuscript for the *code* artefacts are verified below, from the repositories. A
licence claim about a paper's text should not be read as verified by this file.

## Non-arXiv repositories

GitHub REST API v3, `GET /repos/{owner}/{repo}` and `GET /repos/{owner}/{repo}/commits?per_page=1`.

| repository | licence (API) | licence (file) | last commit | note |
|---|---|---|---|---|
| `github.com/fulvian/engraft-ngram` | Apache-2.0 | not re-read | `6c6963e4` 2026-09-30 | 62 stars, not archived |
| `github.com/Akseleu-J/atomicng` | Apache-2.0 | Apache-2.0 badge + `LICENSE` in README | `b2edad78` 2026-11-17 | 7 stars; commit message: "AtomicNG 0.4.0a3 — atomic forward-only n-gram memory (arXiv:2610.31125…)" |
| `github.com/ScalingIntelligence/KernelBench` | **`NOASSERTION` / "Other"** | **MIT** | `423217d9` 2026-03-05 | 1,350 stars; the API's licence field is wrong |

**The KernelBench licence field is the one API answer this pass contradicts.** The
GitHub API reports `NOASSERTION`; `raw.githubusercontent.com/…/main/LICENSE` begins
`MIT License / Copyright (c) 2023 Anne Ouyang, Simon Guo, Azalia Mirhoseini`. The
manuscript's "KernelBench pin `423217d9`, MIT" is correct on both counts, and the pin
in the manuscript equals the repository's current head commit (`423217d9fda9`,
2026-03-05).

**AtomicNG substantiates the paraphrase-damage claim.** The manuscript says AtomicNG's
released writer "measures paraphrase-recall damage". Its `CALIBRATION.md` states, in a
table of probe results:

> `| **Paraphrase of the written doc** | **−0.09 … −2.05 (mean −0.89): writes currently HURT paraphrases** |`

and attributes it to hash-collision interference between rows written for the
document's bigrams and rows the paraphrase reads.

**ENGRAFT's 0.841 is not re-verified here.** The manuscript states 0.841 exact match
and reports that it recomputed 707/841 = 0.8407 from the shipped per-fragment JSON.
That recomputation was done in the programme's own tree from the repository's released
artefacts; it is not part of this literature pass, and this file neither confirms nor
contradicts it. Treat the manuscript's `707/841` as a `[measured]` claim with its own
receipt, not as a `[published]` one.

## What this file cannot see

- Whether a paper's *content* supports the sentence the manuscript uses it for. Only
  the identifier, title, authors, date and version were checked. Every load-bearing
  number attributed to `[published]` in the manuscript needs the paper's own text, and
  that reading is recorded in the programme's research notes, not here.
- Retracted-but-still-resolving identifiers: an arXiv id that has been withdrawn still
  returns an entry. The `title` field is prefixed `[WITHDRAWN]` in that case and none
  of the 15 above carries the prefix, but this pass did not query the withdrawal API
  separately.
- Anything behind a licence that forbids redistribution. No paper text is reproduced in
  this repository.