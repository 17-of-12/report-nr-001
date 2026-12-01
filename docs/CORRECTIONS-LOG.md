# Corrections Log — Negative Results NR-001, revision 1

One entry per defect that changed how this programme's numbers were produced or
reported. Each
entry states **what was measured**, **what was wrong**, **the void** (what may never be
cited), **what replaced it**, and **whether a published number moved**.

The manuscript reports failures as results. This file is the part of the failure record
that belongs to the repository rather than the paper: it carries the voided numbers, so
the paper does not have to. `bin/check_numbers.py` holds the six deny-list entries that
correspond to entries 3 and 4 below.

Two conventions used throughout:

- **"no published number moved"** means: after the fix, the value the manuscript quotes
  for that measurement is unchanged from the value derived before the fix, and the
  derivation was re-run. It does not mean the fix was cosmetic.
- A **void** is permanent. A voided number is not re-derived, re-cut or re-presented; the
  measurement is re-run under the fixed code and only the re-run may be cited.

---

## Entry 1 — 2026-11-30 — D-026 Gate-6 KL key: the first analysis crashed on a field name

**Where.** D-026 (`d026/matrix`), Gate-6 capability retention. The gate reads the
retention suite's OOD comparison to prove that writing 328 rows into a 524,450-row table
cannot damage unrelated text.

**What was measured.** The retention/OOD receipt is produced by the matrix runner and
consumed by the gate analysis. The analysis reads a mean-KL field off the OOD block.

**What was wrong.** The analysis read `ood["kl"]["mean"]`; the receipt writes
`ood["kl"]["mean_kl"]`. The key does not exist, so the **first analysis of the matrix
crashed** — a `KeyError`, not a wrong number. The defect is in the analysis path, and
its only effect was to stop the run before a verdict could be computed. Recorded in the
programme's decision log as: *"Incident: gate6 KL key bug (mean vs mean_kl) crashed the
first analysis; fixed, matrix re-run deterministically."*

**The void.** Nothing. No number was produced by the crashing pass, so there is nothing
to withdraw.

**What replaced it.** The key was corrected to `mean_kl` and the matrix was **re-run
deterministically**; the re-run reproduced the same per-seed results, and the Gate-6
block the manuscript quotes is `ood_mean_kl = 0.0` over 511 scored positions with 0 of
512 positions injecting at all.

**Did a published number move?** No. The crash prevented a number from existing; the
re-run produced the number the paper prints (retention ratio 1.0, 40/40 generations
bit-identical, OOD mean KL 0.0, 0/512 injecting positions). See `data/d026.json`,
`d026.*` entries.

**What this class of defect teaches.** A gate that crashes is louder than a gate that is
wrong, and this one was loud. The dangerous variant of the same mistake — reading a
plausible key that exists and means something else — is the one the D-028 receipt gap
(entry 5) records.

---

## Entry 2 — 2026-11-30 — RowPatch fp32 aliasing: the ridge read 0.0 for all 320 steps

**Where.** D-026, the write. The writer is a ridge-regularised gradient descent on 328
subject rows, with a μ-ridge of 0.10 on the rows, 320 Adam steps.

**What was measured.** A pilot of the write, run before the matrix, with a property test
asserting that the ridge term is non-zero.

**What was wrong.** `RowPatch` built its parameter with `rows.to(torch.float32)`. **On a
tensor that is already fp32, `.to()` returns the same storage, not a copy.** The ridge
penalty therefore differentiated through the *initial* rows rather than the parameter
being updated, and the ridge term evaluated to exactly **0.0 for all 320 steps**. The
write was unregularised while reporting a ridge; the reported configuration was not the
configuration that ran.

**The void.** The pilot's write numbers (the NLL descent and any recall measured off that
pilot) are not citable as ridge-regularised. They are not cited in the manuscript.

**What replaced it.** `.clone()` on the parameter construction, and a property test that
asserts the ridge term is non-zero at step 0 and decreases. The matrix then ran on the
**more constrained** configuration — the one the paper reports.

