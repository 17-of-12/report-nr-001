# Grafting Is Not Pretraining

**A pre-registered negative result on post-hoc conditional-memory grafts into frozen language models, with positive controls at every step.**

17 of 12 Research · **Negative Results NR-001** · revision 1 · December 2026

**Paper:** `paper/REPORT-NR-001-v1.tex` (manuscript and built PDF live in `paper/`)
**Built PDF:** [paper/REPORT-NR-001-v1.pdf](paper/REPORT-NR-001-v1.pdf) (25 pages)

`Negative Results` is a separate numbering line from Technical Reports 001–002, which follow one
programme's roadmap. This line carries pre-registered negative and null results — the ones that close a
road rather than open one.

---

## The premise

A conditional-memory layer puts a frozen table of hashed n-gram rows beside a
transformer's weights; a small learned reader retrieves a row per n-gram and adds it to
the residual stream. The reported gains come from a table **co-trained with its
backbone** under an iso-parameter, iso-FLOPs budget: MMLU +3.0, BBH +5.0, ARC-Challenge
+3.7, HumanEval +3.0, multi-query NIAH +12.8 — while a per-fact recall benchmark moves
+0.2.

That invites a cheaper move: keep the frozen model, bolt on a table, train only the
reader. Keep the weights, keep the table, skip the training budget.

This report runs that move end to end on a real 26.4 B model and separates the two
claims the field conflates. **The mechanism is real. The capability benefit is not.**

## Key findings

| experiment | instrument | question | outcome |
|---|---|---|---|
| a table **built for** the recipient | held-out recall | can a frozen table expand a frozen model's knowledge? | **yes, 99.75 %** on 240 held-out facts, every sabotage control 0.0 % |
| a real 384 M-row **donor** table, cross-tokenizer | held-out NLL content-sensitivity | does foreign content transfer? | **yes, +0.0257 nats**, content-specific (both attribution conditions hold) |
| the same donor table, 8 heads | PopQA factual recall | does foreign *knowledge* transfer? | **no**: real − permuted **+0.0020** (one item in 337); two table-free adapters **beat** it (0.1741, 0.2018 vs 0.1543) |
| facts **written from text** by gradient, 2 domains | recall with a frame × coverage partition | can facts be written and survive unwritten phrasings? | **yes, 25.5 % / 26.8 %**, novel frames 28.7 % / 28.5 %, controls ~0, retention 1.0 |
| the written table, 50 HIP kernels | execution + speed | does memory condition long-form generation? | **no**: 3/10 vs base 5/10 and zeroed 5/10; the graft is live at 0.28 % of positions and flips 0 of 20 probed tokens |
| the verified graft, 4 benchmark blocks | 2,270 paired items | does the graft buy capability? | **no**: composite **−0.0013** (p = 0.63); the only significant effect is that *random* rows **hurt** (Lean 0/25 vs base 7/25, p = 0.0156) |

**The claim.** Grafting conditional memory onto a frozen language model does not
reproduce the pretraining benefit. What a post-hoc graft delivers is a
**retention-preserving short-answer recall overlay** — narrow, content-dependent,
frame-general at a written address set, inert outside it, and not a capability enhancer.
The capability benefit requires co-adaptation of backbone and table, which is exactly
what the published setting has and a graft cannot.

## What this is not

- **Not a claim that memory does not work.** It is a claim that the *graft* does not
  inherit the *pretraining* benefit, measured at one rung.
- **Not a universal negative.** One model, one graft site, one reader architecture, 8 of
  the donor's 24 columns of one layer. The rung above was not run.
- **Not a capability result for the positives.** 99.75 % is a single-canonical-prompt
  number, never measured on a paraphrase of itself. The write results are ~1 fact in 4.
- **Not a composition result.** Two-hop over written facts is unmeasured.
- **Not a production claim.** bf16 weights on one host; the quantised serving artifact
  was not used.
- **Not peer reviewed, not university sponsored.** Independent research.

## Repository layout

| path | what it is |
|---|---|
| `paper/` | manuscript source and built PDF (written by the controller) |
| `data/` | eleven JSON blocks, one per experiment, carrying every headline number with its receipt path, sha256, derivation and rendered form. `data/DATASET.md` names each derivation, redaction and exclusion |
| `bin/check_numbers.py` | the gate: recomputes every number from `data/`, asserts the manuscript prints it, and fails on a withdrawn claim or an empty registry. Standard library only |
| `docs/CORRECTIONS-LOG.md` | five entries: a crashed gate, a silently-zero ridge, the voided matrix, a pre-registration amendment with a retracted hypothesis, and two benchmark protocol amendments |
| `docs/LITERATURE-VERIFICATION.md` | 15 arXiv identifiers and 3 repositories verified by API, with the titles actually returned |
| `docs/SECURITY-AUDIT.md` | the pre-publication scan, its results, and what it cannot see |
| `NOTICE.md` | what this report claims, what it does not, the bounded claim, the void |
| `CITATION.cff` | machine-readable metadata |

## How to verify

```sh
python3 bin/check_numbers.py --self-test   # normaliser, derivation evaluator, deny list
python3 bin/check_numbers.py               # 299 numbers against paper/REPORT-NR-001-v1.tex
```

A fresh clone needs nothing but Python 3: no network, no dependencies, no model weights.
The gate prints a per-number PASS/FAIL table, recomputes each value from the file's own
`raw` block, and exits non-zero on any mismatch.

The deny-list is not decoration. It holds six patterns for withdrawn and superseded
claims — the voided first per-fact matrix (all three content arms at 52/337, a
sabotage-audit view bug) and the retracted mechanism phrase "h₁ is a converged
reference" (measured cos(h₁, h_R) = 0.101). A corrections section may describe either;
a results paragraph may not cite either. `--self-test` proves both directions.

## What is not published

Fixtures, corpora, weights, adapters, trained readers, the written row sets, and every
generated kernel or completion. `data/` carries measured numbers and their provenance,
not the artefacts that produced them. The receipts themselves live in the programme
repository and are named by path and sha256 so a reader who has it can diff the bytes;
`data/DATASET.md` states exactly what is absent and why.

## Continuing research

| work | status |
|---|---|
| the synthetic positive control (built-for-recipient table) | complete, reported here |
| the donor transplant ladder (1 → 3 → 8 heads, attribution) | complete, reported here |
| real-fact gradient write, two domains | complete, reported here |
| kernel generation, broad benchmarks | complete, reported here |
| the rung above: 24 columns residue-resident, or a co-trained backbone | not run; the open question |
| composition over written facts | unmeasured |
| paraphrase generalisation of the 99.75 % positive | unmeasured, cheap on the existing artifact |

## Citation

```bibtex
@techreport{austin2026grafting,
  title       = {Grafting Is Not Pretraining: A Pre-Registered Negative Result on
                 Post-Hoc Conditional-Memory Grafts},
  author      = {Austin, Shawn},
  institution = {17 of 12 Research},
  type        = {Negative Results},
  number      = {NR-001},
  year        = {2026},
  month       = {12},
  url         = {https://github.com/17-of-12/report-nr-001}
}
```

Machine-readable metadata is in `CITATION.cff`.

## License

Code (`bin/`) is MIT — see `LICENSE.md`.
The paper, documentation and the released data are CC BY 4.0 — see `LICENSE-CC-BY-4.0`.