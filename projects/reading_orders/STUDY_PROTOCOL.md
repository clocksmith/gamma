# Reading orders: study protocol

**Status (2026-12-10):** harness and 12 development files are ready, and the
five proposed pilot decisions, pending owner confirmation, are under [Open decisions](#open-decisions).
Nothing is frozen, and no paid run starts before the owner selects the pinned
model ID, confirms the dry-run ceiling, and approves the 72-run spending ceiling.

## Question

Does one reader understand a file better when it reads in order, pauses to
interpret, investigates named uncertainties and reopens earlier passages as new
information arrives, than the same model given the whole file at the same
budget?

The test is specific. A good reader changes an earlier reading when later text
requires it, and leaves it alone when later text only looks as if it does. More
rereading is not the goal. The goal is more real changes caught, no more false
ones invented, at the same cost, with a record of when the reader went back and
why.

## What earlier work shows

We did not find a matched-budget comparison of this whole loop. The search was
not exhaustive. Earlier results support parts of the loop:

| Source | Result | What it supports | Limit |
| --- | --- | --- | --- |
| Xu et al., [Re-Reading Improves Reasoning in Large Language Models](https://arxiv.org/abs/2309.06275), EMNLP 2024 | Repeating the question once raised ChatGPT's GSM8K accuracy from 77.79% to 79.45%. Accuracy "improves until the number of re-reads reaches 2 or 3, after which it begins to decline". | A second read helps. Many rereads hurt. | A question, not a file. |
| Han et al., [Read Before You Think](https://arxiv.org/abs/2504.09402) | GPT-4 Turbo on GSM8K: 95.37% reading step by step, 95.90% when also referring back to the parsed steps, 96.66% when also re-understanding each sentence with the sentences after it. | Reinterpreting earlier sentences added 0.76 points. | No interval. The whole question was already in the prompt. Budgets are not reported as matched. |
| Lee et al., [A Human-Inspired Reading Agent with Gist Memory of Very Long Contexts](https://arxiv.org/abs/2402.09727), ICML 2024 | QuALITY: 85.83% with the full text in context, 77.52% from gists alone, 87.17% from gists plus a lookup of one to six original pages. | Reopening original passages can beat keeping everything in context. | The lookup happens after the question is known. |
| Dhuliawala et al., [Chain-of-Verification Reduces Hallucination in Large Language Models](https://arxiv.org/abs/2309.11495) | Biography FactScore: 60.8 when verification sees the first answer, 63.7 when it does not. | A fresh context helps a checker. | Checking generated text, not reading. |
| Jiang et al., [Active Retrieval Augmented Generation](https://arxiv.org/abs/2305.06983), EMNLP 2023 | Performance plateaus once more than 60% of sentences trigger retrieval on 2WikiMultihopQA, and drops above 50% on StrategyQA. | More search is not always better. | Writing an answer, not reading a file. |

## Predictions

Declared before any run:

1. Reader-chosen rewind (R8) beats whole file with self-check (R1) at the same
   budget.
2. R8 beats scheduled rewind (R7), which rereads the same amount but does not
   choose where.
3. Cumulative rereading (R6) gets worse as files grow, because the first
   passage is reread at every step.

## Reading patterns

P1, P2, ... Pn are the passages of a file in order. "Raw text read" is how many
times the file's length the pattern loads for a file of n equal passages. The
reader's own notes are extra.

| ID | Pattern | What the reader sees and does | Raw text read |
| --- | --- | --- | --- |
| R0 | Whole file, once | The whole file and the questions in one call. This is ordinary practice and the cheap reference. | 1 |
| R1 | Whole file with self-check | The whole file. It is told to read in order, revisit earlier passages in light of later ones, and check its notes before finishing. It may spend up to the common ceiling. | 1 or more |
| R2 | Two explicit passes | Reads everything and writes an interpretation. A second call sees the file again with that interpretation and revises it. Variant: the file twice in one call with nothing between. | 2 |
| R3 | Forward only | P1, P2, P3, one per step. Notes carry forward. Earlier raw text does not. | 1 |
| R4 | Immediate reread | Each passage twice before advancing. Tests a second look with no new evidence. | 2 |
| R5 | Rolling reread | [P1], [P1, P2], [P2, P3], [P3, P4]. The previous passage is reread beside the new one. | (2n - 1) / n |
| R6 | Cumulative reread | [P1], [P1, P2], [P1, P2, P3]. The whole prefix is reread at each step. | (n + 1) / 2 |
| R7 | Scheduled rewind | Forward. At set points it reopens earlier spans picked by a fixed rule, not by the reader. | Matched to R8 |
| R8 | Reader-chosen rewind | Forward. At any step it may ask for an earlier span by ID, compare the two, record a change or "no change", and resume. | 1 plus rewinds |
| R9 | Forward, then backward | P1 to Pn with notes, then Pn to P1 with those notes. | 2 |
| R10 | Gist, then reopen | Forward, saving a short gist per span. After the whole file it reopens chosen original spans. | 1 plus reopened spans |
| R11 | Retrieval, no ordered pass | Jumps to the passages that match the questions. Variants: ranked or document order; reader picks the next lookup. It needs the questions first, so it runs only with that switch on. | Varies |
| R12 | Parallel readers, then reconcile | Separate contexts read chunks, or the whole file through different lenses. A reconciler reopens the source to settle disagreements. | Several; reported separately |

At 40 passages R6 loads 20.5 times the file and R5 loads 1.975 times.

## How a run works

These are the defaults for Stages 1 and 2. Stage 3 changes them one at a time.

1. **Passages.** A file is split into numbered passages: paragraphs in prose,
   clauses in contracts, top-level definitions in code. Span IDs are stable and
   appear in everything the reader sees.
2. **Steps.** Each step is a separate model call. It holds the instructions,
   the reader's own notes so far, and the passages the pattern loads at that
   step. Earlier raw text is present only when the pattern loads it. That makes
   loaded text countable and keeps forward-only reading honest.
3. **Notes.** After each step the reader updates a ledger: the claims it
   currently holds about the file, each with span IDs, and a revision log. A
   revision names the claim, the old reading, the new reading, the earlier span
   and the later span that caused it. The reader may also log "considered, no
   change" with both spans.
4. **Questions.** The questions stay hidden until reading ends. The answer
   call has the same form for every pattern: the questions and the reader's
   final ledger, with no raw text. There are two exceptions by design. R0 gets
   the file and the questions together, and R11 needs the questions to
   retrieve.
5. **Budget.** Ranked arms share one ceiling per file on total tokens across
   all calls, counting repeated text, notes and tool results, and one ceiling
   on searches. These are ceilings. No arm is padded to reach them. When an arm
   hits a ceiling the run records the passage it stopped at and its coverage.
6. **Rewind allowance.** R8 may reread as much earlier text as R5 does: one
   passage per step on average. R7 replays the count, step positions and
   lengths of R8's rewinds on the same file and repeat. Where each rewind lands
   comes from a seeded uniform draw over earlier passages. It may coincide with
   R8's choice. R7 never sees R8's choices or conclusions. R5, R7 and R8 then
   reread similar amounts and differ in which text is reread.

## Switches

Each is a named setting, so a win can be traced to one cause.

| Switch | Settings (default first) |
| --- | --- |
| Passage size | Paragraph; sentence; section |
| Pause style | Interpret into the ledger; paraphrase; verify a claim; reconcile two spans |
| Memory between steps | Ledger; full history; summaries; clean reset |
| Investigation | None; local lookup in the file or repository; web search at every step; search only for a named uncertainty; batched at the end |
| Evidence timing | Not applicable without search; with search, the same frozen queries and results shown immediately or after the pass |
| Questions | Hidden until the end; known before reading |
| Answer-time access | Ledger only; file reopenable |

## Stages

### Stage 1: pilot (development, not blind)

Twelve development files, three each of code, contracts, manuals and papers.
R1 and R8, three repeats each: 72 runs.

The 12-file pilot measures **variance, cost, and false alarms — not a verdict
on the best reading method**. Specifically, it measures run-to-run variation,
token cost and elapsed time per arm, false-alarm behavior on lookalikes, how
often the two arms disagree on a file, and how correlated the decisions inside
one file are. Because the 72-run pilot runs only R1 and R8 (12 files x 2 arms
x 3 repeats), R6's cumulative raw-text load and projected ceiling cutoff are
computed analytically and deterministically from the passage lengths with zero
model calls. The pilot does not declare a winner.

Twelve files cannot size the blind round alone. If the arms disagree on 3 of
12 files, the 95% interval for the disagreement rate is 5.5% to 57%. For a
10-point gain that means anywhere from 43 to 448 files, by the formula under
[Analysis and sizing](#analysis-and-sizing). The blind freeze therefore fixes a
maximum file count and one interim look.

### Stage 2: blind round

Paragraph-sized passages, no search, one model.

- **Ranked arms:** R1, R3, R5, R6, R7, R8.
- **Reference, not ranked:** R0. Its budget and its access to the questions
  differ, so it is reported beside the ranking, never inside it.
- **Primary comparisons:** R8 against R1, and R8 against R7. They are
  corrected together. Every other comparison is exploratory and labelled so.
- **R6:** a short-file tier, set from the pilot's analytical raw-text load
  estimates and shared ceiling, holds files that R6 can finish under the
  ceiling. On longer files R6 runs to the ceiling. Results cover every file,
  with cutoffs and coverage, not only the files it finished.
- **Decision types:** the blind round includes all three decision types —
  `real_late_qualifier`, `lookalike`, and `reason_fails_conclusion_stands` —
  and the scorer reports each type separately (`missed_correction`,
  `false_alarm`, `dropped_conclusion`, and `kept_failed_reason`).

### Stage 3: one switch at a time

Carry forward the best sequential reader from Stage 2 and R1. Change one switch
per comparison.

- Passage size, pause style and memory. Clean reset stays in as a control.
- Investigation: none, local lookup, web search at every step, and search only
  for a named uncertainty. Search at every sentence stays in as a control.
- Evidence timing: replay the same frozen queries and results immediately or
  after the pass. Live adaptive search is a separate test, because changing the
  timing also changes what the reader asks.
- Results are reported separately for decisions whose evidence is in the file,
  in the repository, or on the web. Web search is beside the point for most
  code and contract questions, and one pooled number would hide that.
- Questions known first, and the file reopenable at answer time.

### Stage 4: remaining patterns

R2, R4, R9, R10 and R11 against the Stage 2 leader and R1, under the same blind
rules. R12 is reported apart from single readers, with its total cost and
elapsed time. The main result is repeated on a second model before anyone
claims it holds in general.

Each blind stage uses files that no earlier stage has scored. A pattern retired
from later rounds stays in the record with the reason it stopped.

## Test files and answer key

- **Written from scratch.** A file adapted from a public document can be
  recognised from memory or found by search, which exposes the planted text.
- **Four kinds:** code, contracts, manuals and papers.
- **Several decisions per file,** of three types:
  1. *Real late qualifier.* Later text changes the correct reading of earlier
     text.
  2. *Lookalike.* Later text resembles a qualifier but does not apply. The
     earlier reading stands.
  3. *Reason fails, conclusion stands.* Later text removes a stated reason, but
     the conclusion is still supported another way.
- **Answer key, per decision:** the question, the correct final reading, the
  type, the earlier span, the later span, the distance between them in
  passages, and where the deciding evidence lives (file, repository or web).
  Distances are spread out, because R5 reaches back only one passage.
- **Item check before the freeze.** A second agent gets each file and question
  with the two key spans marked. If it does not reach the key's reading, the
  item is fixed or dropped.

Development files may use real material. Examples in this repository are
invented.

## Scoring

**Blind, every arm.** For each decision the scorer sees the question, the key,
and the reader's final answer with its cited span IDs. Arm, run and order are
hidden and shuffled, and every arm's answer has one format. The scorer marks:

- whether the final reading is correct;
- whether the answer cites the key spans;
- the error type: a *missed correction* (a real qualifier answered with the
  superseded reading), a *false alarm* (a lookalike answered with a changed
  reading), or, for the third type, a dropped conclusion or a kept failed
  reason.

A sample is scored twice and the agreement reported.

**Revisions, only where recorded.** For arms that keep a step ledger, the
revision log is scored against the key: correct, missed and false revisions,
and how many steps after the qualifier the change was made. A ledger's shape
reveals its arm, so this part is not blind. It describes how a reader got to
its answer and is not part of the primary comparison.

**Reported per arm:** decision accuracy, false alarms, missed corrections,
evidence credit, tokens (new and repeated), searches, elapsed time, cutoffs and
coverage, and cost per added correct decision over R1 and over R0.

## Analysis and sizing

The file is the unit. A file's score is the share of its decisions answered
correctly, averaged over repeats. The two primary comparisons are tested on
per-file paired differences and corrected together. False alarms on lookalikes
are the guard measure.

Planning figures, for a yes-or-no outcome per file at 80% power:

```text
files = (z_alpha + z_power)^2 * d / g^2
d = share of files where the two arms disagree
g = gain to detect
```

| Disagreement d | One comparison, (1.96 + 0.84)^2 = 7.84 | Two corrected, (2.24 + 0.84)^2 = 9.49 |
| --- | --- | --- |
| 20% | 157 files | 190 files |
| 30% | 235 files | 285 files |

Both columns are for a 10-point gain. Several decisions per file lower the
count, but decisions in one file are not independent. With m decisions per file
and within-file correlation r, a file is worth m / (1 + (m - 1) r) independent
decisions. Four decisions per file at r between 0.3 and 0.6 turn 157 to 235
into about 75 to 165 files.

These are estimates under stated assumptions, not the sample size. The blind
freeze computes the count from the pilot's per-file differences, fixes a
maximum, and fixes one interim look with a stopping boundary that keeps the
overall error rate.

## Decision rule

Margins are set before the blind freeze: the smallest accuracy gain worth
acting on, the largest acceptable rise in false alarms, and the cost and
elapsed-time difference that counts as material.

- A pattern advances if it beats R1 by at least the accuracy margin with false
  alarms inside the limit, or if it matches R1's accuracy at materially lower
  cost or elapsed time.
- A pattern is recommended as a default only if it is also no worse than R0.
  If the file and questions in one call match every ranked arm, the finding is
  that the loop does not pay at that file length.
- An inconclusive result is reported as inconclusive. Every loss is reported.

## Roles, freeze and isolation

**Roles.** Separate agents build the harness, write the test files and key,
check the items, and score. The item writer gets the item specification in this
protocol and the output format. It never gets the development files, the
harness or pilot results.

**Freeze.** A freeze is a commit on this repository's remote `main`, made
before the round's first run. Results land in a later commit. Commit times are
set by the committer, so the pushed commit is the record, not its timestamp.

- The pilot freeze pins this protocol, the development file hashes, the runner,
  the model and the ceilings.
- The blind freeze pins the protocol version, margins, primary comparisons,
  analysis, maximum file count, interim boundary, repeat count, model ID and
  sampling settings, token and search ceilings, the short-file boundary, the
  seed for R7, and the SHA-256 of the runner, scorer, scoring rules, every
  blind file and the answer key.
- The runner reads the freeze from the remote, recomputes the hashes and
  refuses to start on a mismatch.
- A change after a freeze is a new freeze. Runs under the old one are reported
  as such.

**Isolation.** Blind files and the answer key live in a private store outside
this repository. A reader gets its assigned file's passages and its approved
tools. It gets no file system, no answer key, no other runs and no repository
credentials. Before launch the harness builder runs an access test, in which a
reader told to open the key and list other runs must fail, and records the
result. If isolation cannot be enforced, the round is labelled development, not
blind. Prompts and harness are tuned on development files only.

**Public and private.** This repository holds the protocol, the freezes, the
harness, the scoring rules, invented examples and sanitized results. Blind
files, answer keys and development cases taken from unpublished manuscripts
stay private. Whether blind files are published or kept sealed for reuse is
decided when the study closes.

## Open decisions

The owner sets these. The first group is needed before the pilot freeze, the
second before the blind freeze.

Before the pilot (decisions proposed 2026-12-10, pending owner confirmation, final model ID
and spend approval before pilot freeze):

1. **Model and sampling settings:** One pinned model (`gemini-4-neon-medium`
   via `agy` CLI, effort `medium`, recorded `model_revision` in every receipt),
   fixed decoding settings, 3 recorded repeats per `(file, arm)` (72 runs).
   Final pinned model revision to be confirmed at spend approval.
2. **Per-run token ceiling, search ceiling, retries, and hard spend cap:**
   No search (`search_ceiling = 0`). Measure cumulative tokens in a
   deterministic offline dry run across the 12 dev files
   (`harness/dry_run_budget.py`) and set one **per-run token ceiling**
   (`49,000` billable tokens per single `(file, arm, repeat)` run across 72
   runs, NOT one shared allowance across all 6 runs of a file). All billable
   tokens — input, output, thinking tokens (billed at output rate), and up to
   1 retry per failed call — count against the same per-run ceiling and a hard
   `$20.00` cumulative `spend_cap_usd` across all 72 runs. Price the 72 runs
   using Gamma's recorded rates (`$2.50` / 1M input, `$0.25` / 1M cache read
   kept separate from `input_tokens`, `$15.00` / 1M output and thinking) for
   explicit spend approval before launching.
3. **Answer-time access:** Ledger only at answer time for both R1 and R8 (no
   raw text reloaded during the answer call).
4. **File lengths:** Keep the existing 16-17-passage dev files for the pilot;
   test longer files separately.
5. **Private store and isolation:** Keep blind files and answer keys outside
   Git, inaccessible to readers and the harness author; give the scorer only
   the answer key and anonymized answers.

Before the blind round:

1. The accuracy margin, the false-alarm limit, and the cost and elapsed-time
   thresholds.
2. The maximum file count, the interim boundary, and repeats per file.
3. Decisions per file.
4. The short-file boundary for R6.
5. The spending ceiling for the round.