**Did a published number move?** No. The matrix was run after the fix; every D-026 number
in `data/d026.json` comes from the pinned configuration (μ = 0.10, lr = 0.00993, 320
steps, full batch). The write's descent is 5.7438 → 0.7849 nats at seed 42.

**Why it is in this log.** The defect is invisible in the output: a ridge that reads 0.0
produces a *lower* write NLL and *higher* recall, i.e. a better-looking result. It was
caught by a pilot property test, not by the matrix gate, and the fix made the published
number worse — which is the direction a fix should be allowed to move a number.

---

## Entry 3 — 2026-11-30 — M5b-2b audit-view bug: the first matrix is VOID

**Where.** M5b-2b, the eight-head PopQA knowledge probe. 5 arms × 3 seeds = 15 runs,
4,000 steps each.

**What was measured.** The first matrix of the knowledge probe: `real`, `permuted`,
`zeroed`, `param_matched_ffn`, `param_matched_lora`.

**What was wrong.** `donor_table.multihead_sabotage_audit` calls
`store.set_view(...)` internally to audit each column's permutation and **resets the row
store to the `real` view when it returns**. The driver ran the audit *after* constructing
the arm and did not restore that arm's own view. So the `permuted` and `zeroed` runs
trained on `real` rows while being labelled `permuted` and `zeroed`.

The evidence is in the voided run's own log, and it is the signature the programme now
treats as a hard bug signal: the sabotage-audit lines printed for the `permuted` arm and
for the `zeroed` arm are **identical, digit for digit** —

```
[arm permuted] ... rows view permuted
[sabotage audit] 8 columns, passed True: j=0 0 identical, mean cos +0.0196, ... j=7 ... +0.0163
[arm zeroed] ... rows view zeroed
[sabotage audit] 8 columns, passed True: j=0 0 identical, mean cos +0.0196, ... j=7 ... +0.0163
```

(`research/evidence/m5b2b/run_attempt1_invalid_view.log`, lines 27/36 and 127/136 in the
programme repository.) Two arms that read different row sets cannot produce the same
eight-column audit statistics. The run then died on the FFN arm
(`RuntimeError: element 0 of tensors does not require grad and does not have a grad_fn`),
which is how the attempt ended, but the audit lines are the defect.

**The result as first made, and the void.** The first matrix trained three "different"
content arms into **bit-identical numbers: 52/337 each, with identical train-CE curves
and gradient norms**. Those numbers are **VOID and must never be cited** — not as a
result, not as a preliminary finding, not as "the arms behaved identically", because they
did not behave identically: they were the same arm three times under three names. The
void covers every per-arm number and every paired margin produced by that matrix.

**How the fix was applied.** Four changes, all in code:

1. restore the arm's view after the audit;
2. assert the store's view **before** training;
3. record `training_rows_view` in every run's summary;
4. make the matrix **refuse** a run whose recorded view is not its own arm's view.

**What replaced it.** All **15 runs were retrained from scratch** (3 seeds × 5 arms).
Total training wall clock for the valid matrix: 36,568.5 s = **10.16 h**, summed from
`m5b2b/matrix/run_metrics.json` (`wall_seconds_total` per run).

Two artefacts of the re-run are worth keeping. First, the retrained seed-42 `real` arm
reproduced the pre-fix pilot's per-item hit vector **exactly** — an unplanned but useful
run-level determinism receipt. Second, and more important for reading the retrained
matrix: the retrained `real` hits **52 of 337** and the retrained `zeroed` hits **5 of
337**, so the voided run's "52/337 each" is exactly what a run that trained `real` rows
three times would produce.

**Did a published number move?** The measurement had never been published; the first
matrix had not produced a citable number. Every M5b-2b number in `data/m5b2b.json` comes
from the retrained matrix, and the pre-fix pilot is not cited. The verdict is
`ADAPTER_INTERFACE`, `passed = false`: real − permuted **+0.00198** [+0.0000, +0.0059],
real − zeroed +0.1395, real − FFN −0.0198, real − LoRA −0.0475. Two table-free adapters
beat the real arm.

