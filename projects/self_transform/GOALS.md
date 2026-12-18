# Inkling goals

Build one resident Inkling 2 Mini that becomes more capable, needs less outside
help and learns unfamiliar jobs faster through experience.

**[G2. Intervention](#g2-intervention) is the priority.** Across 20 development
jobs, Inkling's confidence warning caught 28 of 32 errors, yet accepting Qwen's
answer on every warning would have cost two correct answers overall.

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

### G3. Learning

Decide which verified user corrections and external answers to retain. Compare
later unfamiliar requests with and without each lesson. Show that selective
retention earns its cost against keeping examples or retrieving them on demand.
Check for regressions and undo the lesson exactly.

### G4. Specialization

Switch and combine at least 20 specialties in live conversations on one resident
model. Demonstrate a decisive advantage over the [matched rivals](INTENT.md#standard-rival-table)
across quality and full lifecycle cost. Show local performance with external calls
disabled and report assisted results separately. Removing any specialty must
preserve the conversation and unrelated abilities.

### G5. Recursive improvement

Show that experience changes how Inkling learns. First demonstrate that the
revised learner improves on the original. Then show that carrying its strategy
forward reduces the feedback, time or compute needed to reach the same quality
on unfamiliar jobs. Compare against both a frozen strategy and one reset between
job groups. All three learners keep their specialties and receive matched budgets.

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

- **G1 and G2.** The [confidence rule](inkling_warp_v16/options/RESULT.md)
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
- **G3 and G4.** [Keeping feedback](inkling_warp_v16/ledger/RESULT.md) raised
  the number of fully correct answers from 101 to 128 out of 160. Separate
  trials demonstrated
  [undo of the latest correction](inkling_warp_v16/book/RESULT.md) and
  [conversation recovery](inkling_warp_v16/chat/RESULT.md). Selective retention
  and a competitive advantage from combining specialties remain open.
  The same margin fallback scored 141 with full history and 133 with
  selective history despite the smaller history leading 129 to 128 alone.
- **G5 and G6.** Transfer of a better learning strategy and declining reliance on
  outside help at matched quality remain unproven. In the consultation
  replay, carrying the strategy beat resetting it by three on the last
  120 requests, but tied staying local and required two more calls.
