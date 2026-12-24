# Inkling goals

**First, qualify compact, reversible self-transformations on Inkling’s weights
—not merely compress LoRAs.** Then teach Inkling to discover those functions
itself.

[Intent and evidence requirements](INTENT.md) · [Current evidence](#where-the-evidence-stands) · [Study index](README.md)

<a name="current-owner-priority-2026-12-18"></a>

## G4. Specialization

**Active priority, 2026-12-19.** Prepare the function offline. Use it live
on one resident Inkling 2 Mini. Stock Inkling supplies the control.

### What done means

**The first result is one useful skill, held by a change to Inkling's stored
weights.** With the LoRA removed, the change matches or beats the LoRA on
unseen questions. Undoing it restores every weight exactly.
Examples in the prompt must not already give the skill, so Hemlock is practice.
Then replace a second useful skill.

**“Match” means at most 2 fewer right, checked at 32, 64 and then 128
questions.** Each step adds new questions to the ones before. Stop as soon as
the change is more than 2 behind. Only the full 128 can show a match. The owner
set the steps and approved the margin on 2026-12-23, for the LoRA and for stock
Inkling, in future tests only: results already graded stand. If two equally
good models each miss about 1% of questions, one passes against the other 94%
of the time. A change that misses 5% passes 15% of the time.

| Needed to | Checks |
| --- | --- |
| Start fitting | The LoRA clearly beats stock Inkling (including strong stock with thinking and solved examples) on pinned screening questions. |
| Prove G4 (claim a qualified skill) | Sealed unseen questions; right answers gained and lost against the source LoRA, **equal-size ordinary LoRA, unmerged adapters, stronger prompting/examples, and stock**; nearby abilities; total latency, memory, install/remove cost, and byte-for-byte exact undo; independent review. |
| Scale beyond G4 | Activation, switching, removal, and composition in one resident model (1 -> 2 -> 20 skills), expanding the skill library only as skills qualify. |

After two misses without a new idea, change the approach. Stop experiments that
cannot change a decision. Every update reports elapsed time, measured evidence
(what the LoRA improved, whether the replacement beat equal-size rivals and
prompting, and whether exact undo held), and the single remaining blocker.

**Owner, 2026-12-21.** Asked why we had not “failed faster” and clarified
that “redirection is fine from human and agent”.

**Execution.** Reassess new evidence immediately. Change the approach inside the
assignment while preserving the goal, controls and permissions. Before a costly
run, freeze the cheapest decisive comparison and its exact stopping bound.
For new bin studies [screen the replacement first](lora_function/SCREEN.md).
Keep other teacher searches separate. While a timed run holds the machine,
prepare the next independent fit on development evidence without competing for
resources. Skip work that cannot change any pending decision. Record why.
Keep frozen runs intact and qualify survivors independently.

### Replace one specialist

Pick a behavior from the [capability shortlist](lora_function/ADAPTER_RANKING.md#capabilities-we-are-after),
then pick its teacher from the [64-adapter inventory](lora_function/ADAPTER_RANKING.md#ranked-candidates).
A useful capability can be better task performance or the same quality at lower cost.
Adapter ranks estimate ease of distillation, not verified benefit. Variants and controls do not count as separate capabilities.

1. **Locate the skill.** Start with a LoRA that fixes real mistakes.
   Compare the full adapter, the suspected updates alone, and the adapter
   without them. Remove and restore groups of updates to find which ones
   carry the repairs.
2. **Measure what changes.** Feed the same input tensor to the original
   and adapted layer. Record the difference in outputs for each recurrent
   visit. This is the target for the function.
3. **Fit several reversible functions.** For example, pair two integer
   weight codes. Keep `x` fixed, add `round(a × sin(b × x))` to `y` and
   subtract the same integer to undo. Reject overflow. Try cosine, tanh,
   arctangent and compositions too. Allow row and column coefficients.
   Compare with translation, rotation and quantized low-rank edits at
   the same storage budget. Remove the nonlinear term and refit to
   measure its contribution.
4. **Take the LoRA out.** Apply the function to stock weights. Measure
   layer error on held-out inputs, then let Inkling generate complete
   answers on fresh blinded requests. Count which LoRA repairs survive
   and which correct answers break. Match prompts and thinking budgets.
5. **Decide whether to keep it.** Compare with the source LoRA and the
   [full rival set](INTENT.md#standard-rival-table), including warm examples.
   Require better quality at equal total cost or equal quality at lower
   total cost. Report the function’s size alongside the LoRA’s, counting
   every coefficient, index, lookup table and undo record.
   Report quality and cost together for each capability. Set a minimum
   savings cutoff only if a deployment budget, break-even calculation, or
   measurement uncertainty justifies it before fresh answers are opened.
   The Swift screen's 25% cutoff is historical, not a stop rule for Swift
   or a requirement for other G4 capabilities (owner, 2026-12-20).

### Switch, combine and scale

- **One skill.** Activate it mid-chat, switch jobs, return to a fresh
  request and remove the skill.
  Test unrelated abilities while active. Verify byte-for-byte recovery of
  the deployed weights, including quantization scales, and restore runtime
  settings. Check conversation continuity against a clean replay.
- **Two skills.** Qualify each alone. In both installation orders, test
  each skill again. Require a new request that needs both in one answer, with
  no solved joint example. Remove either and compare the survivor with
  a clean installation.
- **Twenty skills.** Interleave the jobs in live conversations under the
  [Rung 3 criteria](INTENT.md#rung-3-reversible-multi-task-specialization-pareto-tradeoff).
  The long-term target is [1,000 specialties](SPECIALTIES.md) available on
  demand. Catalog entries count only once qualified.

[Nonlinear layer folding](FOLDING.md) asks how operations interact within
a layer, across layers or diagonally across recurrent passes. Examples
include mixing a layer’s own expert buffers and skipping or reusing layers.
For a proposed fold, compare unchanged, weights only, execution only and
both together. Trace what connects, which weights change and when.

## Where the evidence stands

**Rung 2.** These development results guide the next experiment.

| Study | What it tells us |
| --- | --- |
| [ST14](inkling_warp_v14/README.md#what-the-specialist-contributes) | The specialist solved 15/16. Removing 72 query, key and value updates preserved every outcome. Those updates alone solved 0/16. Check the target before fitting. |
| [ST9](inkling_warp_v9/README.md) | A rank-one LoRA changed only layer 23’s attention output projection. On one archived miss, the columns omitted by the compact edit alone fixed the answer. Check which inputs the edit covers. |
| [ST8](inkling_warp_v8/TABLES.md) | Sine and rotation each scored 27/32. Rank-one LoRA scored 28/32. [Exact undo](inkling_warp_v8/README.md) covered Q16 after lossy conversion from FP16. |
| [LoRA to function](lora_function/RESULT.md) | Trained on the task, 612 bytes of translation kept 11 and 15 of 15 repairs. No nonlinear form has met its rule for beating that. Asked for Python instead, translation broke no answers and the fold broke 10 of 28. |
| [Swift adapter](lora_function/swift/RESULT.md) | Saved about 19% of decode steps with three to five fewer right in 240. Missed the original 25% screen; continue rank-4 follow-up on fresh cases with matched quality and full cost. Character editing remains a separate track. |
| [Thinking control](helper_screen/RESULT.md) | Inkling solved 474–477/480 with thinking and 230/480 with forced answers. A weak control can exaggerate the benefit. |
| [State tracking #3 blind](lora_function/state/fresh/RESULT.md) | On the blind draw, full #3 scored 118/120 with 44% fewer steps (28,340 vs. 50,494), the 524 KB file scored 118/120 with 42% fewer steps (29,455), and stock scored 119/120—missing its frozen bar by one (the earlier draw was #3 120/120, 46% fewer steps). G4 remains at zero qualified skills. |
| [Solved examples on #3](lora_function/state/examples/RESULT.md) | On 36 open questions, three solved examples in the prompt gave stock Inkling 89% of the custom file's step saving without editing weights. |
| [Equal-size r2b4 on #3](lora_function/state/even/RESULT.md) | An ordinary equal-size quantized low-rank cut (`r2b4`) tied `#3`'s custom file and was smaller—confirming equal-size ordinary LoRA and unmerged adapters must gate G4 directly. |

The owner’s [shortlist](SPECIALTIES.md) from 2026-12-18 includes rhyming
poetry, odd-one-out word puzzles and WGSL writing or repair. The [WGSL repair
set](wgsl/RESULT.md) missed its quality gate. Four of six misses in the
best setting were cut short. On [48 new tasks](wgsl/sealed/RESULT.md),
thinking repaired 44 and answering at once 27, so an edit could aim to reach
thinking's answers without the thought.

## Other goals

### G1. Self-awareness

Catch more wrong answers than [simple confidence](coda_skip/RESULT.md)
at the same review budget. Count missed errors and false alarms.

### G2. Intervention

Before consulting, predict whether help is worth buying. After a reply,
decide whether to use it. Score each decision using only information then
available. Compare all alternatives on the same teaching sample, including
skipped requests. Beat [local fallback and confidence routing](consultation/RESULT.md)
after charging for every call and any [extra computation](readouts/RESULT.md).

### G3. Learning

After verification, decide which corrections, confirmations or external
answers to retain. Test lessons alone and together on later requests,
with and without each lesson. Match feedback counts, check undo and
beat [keeping or retrieving examples](lesson_choice/RESULT.md) at full cost.

### G5. Recursive improvement

Can experience teach Inkling where to edit, which function to fit and
when to leave the weights alone? Show that the strategy itself reduces
feedback, time or compute to reach fixed quality on new specialties under
the [Rung 4 controls](INTENT.md#rung-4-recursive-learning-improvement).

### G6. Independence

Across periods of matched difficulty and task mix, sustain fewer external
calls per request at equal or better quality. Track human corrections,
credits, context shared and total learning and serving costs.

<!-- Owner decisions. G4 took priority over G2 on 2026-12-18.
2026-12-18: "find the best possible usage of inkling 2"
"inkling 2 vs other inkling 2"
"no topology is layer folding, non linear neural net"
"folding can happen within a layer and across layers, also diagnoally"
2026-12-18, relayed: "And each pass it actually repeats the middle layers 3 times"
"So it's a way to compress the model in a sense"
"Right now I'm testing different combinations of reusing the layers"
"Folding the middle layers horizontally (mixing the mixture of expert buffers of the layer itslef) and across the neural net( skipping layers)"
2026-12-19: "weight and model transformations for specialization."
"we can already have all the teaching transformations ready to go, we don't HAVE to learn on the fly."
2026-12-20, answers to four questions on what done means: "Match or beat it",
"No, it must be a useful skill", "Replace a second, useful skill", "After two misses".
See INTENT.md for the 2026-12-19 decision to start from a working LoRA. -->