**Why this is the load-bearing entry.** The voided matrix was *consistent*: three arms
agreeing to the item is exactly the pattern a positive-control design hopes to see when
the table is inert. A team that trusted the number would have published "the arms are
identical because the table does nothing", which is the right conclusion for the wrong
reason — and it would have been unbacked, because the code never read three different row
sets. The published negative rests on the retrained matrix, where the arms differ and the
difference is small. The deny list in `bin/check_numbers.py` refuses the voided
signature: a zeroed or permuted arm at 52/337, the triple "52/337 for each", and any
"identical numbers" phrasing that carries those digits.

---

## Entry 4 — 2026-11-30 — D-027 Phase 0: a pre-registration amendment, and a retracted mechanism hypothesis

Two separate corrections, both from the LoopCD phase that preceded the kernel work.

### 4a. The dispatched ω sweep sat outside the paper's own generation window

**What was measured.** LoopCD-Logits on a frozen 26.4 B model, 20 HumanEval problems,
6 arms, execution-scored, greedy, 256-token cap (120 generations, 3,162 s of decoding in
a 3,309.5 s run).

**What was wrong.** The dispatched pre-registered sweep was **ω ∈ {0.5, 1.0, 2.0}**. The
cited paper (arXiv:2610.02185) selects **ω = 0.2–0.3** for code/answer generation
(0.3 for Ouro, 0.2 for Huginn in App. B.4) and its Figure 9 reports *generation*
degrading steeply above ω ≈ 0.6. The dispatched sweep therefore sat **at or above the
published collapse region**, and a null measured only there would have been
uninterpretable: it could not distinguish "LoopCD does not help this model" from "the
sweep was mis-placed".

**The void.** Nothing was voided. The sweep had not run.

**What replaced it.** A **pre-registration amendment, recorded before the run**: ω = 0.3
was added to the sweep (alongside the dispatched 0.5/1.0/2.0) plus an adaptive-ω arm, so
the paper-faithful point is measured and the null is attributable. The amendment is
recorded in the programme's decision log and in `research/D027-PHASE0-LOOPCD.md` §9 R-2.

**Did a published number move?** No. The result after amendment: unguided 14/20 = 0.700;
ω = 0.3 → 11/20 = 0.550; ω = 0.5 → 12/20 = 0.600; ω ≥ 1 → 0/20. The best arm is *below*
unguided, so the added arm changed the interpretation of the null, not the sign. The
manuscript quotes ω = 0.3 and 0.5 with their denominators.

### 4b. "h₁ is a converged reference" is retracted

**What was measured.** A diagnostic over 24 sequences (20 subset prompts + 4 OOD
passages, committed receipt) comparing the first core-pass state `h₁` with the final
pass state `h_R`, to decide whether `h₁` could serve as a stable "weak" reference for the
contrastive decode.

**What was wrong.** The mechanism hypothesis stated as **"h₁ is a converged reference"**
— i.e. that the first loop pass lands near the final pass's state, so the contrast
`h_R − h₁` measures refinement of an approximately converged quantity. The measurement
contradicts it: **cos(h₁, h_R) = 0.101**, ‖h_R − h₁‖/‖h_R‖ = 1.358, cos(h_R − h₁, h_R) =
0.669, state norms 226.6 / 225.7. The two states are **nearly orthogonal**. What is
stable is the *decision* at the predicting position — pass-1 top-1 agrees with the final
pass on 23 of 24 sequences (95.8 %) — not the state.

