# Inkling goals

Pursue these hypotheses from most immediately plausible to most ambitious:
**G1 → G2 → G3 → G4 → G5 → G6.**

[Intent and evidence requirements](INTENT.md) · [Current evidence](#where-the-evidence-stands) · [Study index](README.md)

## Execution order

Prioritize the earliest unresolved goal. Parallelize independent work where
resources and evidence contracts permit; complete already-frozen experiments
without changing their criteria. Start with the cheapest decisive test,
compare the strongest fair rivals, and redirect after two misses without a new
idea. Fail fast: a new hypothesis first gets the smallest screen that can end
it, usually within 30 to 60 minutes, with its stop rule fixed beforehand. Only
a screen that shows room earns a larger test. Run independent screens at the
same time on different machines. Report elapsed time, the measured gap to the goal and the remaining
blocker. For a running experiment, prepare the next independent test without
competing for its resources.

<!-- goals: generated from the private Mesh registry -->
## G1. Self-awareness

**Hypothesis:** Inkling's internal signals can identify its errors better than
ordinary confidence alone.

**Goal:** Catch more wrong answers at the same review budget on fresh requests
than [simple confidence](coda_skip/RESULT.md). Count missed errors and false
alarms; compare calibrated alternatives using only information available when
the decision is made.

## G2. Intervention

**Hypothesis:** Inkling can predict when outside help improves its work and
whether to adopt a reply.

**Goal:** Beat [local fallback and confidence routing](consultation/RESULT.md)
on matched requests by choosing whether to consult and whether to use the
answer. Include skipped requests, rejected replies, every call, context shared
and [extra computation](readouts/RESULT.md) in the full cost.

## G3. Learning

**Hypothesis:** Selecting verified corrections, confirmations and external
answers for retention improves future performance beyond ordinary example
retrieval.

**Goal:** Beat [keeping or retrieving examples](lesson_choice/RESULT.md) at
matched feedback and full cost on new requests. Test retained lessons alone
and together, measure their effects by removal, and verify exact undo.

<a name="current-owner-priority-2026-12-18"></a>

## G4. Specialization

**Hypothesis:** A compact, reversible transformation of stored weights can
hold a useful specialist capability more efficiently than an ordinary adapter.

### What done means

Prepare the function offline, remove the LoRA, and activate the change on
one resident Inkling 2 Mini. Match or beat the source LoRA on sealed unseen
questions without losing nearby abilities; undo must restore every weight
and runtime setting exactly.

| Needed to | Checks |
| --- | --- |
| Start fitting | The LoRA clearly beats stock Inkling (including strong stock with thinking and solved examples) on pinned screening questions. |
| Qualify a skill | Beat equal-size ordinary LoRA, unmerged adapters, stronger prompting/examples and stock on quality at equal full cost or cost at equal quality. Charge bytes, RAM, latency and install/remove; independently review. |

Match means at most two fewer right at cumulative 32, 64 and 128 questions
against the LoRA and stock. Stop if more than two behind; only the full 128
can establish a match. The December 23 rule applies prospectively.

### Replace one specialist

Find a useful skill not already supplied by examples. Compare several
reversible functions with simpler controls at matched budgets using the
[specialization method](SPECIALIZATION.md#replace-one-specialist). Qualify one
skill, then a second.

### Switch, combine and scale

Demonstrate mid-chat activation, switching, removal and composition of two
individually qualified skills, then at least twenty interleaved jobs. Aim for
[1,000 specialties](SPECIALTIES.md) on demand; count only qualified skills.
Follow the [composition checks](SPECIALIZATION.md#switch-combine-and-scale).

## G5. Independence

**Hypothesis:** Verified skills, retained lessons and selective intervention
can progressively reduce reliance on outside assistance.

**Goal:** Across matched periods of task difficulty and mix, sustain fewer
external calls per request at equal or better quality. Track human corrections,
credits, context shared and total learning and serving costs.

## G6. Recursive improvement

**Hypothesis:** Experience can teach Inkling where to edit, which function to
fit and when to leave weights unchanged.

**Goal:** Show that a learned strategy reaches fixed quality on unfamiliar
specialties with less feedback, time or compute than frozen and reset
strategies under the [Rung 4 controls](INTENT.md#rung-4-recursive-learning-improvement).
<!-- end goals -->

## Where the evidence stands

**No goal is met yet, as of 2026-12-27.**

| Goal | Best evidence so far | What is missing | Next decisive step |
| --- | --- | --- | --- |
| G1 | [Missed](error_signals/RESULT.md): internal signals found 221 of 349 wrong queries, ordinary signals 220. The rule asked for a lead of 8. [Missed again](closed_thoughts/RESULT.md) on thoughts limited to 100 tokens: a fit with the internal signals found 34 of 62 wrong answers in 60 reviews, as many as the fit without them, and the margin over the options alone found 38. That makes four misses, two in routing and two in ranking errors | **A design that can resolve small gains at a price we can pay, or marked answers whose states are already saved.** [The audit](error_signals/AUDIT.md) found no qualifying gain in four tests, on work whose facts stand in the prompt. Also missing is work with many wrong answers left after a thought. [Twelve kinds of work](weak_spots/RESULT.md) didn't show it: 49 of 60 right. But that search would have dropped a kind that is a third wrong 59% of the time after four requests, and opened it 21% of the time, if requests are independent, equally hard and none is cut | **None: no further G1 test is justified at this cost, and G1 stays open.** [The audit](error_signals/AUDIT.md#what-reopens-g1) says what reopens it. Two ideas were weighed and don't run. [Facts from memory](NOT_RUN.md#g1-facts-from-memory) stay untested: an hour would see only a gain about twice the most we expect. [Superseded values in real code](NOT_RUN.md#g1-superseded-values-in-real-code) stopped on supply. [The replay on thoughts limited to 100 tokens](closed_thoughts/RESULT.md) stopped, so no fresh questions are drawn. Limiting the thought had left 62 of 240 stored answers wrong, at about 1.2 processor minutes each. Before that, queries written after a thought were the only ground among our results: [a count on answers that exist](error_signals/GROUND.md) found 9 wrong among 62 finished queries that returned rows. [Step 0 of a screen on them](error_signals/THOUGHT-SCREEN.md) ran. The model reading was withdrawn: on made-up data its rule missed even strong signals, and counting the columns that a query returns already catches 4.74 of the 9 in 15 reviews. So signals during a thought stay untested. In two illustrative scenarios, comparing with the control alone would need 296 or 552 new questions, about 8 to 15 hours of processor for answers with a thought and at once, and the full test could need more. It isn't bought. Both ways got 104 of 128 right: thinking corrected seven answers and spoiled seven, so no net gain in accuracy here justifies its extra cost. This is reopened for work where a thought clearly helps and still leaves many wrong answers. [A shop's rulebook](house_rules/G1-SCREEN.md) and [rhyming verse](verse/RESULT.md) weren't ground. [A search in real code changes](NOT_RUN.md#g1-small-real-code-changes) left ten that are fair to two readers, that their commit's test tells apart and that fit the reader's window. [Stock Inkling made them](small_changes/RESULT.md) at once and with a thought, as [a headroom check](small_changes/PLAN.md): none confirmed right at once, and with a completed thought 4 passed their commit's tests, 2 are silent misses and 4 are unknown, because their thought reached its limit. Two of the 4 differ from the intended change, one with a known fault. That passes. It earned only a count of public code changes, and [that isn't run](NOT_RUN.md#g1-a-count-of-fresh-public-code-changes): the 44 requests that it was planned for would give about 9 silent misses, where two simulated scenarios with a gain of .75 to .85 in AUC took 65 and 110. [A screen of made-up code changes](NOT_RUN.md#g1-small-code-changes-that-we-make-up) isn't run either: a free thought costs more than a first screen may, and a pass with a short one would only earn a plan to measure a gain that no test has shown. The pass shows nothing about G1 yet, and ten requests are few. Six replies at once gave the old function back. [A cheaper rival](small_changes/RIVAL-RESULT.md) ran on the same ten: told at once that the function has to change, and asked again where it came back unchanged, Inkling got none confirmed right, so the thought leads. This wording and a second ask didn't match the thought's passes, and why the thought helped stays open. That only settles how a larger test on code changes would ask, and none is planned. On 2026-12-27 the owner authorized a public suite of several hundred coding tasks as a source of real requests. It stays unspent: two files of a public set were fetched for a count, and no suite is used for internal signals now |
| G2 | [Missed](second_model/RESULT.md): 993 of 1,217 right expected, against 1,016 for the best rival | [Work where neither model is simply better](second_model/AUDIT.md#what-a-next-g2-test-needs-before-anything-is-run), counted first. The twelve kinds are none, and nor is [a shop's rulebook](house_rules/RESULT.md#what-it-means) | None ready |
| G3 | [Missed](lesson_choice/RESULT.md): chosen lessons 86 of 120, always keeping a confirmation 88, showing all six examples 92. [Two later designs](NOT_RUN.md) were too weak to run | A job with hundreds of checked answers whose rules depend on meaning | None ready. [A screen on a shop's rulebook](house_rules/G3-SCREEN.md) stopped before any model ran: a small program that learns from 300 checked messages gets 23 of 32 there on average, so we don't spend an hour on choosing lessons for the prompt; [a count on real flight questions](atis_supply/RESULT.md) leaves about as many new combinations as a gain of 5% needs if a model got all of them right, so no model run is bought for those alone. On the same questions, [dropping the examples that a small program had flagged](atis_retention/RESULT.md) gave 8 of 12 right against 10 with all of them kept, and stopped there. [Eight of 60 pairs of public bug fixes had a "teaches" label for the last earlier fix in the same file, and one disputed duplicate was credited](fix_lessons/RESULT.md). That is under our spending rule, so Inkling isn't tested on it. [None of 603 sources in public bug trackers met all our rules](routing_supply/RESULT.md). The closest fell 17 scored requests short, so Inkling isn't tested there. [Rules that repair Inkling's own database queries](repair_rules/RESULT.md) reached at most 18 of 349 wrong ones, against a bar of 53, and stopped before any model ran |
| G4 | No qualified skill. [Odd-one-out](odd_one_out/RESULT.md) leaves room in cost: 219 of 236 right with a thought, 191 at once | A skill that cheaper help doesn't supply | [Solved puzzles in the prompt weren't enough](odd_one_out/CHEAP-RESULT.md): 199. [One LoRA](odd_one_out/lora/RESULT.md) got 204 and is closed. [Rhyming verse](verse/RESULT.md) leaves more: 8 of 12 right with a thought, 1 with cheap help. [Its LoRA](verse/lora/RESULT.md) got 2 of 24 and is closed. Both had to skip the thought. [The SQL LoRA](lora_function/quick/sql/cost/RESULT.md) got 52 of 64, and three fixed examples got 52 for the same price. [The audit](lora_function/AUDIT-2.md) stops LoRAs of this kind. [A shop's rulebook](house_rules/RESULT.md) has newly invented rules. Its LoRA got 9 of 32, a thought 31 and a program 29, so it is closed. By the audit the goal went to the owner, not another LoRA. On 2026-12-27 the owner kept it open under a new regime: reversible weight transforms that aren't LoRAs, or adapters over attention and MLP or distilled from thoughts, tested on knowledge too large to fit in a prompt. [A first step without a model](kits/STEP0.md) didn't drop a made-up catalog of 2,952 repair kits: the shortest table tried takes 14,249 tokens against a window of 8,192, and a small program got 27 of 32 requests, under the stop at 30. In [the screen with the model](kits/SCREEN.md), stock Inkling read each of 32 fresh messages and that program found the kit: 29 right, one short of the stop at 30, and 28 for the program alone. So the frozen stop didn't hold. Afterwards [the catalog was closed](kits/ARMS.md) as a decision on spending: a clear lead on these 32 needs all 32 right, and an adapter would save about 4 seconds a request. The arms with looked-up passages don't run and nothing is trained, which shows nothing for or against an adapter. [The audit that followed](lora_function/AUDIT-3.md) stops knowledge that can be written as rules or a table, because the rulebook and the catalog both ended. The next candidate is knowledge that only decided cases hold: public customer messages in 77 intents. In [a count without a model](intents/COUNT.md#after-the-count) the best ordinary classifier got 280 of 320. That leaves 40 possible gains, above the 30 that the rule required. In [a screen on 32 later messages](intents/SCREEN.md), any rival that got 30 right would have stopped the idea, and none did. The three free classifiers got 27, 29 and 28. Stock Inkling got 27 at once and 27 with a thought. A classifier on stock's states, fitted on 1,968 solved messages, got 19. The full classifier wasn't bought and nothing is trained: a published classifier on fixed encoders gets 93.36% of this set's test, and the scenario for an adapter was 93.75%. [The fourth audit](lora_function/AUDIT-4.md) found that none of the last six candidates compared a reversible change with an adapter, and that no candidate in the record meets the three points that a next one needs. It gave the owner a choice of three. The owner answered the same evening in their own words: stop searching for marginal benchmark wins, and focus on one use case, which is to specialize a running model dynamically, improve held-out tasks and undo the transform exactly. A tiny external classifier or a LoRA that wins on quality, cost and latency retires a candidate. A first stage tested the form, not a skill: [the state-tracking cut `r2b4` written into the weights against the same file kept beside them](lora_function/state/beside/RESULT.md), on one loaded model and two sets of 12 open questions. On equal tokens writing in led by -3.3% on one set and by +4.6% on the other, where the rule asked for 5% on both. The later block was the faster one in both sets, so the run doesn't say which form is faster. All five blocks got 12 of 12 right, and every byte was restored. The side products that writing in saves took 0.40% of a step, and 0.49% at 32 directions a matrix, so no run with another small cut follows. By our reading of the owner's rule a tie goes to the simpler form, and `r2b4` written in is retired on this runner at this session length. The owner hasn't ruled on ties. None of our candidates has shown all three parts of the use case against a simpler baseline. **So nothing further is bought for G4, and [we recommend that the owner freeze it](lora_function/AUDIT-4.md#after-the-first-stage-we-stop-spending-on-g4) as a negative result on what we tried.** That doesn't show that no such skill exists, and exact undo on a running model stands. We suggest reopening it for a clear benefit on held-out tasks over the strongest cheap alternative that applies, or for a concrete need in deployment. **The same evening the owner froze this experiment as a negative result,** kept the reversible mechanism and the option to reopen it "for a use case where an adapter genuinely beats simpler alternatives", and ended the spending on this benchmark. A screen of one hour on a graphics chip for shader repair was asked for on 2026-12-28 through a relay that we couldn't confirm at its source. [It isn't run](NOT_RUN.md#g4-one-hour-on-a-graphics-chip-for-shader-repair): nothing shows that it fits in an hour with training counted, and neither a cleared chip, a trainer for it nor new tasks are ready here |
| G5 | Not tested | A qualified skill, and a gain in G2 or G3 | Waits for these |
| G6 | Not tested on Inkling | Several qualified skills to learn from | Waits for G4 |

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
| [SQL LoRA, round 2](lora_function/quick/sql/RESULT2.md) | The LoRA got 109 of 128 queries right. Stock with looked-up examples and no thought got 104 and wrote as little, but read 3 times as much. The LoRA is dropped. Thinking gave no net gain with those examples. |
| [SQL LoRA, at full cost](lora_function/quick/sql/cost/RESULT.md) | On 64 new questions the LoRA and three fixed examples in the prompt got 52 each, for the same price. Closed. |
| [Shader repair by prompt](wgsl/prompts/RESULT.md) | Stock with three solved repairs and no thought got 52 of 64 right, a free thought 59. The lead of 7 missed the 8 that the rule asks for, so no LoRA is trained. |

The owner’s [shortlist](SPECIALTIES.md) from 2026-12-18 includes rhyming
poetry, odd-one-out word puzzles and WGSL writing or repair. The [WGSL repair
set](wgsl/RESULT.md) missed its quality gate. Four of six misses in the
best setting were cut short. On [48 new tasks](wgsl/sealed/RESULT.md),
thinking repaired 44 and answering at once 27. [On 64 more](wgsl/prompts/RESULT.md)
answering at once got 45, with solved repairs in the prompt 52, and thinking
59. Its lead of 7 is one short of what we ask for before training a LoRA.
On [whole compute shaders](wgsl/programs/RESULT.md) it got 21 of 32 right. A
[second attempt](wgsl/second_try/RESULT.md) mended 4 to 6 of the 11 misses. That is
cheaper than training, so no LoRA is planned there either.

<!-- Owner decisions.
2026-12-27, typed in another session at 22:23 ET and read there by the host (the minus and the at-least sign in plain characters):
"T1 has just reached a real decision point. The LoRA written into weights versus kept beside them finished: -3.3% and +4.6% speed advantage, against the predefined >=5% on both. Exact undo passed, and both answered all 24 correctly. The measurements don't establish either form is faster."
"I'd freeze this G4 experiment as a negative result, keeping the reversible mechanism and the option to reopen it for a use case where an adapter genuinely beats simpler alternatives. No more spending on this benchmark."
2026-12-27, typed in the same session at 20:52 ET, before that experiment ran, and read by the host only after it:
"I would expect identical outputs from equivalent LoRA math, so the 5% gate needs to specify a measurable latency, memory or cost advantage at matched output quality. SQL is a much stronger subsequent use case than tallying, provided the outside program competes from day one. Otherwise we just prove another way to do something a simpler system already does."
2026-12-27, typed in another session at 20:24 ET and read there by the host:
"T1 is similar, but closer to a usable software result. Its reversible weight transforms are real; the missing proof is that they improve actual tasks over simpler baselines. The latest thought screen tied ordinary inference at 27/32 while taking over twice as long."
"I'd stop searching for marginal benchmark wins. Finish the frozen reduced-fit result, then focus on one actual Inkling 2 use case: dynamically specialize a running model, improve held-out tasks, and undo the transform exactly. If a tiny external classifier or LoRA wins on quality, cost and latency, retire that candidate."
2026-12-27, chosen from two menus in another session and confirmed there in typed
words, "apply my T1, T2, and T5 approvals": "Authorize a verified public
multi-hundred-task coding/bug-fix suite (e.g. public repo commits / SWE-style
tasks) so T1 can get 300+ real requests immediately after the current replay" and
"Keep G4 open with a new regime: allow non-LoRA reversible weight transforms or
MLP+attn / thought-distilled adapters tested on knowledge too large to fit in a
prompt". The menus were worded by another session. The choices and the typed
line are the owner's.
2026-12-26, relayed: "it cannot spend days on a task that end up in failure if a
39 min or 60 mm in test can show that same failure" and "parllaizing in the fleet".
2026-12-24: "try to achieve them in order parlallizing as necessary" and
"clearly define the hypothesis and goal in GOALS.md".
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
