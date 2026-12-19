# Inkling goals

Build one resident Inkling 2 Mini that becomes more capable, needs less outside
help and learns unfamiliar jobs faster through experience, while identifying the
best usage of Inkling 2 across its own operating modes and provisioned variants
under matched lifecycle costs.

## Current owner priority (2026-12-18)

**[G4. Specialization](#g4-specialization) is the active priority.** On
`2026-12-18` the owner approved moving it there from
[G2. Intervention](#g2-intervention) and added a second question. Their words,
as recorded by the session that received them:

- "find the best possible usage of inkling 2"
- "inkling 2 vs other inkling 2"

On `2026-12-18` the owner clarified the topology question. It covers
[nonlinear folding](FOLDING.md) within a layer, across layers and diagonally.
<!-- Owner, 2026-12-18: "no topology is layer folding, non linear neural net"
     "folding can happen within a layer and across layers, also diagnoally" -->

Later that day the owner gave two examples. Folding the middle layers
horizontally mixes the layer's own mixture-of-experts buffers. Folding
across the net skips layers. The owner is testing different combinations
of reusing the layers, which repeat three times in each pass.
<!-- Owner, relayed 2026-12-18: "And each pass it actually repeats the middle layers 3 times"
     "So it's a way to compress the model in a sense"
     "Right now I'm testing different combinations of reusing the layers"
     "Folding the middle layers horizontally (mixing the mixture of expert buffers of the layer itslef) and across the neural net( skipping layers)" -->

The rest of this section is our reading. The owner did not word it.

**Why G2 moved.** The [regime audit](coda_skip/AUDIT.md) closed both synthetic
binary routing panels. A [Coda shortcut](coda_skip/RESULT.md) trimmed 5.5%
from a 2,588 s local path (still 2,514 s with 120 calls). Its policy scored
369/480 against 370 for a 1,524 s local wording rule with no calls.
`Qwen3.6-35B-A3B` led plain Inkling on the first panel (178 against 162 of
240) and trailed it on the second (348 against 368 of 480). These panels never
offered a reliably better answer to route toward. Stored examples (101 to
128/160 and 82 to 92/120) remain the only clear learning lift above noise.

**What "other Inkling 2" covers.** Pass counts, thinking effort settings,
prompts or retrieval against adapters, runtime and quantization choices, and
any other provisioned, authorized Inkling 2 checkpoint. They join the external
rivals in the [Standard Rival Table](INTENT.md#standard-rival-table).

**2026-12-19 owner correction:** “we can already have all the teaching transformations ready to go, we don't HAVE to learn on the fly.” Teaching transformations may be prepared offline. G4 starts by finding transformations that actually specialize
Inkling. Live acquisition is a separate research arm, not an entry condition.

**G4 execution order.**

1. **Find a useful transformation on one specialty.** Choose a task with
   measured headroom against strong thinking-enabled Inkling. Prepare candidate
   weight edits and execution changes offline. On fresh blinded cases, compare
   unchanged, weight-only, execution-only, and combined conditions with matched
   warm rules or examples, retrieval, standard LoRA and Activated LoRA. Qualify
   only a gain in quality at equal total cost or equal quality at lower total
   cost. Record preparation separately from use, and count both.
2. **Verify live use and undo on one resident model.** Load the prepared
   transformation mid-chat, switch jobs, return to a fresh case, then remove it.
   Verify exact restoration of any edited weights and runtime settings. Check
   the conversation and unrelated job against a clean replay, and charge for
   activation, switching, any context rebuild, and undo verification.
3. **Qualify a second transformation independently, then test composition.**
   Require one unfamiliar request whose answer needs both skills in addition to
   separate probes. Test both activation orders and remove either skill while
   checking the survivor against a clean replay.
4. **Scale to 20 qualified specialties, then toward 1,000.** Apply the same
   evidence and cost requirements on interleaved jobs. Study learning from live
   corrections separately under G3, and transfer of the learning strategy under
   G5. Neither is a prerequisite for prepared G4 transformations.

The [helper screen](helper_screen/RESULT.md) informs matched comparisons and
intervention research; it is not a prerequisite for preparing a transformation.
Evaluate [predicted states](FOLDING.md#what-predicting-a-representation-can-and-cannot-buy)
separately as a way to decide when extra computation is useful.

## What counts as a win

### G1. Self-awareness

Predict when the complete answer is likely to be wrong on unfamiliar requests.
At the same review budget, catch more errors than a simple confidence threshold.
Report missed errors and how often correct answers trigger a warning.

### G2. Intervention

Choose when to keep the local answer, use another local method or seek authorized
mesh help. Decide whether to consult before sending a request. Once a reply
arrives, decide separately whether to adopt it. Improve quality at the same cost
or reduce cost at the same quality compared with the strongest local fallback
and simple confidence routing. Count repairs, spoiled answers and every attempted
call, including failures and rejected replies.

Test whether a different way of reading intermediate states improves those
decisions beyond final confidence. Measure prediction of Inkling's own answer,
detection of errors and gains from intervention separately. Verify the outcome
of every available alternative on the teaching sample, including cases the
current policy skips. Freeze the methods before testing on unfamiliar jobs.
Charge for training, extra computation, memory and context reconstruction.

### G3. Learning

Decide which verified corrections, confirmations and external answers to retain. Compare
later unfamiliar requests with and without each lesson. Show that selective
retention earns its cost against keeping examples or retrieving them on demand.
Check for regressions and undo the lesson exactly. To isolate lesson type,
compare equal amounts of feedback on matched work. Test lessons individually
and together because their effects can overlap.

### G4. Specialization

Switch and combine at least 20 specialties in live conversations on one resident
model. Demonstrate a decisive advantage over the [matched rivals](INTENT.md#standard-rival-table)
across quality and full lifecycle cost.

On 2026-12-19 the owner clarified that G4 includes “weight and model
transformations for specialization.” Learning from live work and finding
useful model transformations are both research objectives. G4 accepts prepared
transformations; it tests live activation, switching, composition and removal,
not necessarily live acquisition. Progress on saved lessons does not establish
that transforming the model helps.

Test four matched conditions on fresh, blinded cases: unchanged model,
weight edit only, execution change only, and both together. Execution
changes include pass schedules and [nonlinear layer folding](FOLDING.md).
Compare against the strongest thinking-enabled Inkling, saved rules or
retrieved examples, and matched standard and Activated LoRA. A transform
earns credit by improving quality at the same total cost, or matching
quality at lower total cost. Count learning, application, switching,
inference, verification, and undo, including rebuilding conversation state
when needed.

Twenty specialties are the first proof, not the ceiling. The long-term target
is **1,000 distinct specialties** that one resident Inkling can learn, recall
or load on demand, combine where appropriate, and undo independently without
losing the conversation. This does not require 1,000 simultaneous activations.
Track candidates separately from tested and qualified specialties in the
[1,000-candidate catalog](SPECIALTIES.md).

Show local performance with external calls
disabled and report assisted results separately. Removing any specialty must
preserve the conversation and unrelated abilities. Remove each model
change independently. Verify exact restoration of any edited weights and
of the previous execution configuration, and compare behavior with a clean
rebuild using the same effective conversation and remaining skills. Measure
which changes matter to each specialty, alone and in combination.

For [nonlinear layer folding](FOLDING.md), test which operations interact,
which weights change and when those changes take effect, both separately
and together. To test composition, first qualify each skill alone. With
both active, test each skill again and then require both in one unfamiliar
request without a solved joint example. Remove either skill and compare
the survivor with the same skill installed alone.

#### Specialization shortlist

Owner-selected candidates (2026-12-18). These are proposed workloads, not
qualified specialties or additions to the frozen helper screen.

- **WGSL writing and repair.** Generate or fix a shader; check compilation
  and behavior on held-out inputs.
- **Rhyming poetry.** Write to a supplied rhyme scheme and test whether a
  user correction transfers to new lines without repeating the example.
- **Odd-one-out word puzzles.** Identify the outlier and explain the shared
  category on fresh word lists with one defensible answer.

### G5. Recursive improvement

Show that experience changes how Inkling learns. First demonstrate that the
revised learner improves on the original. Then show that carrying its strategy
forward reduces the feedback, time or compute needed to reach the same quality
on unfamiliar jobs. Compare against both a frozen strategy and one reset between
job groups. All three learners keep their specialties and receive matched budgets.
Isolate the effect of the strategy for selecting or applying changes from the
benefit of simply having more stored examples.

For folding, can experience teach Inkling where, when and how to change
connections, or when to leave them alone? Test the learned strategy on
unfamiliar specialties under the same frozen and reset controls.

### G6. Independence

Sustain fewer external consultations per request at equal or better quality as
experience grows. Match task mix and difficulty across periods. Track credits,
context shared, human corrections and total adaptation and serving costs so a
drop in calls cannot hide a shift in cost.

## Where the evidence stands

**Rung 2, new understanding.** The [ladder](INTENT.md#the-ladder) defines all
five rungs. These six goals describe capabilities. The [promotion criteria](INTENT.md#research-milestones-rung-3-vs-rung-4)
require fresh blinded work, full cost accounting, exact undo and independent
replay. Rung 3 establishes competitive specialization. Rung 4 additionally
requires causal evidence of a better learning strategy. Use the simplest method
that wins under those conditions.

**"Plain Inkling" below means a forced answer.** Every study in this table
wrote `Thinking effort level: 0` and then forced the reply to open as visible
text, so Inkling could not start a thinking segment. The first five rows used
the pinned CPU reader with the prefix `Answer:`. The consultation replay used
GPU records from `inkling_warp_v16` that forced `<|content_text|>`. The
official template writes 0.9 when no level is given, and level 0 does not
forbid thinking. An [earlier bounded-action study](inkling_warp_v12/turns/PLAN.md)
rendered effort none without forcing the reply, and 15 of its 20 completed
base turns [opened a thinking segment](inkling_warp_v12/turns/episode/base-scores.json).
The [helper screen](helper_screen/RESULT.md) is the first to compare effort
levels. Its [declared thinking arms](helper_screen/ADDED.md)
were still running on `2026-12-18`. On [24 practice items](helper_screen/evidence/practice/README.md),
which decide nothing, the forced answer got 10 and thinking at 0.9 got 24.

| Goal | Strongest current evidence | Remaining question |
| --- | --- | --- |
| G1. Self-awareness | [Low confidence](coda_skip/RESULT.md#finding-a-useful-call-and-acting-on-it) found 53 of 112 errors in 120 reviews. It missed 59 and flagged 67 correct answers. | Can another signal catch more errors at that budget? |
| G2. Intervention | The [Coda policy](coda_skip/RESULT.md) repaired seven answers and spoiled six. Its choices made the required score unreachable. | Can Inkling identify a useful alternative before paying for it? |
| G3. Learning | [Showing all six examples](lesson_choice/RESULT.md) scored 92/120. Retrieving one got 89 and learning which one to keep got 86. | Which lessons earn the extra time and storage on later work? |
| G4. Specialization | [Undo reversed all 17 selected vote changes](lesson_toggle/RESULT.md) and left all 20 partners unchanged. A second process recovered every visible turn. | Can one model combine specialties inside a single judgment and beat the full rival set? |
| G5. Recursive improvement | A [strategy learned on eight jobs](lesson_choice/RESULT.md#complete-answers-and-what-changed) got 88/120. Updating it on 12 more jobs got 86 and resetting to the latest example got 85. | Can a better learning strategy cause further gains on new jobs? |
| G6. Independence | The [consultation replay](consultation/RESULT.md#did-the-strategy-transfer) tied staying local at 107/120 in the last three groups, using two extra calls. | Do consultations and costs decline across equally difficult periods while quality holds? |

### What the decision studies isolate

On [240 items asked both ways](coda_skip/RESULT.md), taking the low-confidence
referrals automatically cost eight correct answers net. The learned Coda
policy found 17 local errors in 120 calls. Only seven could be repaired,
so perfect adoption could reach just 375, below the required 378. It missed
all 19 possible repairs on ineligibility questions. The local rewrite solved
both wordings on 185 items against 169 for Coda. Its use requires a verified
complement between the two questions.

[Skipping 134 reads](coda_skip/BOUNDS.md) preserved all 120 selections
and all 480 answers, at the cost of 52.90 MB more intermediate storage.
The call budget was fixed, so the speedup says nothing about learning to
need less help.

### What the lesson studies isolate

On [20 transfer jobs](lesson_choice/RESULT.md), plain Inkling got 82/120
and keeping the latest confirmation got 88. The two departures from that
simple rule each spoiled one answer and repaired none. Showing all six
examples took 646 seconds longer on the CPU than retrieval. Qwen alone got 90.
The full prompt fixed 19 of Qwen's errors and lost 17 of its correct answers.
Its lead disappeared when one job was omitted.

In a [ten-turn conversation](lesson_rewind/RESULT.md), removing an earlier
example changed the score on all 20 jobs and the answer on none. Every
partner and restored job matched its original. Restoring the file took a
median 0.322 ms. Checking the changed job, its partner and the restoration
took about 26 seconds per intervention. Each pair used separate decisions.

In a [second session](lesson_toggle/RESULT.md), we selected one known
answer change from each of 17 jobs, plus three unchanged controls.
Removing the only example repaired nine answers and spoiled eight.
Reinstating it restored the original answer every time. Both sessions
recovered all 11 conversation boundaries from visible text. The second
sample tests reversal of known effects. It cannot estimate how often
removing a lesson helps.

### Earlier development records

- **First readout study.** In the [original comparison](readouts/RESULT.md), Inkling
  alone scored 162/240 and Qwen alone 178/240. At 60 calls, final confidence
  found 32 of 78 errors. Every other method found fewer. The learned
  policy using tuned readouts repaired 11 mistakes and spoiled six. The
  secondary Coda policy repaired 11 and spoiled one, reaching 172. It
  added 519 seconds on the CPU. No learned estimate of intervention value
  beat [predicting zero gain](readouts/evidence/forecast.json) on mean
  squared error. In an [exploratory check](readouts/RESULT.md#how-much-depended-on-inklings-yes-or-no),
  Qwen offered 14 net repairs when Inkling answered No and two when
  it answered Yes. The Coda learner spent 53 of its 60 calls on No.
- **Earlier G1 and G2 evidence.** The [confidence rule](inkling_warp_v16/options/RESULT.md)
  [flagged 55 of 160 requests](inkling_warp_v16/options/predictions.json).
  Substituting Qwen's [recorded answers](inkling_warp_v16/ledger/comparison.json)
  on just those 55 repaired 11 mistakes and spoiled 13 correct answers. The score
  fell from 128/160 to 126/160. Both models had the same examples.
  The [two models ran separately](inkling_warp_v16/giant/RESULT.md), so the replay
  gives no live consultation cost.
  In the [local selection pilot](local_selection/RESULT.md), the score margin
  and the internal reader both got 141/160. The reader repaired three and
  spoiled three relative to the margin. No threshold was retuned.
  [Simulating consultation after that fallback](consultation/RESULT.md)
  yielded 140/160 on six calls. The strategy selected none of the six
  requests where Qwen could have repaired the local answer. The
  [regime audit](consultation/AUDIT.md) found four genuine local errors
  among its six calls. Qwen also missed all four.
  At a [55-request review budget](consultation/RESULT.md), confidence,
  calibrated risk and raw pass disagreement caught 28, 27 and 10 of the
  original 32 errors. After local fallback they caught 15, 14 and 6 of 19.
  The old 160 are closed to routing experiments.
- **G5 and G6.** In the last three groups of the [consultation replay](consultation/RESULT.md#did-the-strategy-transfer),
  carrying a strategy across jobs scored 107/120, three ahead of resetting it.
  Staying local also got 107. Difficulty varied by group. Transfer of
  an improved learning strategy and declining reliance on outside help
  at matched quality remain unproven.
- **Earlier G3 and G4 evidence.** [Keeping feedback](inkling_warp_v16/ledger/RESULT.md) raised
  the number of fully correct answers from 101 to 128 out of 160. Separate
  trials demonstrated
  [undo of the latest correction](inkling_warp_v16/book/RESULT.md) and
  [conversation recovery](inkling_warp_v16/chat/RESULT.md). Selective retention
  and a competitive advantage from combining specialties remain open.
  The same margin fallback scored 141 with full history and 133 with
  selective history despite the smaller history leading 129 to 128 alone.
  In a [separate plain reader](lesson_removal/RESULT.md), no lessons,
  corrections alone, confirmations alone and all lessons scored 101, 82,
  106 and 104 out of 160. There were 97 corrections and 223 confirmations.
  [At the same count in every job](lesson_balance/RESULT.md), 97
  confirmations averaged 103.07 correct against 82 for the 97 corrections.
  The gain came from spoiling fewer correct answers. Lesson content and
  difficulty still differed, and corrections led on six of the 20 jobs.
  Each of 320 individual deletions matched a rebuild and each reversal
  restored the original file bytes.