**The void.** The phrase **"h₁ is a converged reference"**, and any paraphrase of it
("the first pass has converged", "h₁ is a stable reference", "the loop has converged by
pass 1"), is **withdrawn** and may not be cited as the mechanism. It is a retracted
hypothesis, and the corrected statement is: `h₁` is a nearly-orthogonal state whose
*direction* the coda + head ignores at the deciding position.

**What replaced it.** The corrected mechanism statement, plus the diagnostic that
supports it: at ω = 0.2/0.3/0.5 hidden guidance changes 1–2 % of prompt argmaxes and
**0 %** of last-position argmaxes. This is also why the D-027 Phase 2 `memory_hidden` arm
was carried as a free arm rather than as a premise, and why a `memory_hidden` result that
matches the `memory` arm byte-for-byte on some tasks is expected rather than a wiring bug
— a claim that must be *proved* by measuring `h′` per step before it is read.

**Did a published number move?** No number moved; a *phrase* was retracted. Two deny-list
entries in `bin/check_numbers.py` (`retracted.h1_converged_reference`,
`superseded.h1_as_reference`) fail the build if either phrasing returns.

---

## Entry 5 — 2026-12-01 — D-028: two protocol amendments made before generation, and one receipt gap

D-028 is the closing broad-benchmark test. Three items, all recorded before the
corresponding score existed, and one instrument-receipt gap found afterwards.

### 5a. ARC-Challenge ran 0-shot, not the pre-registered 25-shot subset

**What was pre-registered.** ARC-Challenge at **25 shots on every 2nd item (586 items)**.

**What was wrong (measured cost, not a defect in code).** A 25-shot ARC prompt is
1,938 tokens; at the measured 3.48 s/item for a 642-token MMLU prompt on the same host,
that is ≈ 10.8 s/item, i.e. **5.3 h for the block**. The block instead ran **0-shot on
all 1,172 items** (≈ 2.7 s/item, 52.6 min/arm). The amendment was decided and recorded
**before any ARC score existed**.

**The void.** Nothing is void; a protocol changed. But the consequence is a claim limit
and the manuscript states it: the ARC number is **not comparable** with the cited
paper's 25-shot 70.1 → 73.8, and the many-shot setting — where a memory of worked
examples would matter most — was **not tested**. This is a limitation of the result, not
a defect in it.

**What replaced it.** 0-shot over the full 1,172-item block, all three arms, paired
exact McNemar. Base 0.9514, graft_real 0.9505, graft_permuted 0.9505; real − base
−0.0009 (p = 1.00), real − permuted 0.0000 (p = 1.00).

### 5b. HumanEval ran a 73-problem prefix, not 164

**What was pre-registered.** HumanEval-164 in full; the intended comparable subset was a
D-027-style stride-8 selection.

**What was wrong.** 164 × 3 arms × ≈ 20 s = 2.3 h. The block was **stopped after 73
complete triples** (task-major order, so all three arms see exactly the same 73). The
intended stride-8 subset was not used either: the launcher was edited while bash was
already executing it, so the stage ran with the original arguments. That is a process
defect — editing a script that is mid-execution — not a measurement defect.

**The void.** Nothing is void. The reported quantity is a **paired 73-problem prefix**,
stated as such, and not comparable with a 164-problem HumanEval number.

**What replaced it.** The paired 73-problem prefix: base 62/73, graft_real 62/73,
graft_permuted 61/73; real − base 0.0000 (p = 1.00), real − permuted +0.0137 (p = 1.00).
The 74th base generation exists (written as the block was stopped) and has no graft
counterpart, so it is excluded from the paired comparison and the raw base rate is
reported alongside (74 generated, 0.8378).

### 5c. The `mcq_arc.json` `shots_used` receipt gap

**What was measured.** The ARC block's receipt records `fixture.shots_per_item = 25` —
the *fixture's* setting — and does **not** record `shots_used_per_item = 0`. The code
that records the *used* count was written after the ARC stage ran; the current runner
records it.

**What was wrong.** The receipt cannot, by itself, prove that the block ran 0-shot. The
number is not wrong; the receipt is incomplete.

**The void.** Nothing. The 0-shot setting is evidenced independently by the cached prompt
plan: 1,172 prompts of **27–205 tokens, mean 70.3** — a 25-shot prompt for this block is
1,938 tokens, so the plan cannot be a 25-shot plan. That is the evidence this repository
relies on, and the manuscript reports the setting as a recorded amendment with the cost
that forced it, not as a receipt field.

**What replaced it.** Nothing needed replacing; the runner now records
`shots_used_per_item`. This entry exists so that a reader who opens `mcq_arc.json` and
finds `shots_per_item = 25` is not misled.

### 5d. The one significant effect in the suite

Not a correction, but it belongs beside 5a–5c because it is the only comparison in D-028
that reaches significance and it points the other way: **`graft_permuted` < base on Lean,
0/25 against 7/25, exact McNemar p = 0.0156**. Random donor content does not merely fail
to help; on this block it destroys the model's ability to produce an accepted proof. The
manuscript states this as the suite's only significant effect and does not present it as
evidence for the trained rows: graft_real is 4/25, also worse than base.

---

## Entry 6 — 2026-12-01 — The kernel table printed the wrong `fast_1` cell, and the gate could not see it

**Where.** `paper/REPORT-NR-001-v1.tex`, Table 10 (`tab:kernelgen`), the D-027 Phase 2
kernel-generation block: `data/d027-kernelgen.json`.

**What was measured.** Nothing. This entry records **no new measurement and no re-run**.
The number in the data was right, the prose was right, and the table cell was a
transcription error: the author typed one arm's `fast_1` into another arm's row.

**What was wrong.** The table's `zeroed` row printed `fast_1` as **0.10**. The registry
holds `d027p2.zeroed_fast1 = 0.2` (`derivation`: `raw.arms.zeroed.fast_1`, rendered
`0.20`), and the sentence immediately below the table says so in as many words:
“`zeroed`'s `fast_1` row above is the one cell that differs (**0.20 against 0.10**); it
is one task and the pre-registered rule required memory to beat *both* base and zeroed,
with `fast_1` not lower”. The paragraph was correct; the cell disagreed with it and
with the data.

**Why the gate did not catch it.** `bin/check_numbers.py` PASS 2 asks whether each
rendered form appears *somewhere* in the manuscript. It does: `0.20` appears in the
sentence below the table, and `0.10` is itself the rendering of four other cells
(`d027p2.base_fast1`) and of the abstract's “no arm reaches it above 0.10”. A wrong cell
therefore passes whenever the right number appears elsewhere on the page, which is
exactly what happened. `data/DATASET.md` had already stated this limit of a substring
test; the statement was accurate and the defect was still shipped.

**The void.** Nothing is voided. No measurement is withdrawn, no arm is re-run, and no
number in `data/` changed. The measurement stands; the printed table misreported one of
its cells.

**What replaced it.** The cell now reads **0.20**, which is what `d027p2.zeroed_fast1`
has always said. Revision 1 as published (`52bd675`, the initial public release) carries
the wrong cell in both the committed `.tex` and the built PDF; the corrected source in
this tree prints 0.20 and the PDF built from it prints 0.20. The correction is one cell
and a rebuild — not a new result.

**Did a published number move?** **No.** The data value (0.2) did not move, the prose
did not move, and no claim in the report changes: the verdict is unchanged, because the
pre-registered rule required memory's `fast_1` to be no lower than base *and* zeroed,
and 0.10 is lower than 0.20 either way. What moved was one printed digit. State it
plainly: **the published table disagreed with the data it cited.**

**What it changed in the gate.** This is the defect that produced PASS 4. Three changes:

1. `data/tables.json` binds every float table in the manuscript to its metric ids cell
   by cell (13 floats, 71 data rows, 118 cells). A cell that prints a number and is not
   bound fails the gate, so a new row or column cannot slip past the registry either.
2. PASS 4 extracts each `table` float from the `.tex`, splits its `tabular`/`tabularx`
   body into rows and cells, and asserts each bound cell against its metric's rendered
   form. A mismatch names the label, the row key, the column and both values.
3. `--self-test` mutates the **real manuscript** back to the historical defect
   (`zeroed & 5/10 & 0.20 & 0.658` → `zeroed & 5/10 & 0.10 & 0.658`) and requires PASS 4
   to fail with `tab:kernelgen row 'zeroed' column 3 (header 'fast_1'): cell reads
   '0.10'; d027p2.zeroed_fast1 = 0.2 renders '0.20'`. The same test asserts that PASS 2
   alone stays green on that mutation, so the regression documents both the bug and the
   reason it was invisible.

**What this class of defect teaches.** “The number appears in the manuscript” is not the
claim a reader needs checked. A number's *position* is part of its meaning: 0.10 and 0.20
were both, individually, numbers this manuscript prints legitimately; only the row they
sat in made one of them false. A gate that checks sets of numbers rather than places
cannot see that, and no amount of deny-listing withdrawn values would have found it.

---

## What is not in this log

Two things a reader might expect here and should not:

- **The 24-of-41 alias and coverage cells, the novel-frame split and the tercile
  readings** are not corrections. They are measurements whose *interpretation* was fixed
  before the run: D-026 and D-027 pre-registered the frame × coverage partition and the
  coverage-partitioned paraphrase gate, and D-024 pre-registered the popularity terciles.
- **The 40-of-40 retention suite being self-authored** is a limitation, not a
  correction. It is stated in the manuscript's limitations, and it is the reason the
  retention claim is about *inertness on unrelated text*, not about capability.

## Re-run

    python3 bin/check_numbers.py --self-test     # normaliser, derivation, deny list
    python3 bin/check_numbers.py                 # the full gate against the manuscript

The six deny-list entries map to entries 3 and 4 of this log. If a later revision
withdraws another number, it goes in both places: here with its mechanism, and in
`bin/check_numbers.py` as a pattern that fails the build. Entry 6 is the mirror case —
no number was withdrawn, and what changed is the gate (`data/tables.json` and PASS 4).
## 2026-12-01 — Revision 1: fabricated citation and misattributed primary source

**Report-NR-001, locations: Appendix A (References), bibliography entries `engram` and `rl`.**

**What was published.** Revision 1 (`52bd675`, PDF `paper/REPORT-NR-001-v1.pdf`) carried two
bibliographic defects, both found by an external reader within a day of publication:

1. **The primary source was attributed to us.** The entry for arXiv:2601.07372 — the Engram paper this
   entire programme is built on — read *"17 of 12 Research (2026). Conditional memory via scalable
   lookup…"*. The paper is **Cheng, X.; Tian, R.; Zeng, W.; Dai, D.; Chen, Q.; Wang, B.; Xie, Z.; et al.**
2. **A reference did not describe the work it pointed at.** Entry `rl` read *"Reinforcement learning for
   LLM agents: a survey of the POMDP formulation. arXiv:2503.09572"*. That identifier resolves to a real
   and unrelated paper — *Plan-and-Act: Improving Planning of Agents for Long-Horizon Tasks*
   (Erdogan, Lee, Kim et al.) — so the title and the description were invented and attached to a live ID.
   Unlike a dead identifier, this one sends a reader to the wrong work.

**How it entered.** Both entries were typed from recall of the programme's internal research notes
rather than derived from retrieved metadata, at the point in the writing pass where the bibliography was
assembled last. The note that *did* hold correct author metadata (`docs/LITERATURE-VERIFICATION.md`,
which lists authors for the same fifteen identifiers) was written in a different session and was not
consulted. The gate at the time checked numbers and not citations, so nothing in the release process
could see either defect: it had 299 numbers to bind and zero references.

**What replaced it.** Both entries were re-derived from `arxiv.org` metadata and the `rl` entry was
deleted rather than corrected — the sentence that cited it made a claim about RL-agent surveys that this
report does not rely on, and a citation that has to be rewritten from scratch to be true is not worth
keeping. The other fourteen arXiv entries were re-derived at the same time; two more corrections came
out of that pass (the KernelBench title is *"Can LLMs Write Efficient GPU Kernels?"*, and the GateRQ
entry had no title at all).

**Whether a published number moved.** No. No measurement, interval or verdict changed.

**What now prevents recurrence.** PASS 5 of the gate binds every `\bibitem` to
`data/bibliography.json`, which holds the verified title, first three author surnames, year and
identifier for all 24 works; a `\bibitem` with no entry fails, an entry with no `\bibitem` fails, and a
mismatch in title, surname or year fails. `--online` re-fetches each identifier from the arXiv API and
compares, which is how the metadata in that file was produced. The rule this incident establishes: **a
bibliographic entry is a measurement, and is derived from retrieved metadata or not written at all.**

**Residual risk the fix does not cover.** PASS 5 verifies that a citation matches the registry; it
cannot verify that the work was read correctly, that the claim attributed to it appears in it, or that a
paraphrase in the prose is faithful. Those remain human checks, and this incident is a reminder that the
human check is the one that was skipped.
