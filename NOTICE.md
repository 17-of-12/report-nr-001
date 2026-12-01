# Notice

**This is a technical report, not a paper in the journal sense.** It states one
measured result, the design that produced it, the design that failed, and the n. It does
not claim a general law. The claim is bounded by its instruments — one frozen 26.4 B
model, one graft site, one reader architecture, one table, two write corpora, four
benchmark blocks — and it says so in the abstract, the limitations and the conclusion.

**Numbering line.** This is `Negative Results NR-001`, a line separate from Technical
Reports 001–002, which follow one programme's roadmap (an enforced memory process
boundary, a withholding experiment, fixtures from real incidents, cross-model transfer of
one frozen ledger). A negative result that closes a road does not belong in that roadmap,
so it is numbered separately: a reader looking for the ledger programme is not served a
memory-graft post-mortem, and a reader looking for what did not work is not sent through a
programme's back catalogue.

## What this report claims

1. **A mechanism claim, and it is true.** A frozen conditional-memory table read by a
   small trained reader adds information to a frozen model's residual stream
   *content-dependently*: content-destroyed rows at the same addresses collapse the
   effect, and the size of the effect depends on which rows arrive at which addresses.
2. **A capability claim, and it is false at every scale and instrument we could build.**
   A post-hoc graft onto a frozen backbone does not reproduce the gains the conditional
   memory literature reports from co-training: not on a donor-knowledge probe, not on
   long-form generation, not across four broad benchmark blocks and 2,270 paired items.
3. **A constructive third claim, measured on the same instrument.** The same table, read
   by the same frozen reader, does work when the table was *built for this model* or
   *written for this model* — which localises the failure to the object a pretrained
   n-gram table presents (reconstruction statistics, no answer binding), not to our
   ability to build a graft.

## What this report does not claim

- That conditional memory does not work. The cited primary result is a joint-pretraining
  result; this report did not train a backbone and does not test one.
- That donor knowledge cannot transfer at any rung. The negative is stated at one rung
  (8 of the donor's 24 columns of one layer, at one injection site, with one elicitation
  template). The rung above it requires materialising an address set that does not fit
  resident and was not run.
- That the graft's positives are general capability. They are a **short-answer recall
  overlay**: single-canonical-prompt at 99.75 %, ~25–27 % on real facts held out, with a
  written-address surface lock and a hard 8-token transport horizon.
- Any composition (multi-hop) result. Unmeasured.
- Any claim about arithmetic throughput, or that token counts are a bound on compute.
- Any claim about the production serving stack. All work is bf16 Hugging Face weights on
  one host; the quantised serving artifact was not used and the reader was not
  re-validated against it.

## The bounded claim, in one sentence

Grafting an Engram-style conditional-memory table onto a frozen language model does not
reproduce the pretraining benefit; what a post-hoc graft delivers is a
retention-preserving short-answer recall overlay — narrow, content-dependent,
frame-general at a written address set, inert outside it.

## Pre-registration discipline

Every experiment in this report has a decision rule recorded **before** the numbers it
governs existed, in the programme's decision log, with an explicit "PRE-REGISTERED
before …" clause naming what had not yet been measured. The rules were not edited after
the fact; where a protocol changed, the change is recorded as an amendment with the cost
that forced it (`docs/CORRECTIONS-LOG.md`, entries 4 and 5). The load-bearing
consequence is that a null is reported as a null rather than re-cut into a positive: the
knowledge probe's verdict is `ADAPTER_INTERFACE, passed = false` against a rule that
required a +0.20 margin over *every* control, and the largest observed margin was
+0.0020.

## The voided run, and why it is published

The first M5b-2b matrix is **void**. A sabotage audit left the row store on the `real`
view, so the arms labelled `permuted` and `zeroed` trained real rows and the three
"different" arms produced bit-identical numbers. All 15 runs were retrained from
scratch. The void is recorded in `docs/CORRECTIONS-LOG.md` entry 3 with its mechanism and
its evidence, and the voided numbers are on a deny-list in `bin/check_numbers.py`: the
build fails if they reappear as a claim. They are published as a correction because an
audit that catches its own instrument failing is part of the result.

## Corrections

All corrections are in `docs/CORRECTIONS-LOG.md`: five entries covering a gate that
crashed on a field name, a ridge that silently read zero, the void above, a
pre-registration amendment plus a retracted mechanism hypothesis, and two benchmark
protocol amendments with the receipt gap they left behind.

## Verification

    python3 bin/check_numbers.py --self-test    # normaliser, derivation, deny list
    python3 bin/check_numbers.py                # every headline number against the manuscript

The gate recomputes every registered number from `data/`, asserts the manuscript prints
it, and fails if a withdrawn claim appears. It needs nothing but a Python 3 standard
library.

## Literature

The arXiv works cited were verified by identifier against the arXiv API on 1 December
2026 — 15 of 15 resolve, none retracted — and the three non-arXiv repositories against
the GitHub API. The record, including one licence field the GitHub API gets wrong, is in
`docs/LITERATURE-VERIFICATION.md`.