# Inkling goals

Build one resident Inkling 2 Mini that becomes more capable, needs less outside
help and learns unfamiliar jobs faster through experience.

**[G2. Intervention](#g2-intervention) is the priority.** Can Inkling
predict which change will improve a complete answer? A [shortcut](coda_skip/RESULT.md)
saved 5.5% of local batch time while preserving every decision. The
policy it accelerated scored 369/480 with 120 calls. A local wording
rule scored 370 with none. The [regime audit](coda_skip/AUDIT.md)
closes these jobs to further routing experiments.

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
across quality and full lifecycle cost. Show local performance with external calls
disabled and report assisted results separately. Removing any specialty must
preserve the conversation and unrelated abilities. Measure how a change at
one point in the computation affects each active specialty, alone and in
combination.

### G5. Recursive improvement

Show that experience changes how Inkling learns. First demonstrate that the
revised learner improves on the original. Then show that carrying its strategy
forward reduces the feedback, time or compute needed to reach the same quality
on unfamiliar jobs. Compare against both a frozen strategy and one reset between
job groups. All three learners keep their specialties and receive matched budgets.
Isolate the effect of the strategy for selecting or applying changes from the
benefit of simply having more stored examples.

### G6. Independence

Sustain fewer external consultations per request at equal or better quality as
experience grows. Match task mix and difficulty across periods. Track credits,
context shared, human corrections and total adaptation and serving costs so a
drop in calls cannot hide a shift in cost.

## Where the evidence stands

**Rung 2.** These six goals describe capabilities. The [promotion criteria](INTENT.md#research-milestones-rung-3-vs-rung-4)
require fresh blinded work, full cost accounting, exact undo and independent
replay. Rung 3 establishes competitive specialization. Rung 4 additionally
requires causal evidence of a better learning strategy. Use the simplest method
that wins under those conditions.

- **G1 and G2.** For [240 items asked both ways](coda_skip/RESULT.md),
  low confidence found 53 of 112 local errors but taking the replies
  automatically lost eight answers net. The learned Coda policy found
  17 errors. Its 120 calls offered only seven repairs. Even perfect
  adoption could reach just 375, below the required 378. It missed all
  19 possible repairs on ineligibility questions. The local rewrite
  solved both wordings on 185 items against 169 for the Coda policy.
  The rewrite requires a verified complement between the two questions.
  [Skipping 134 reads](coda_skip/BOUNDS.md) preserved all 120 selections
  and all 480 answers, with 52.90 MB more intermediate storage.
- **First readout study.** In the [original comparison](readouts/RESULT.md), Inkling
  alone scored 162/240 and Qwen alone 178/240. At 60 calls, final confidence
  found 32 of 78 errors. Every other method found fewer. The learned
  policy using tuned readouts repaired 11 mistakes and spoiled six. The
  secondary Coda policy repaired 11 and spoiled one, reaching 172. It
  added 519 seconds of CPU work. No learned estimate of intervention value
  beat [predicting zero gain](readouts/evidence/forecast.json) on mean
  squared error. In an [exploratory check](readouts/RESULT.md#how-much-depended-on-inklings-yes-or-no),
  Qwen offered 14 net repairs when Inkling answered No and two when
  it answered Yes. The Coda learner spent 53 of its 60 calls on No.
  The later paired test above used different jobs and reversed the
  question on each item.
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
  Use new jobs for the next comparison. The old 160 are closed to routing
  experiments.
- **G3.** On [20 transfer jobs](lesson_choice/RESULT.md), the learned
  one-lesson rule got 86/120 against 82 plain and 88 for keeping the latest
  confirmation. Both departures from that simple rule spoiled one answer
  and repaired none. Showing the nearest example got 89. Showing all six
  got 92, with 646 additional seconds of CPU work compared with retrieval.
  Qwen alone got 90. The full prompt fixed 19 of Qwen's errors and lost
  17 of its correct answers. Its lead disappeared when one job was omitted.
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
- **G4.** In a [ten-turn conversation](lesson_rewind/RESULT.md), deleting
  an earlier example changed the score on all 20 jobs and the answer on
  none. Every partner and restored job matched its original. A fresh
  process reproduced all 20 shortened prompts and all 11 conversation
  states. Restoring the file took a median 0.322 ms. Checking the
  changed job, its partner and the restoration took about 26 seconds
  per intervention. Each pair used separate decisions. Combining two
  specialties in one judgment remains open.
- **G5 and G6.** Transfer of a better learning strategy and declining reliance on
  outside help at matched quality remain unproven. In the
  [lesson comparison](lesson_choice/RESULT.md#complete-answers-and-what-changed),
  carrying a strategy trained on eight jobs got 88/120. Updating on 12
  more jobs got 86. Resetting to the latest example got 85. In the consultation
  replay, carrying the strategy beat resetting it by three on the last
  120 requests, but tied staying local and required two more calls.
