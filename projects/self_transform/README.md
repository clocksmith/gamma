# Self-transform studies

**Can Inkling improve its own decisions and adapt its weights reversibly?**
Follow the [ordered research goals](GOALS.md#execution-order). For G4,
[qualify one specialist](GOALS.md#g4-specialization). Find
the updates that produce it, fit several functions to their layer responses,
then remove the adapter and test the transformed model on fresh requests.

[Research intent](INTENT.md) · [Rung 2 evidence](GOALS.md#where-the-evidence-stands) · [Nonlinear layer folding](FOLDING.md)

The Node studies and Python neural-proposer studies live here as sibling
versions. Each version owns its operator, tests and protocol.

[Current working manuscript](manuscript/README.md) connects the optimizer
forks to the weight-edit studies. Its [v1 snapshot](../../docs/papers/self-transform-matched-state/README.md)
remains unchanged.

## Finding its own errors

[Do Inkling's internal signals find wrong queries that its confidence misses?](error_signals/RESULT.md) No gain worth using: 221 of 349 wrong queries found against 220, where the rule asked for a lead of 8. The fresh questions stay unopened.

[Do they find the wrong answers that a thought limited to 100 tokens leaves?](closed_thoughts/RESULT.md) No: in 60 reviews a fit with the internal signals found 34 of 62 wrong answers, as many as the fit without them. The margin over the options alone found 38. No fresh questions are drawn. [The audit](error_signals/AUDIT.md) after four misses: no further G1 test is justified at this cost, and G1 stays open.

[Are there enough wrong queries after a thought to test the signals?](error_signals/THOUGHT-SCREEN.md) Hardly: 9 of 62 are wrong. A perfect list would lead every cheap rival by at least 4.26 of the 9, but a real score could hardly be measured on so few. No signal was read.

[Does a thought leave enough wrong answers on a shop's rulebook to test the signals?](house_rules/G1-SCREEN.md) No: 31 of 32 are right, and no finished thought is wrong, where the screen needed at least 6. No signal was read.

[Three candidate jobs for G1 and G2](ground/PLAN.md): small code changes, database queries and messy lists. The markers are tested, and no model has seen the requests. None has shown room yet.

[Tests that we planned and did not run](NOT_RUN.md), and why.

[Is the SQL LoRA worth it once reading is charged?](lora_function/quick/sql/cost/RESULT.md) No: 52 of 64 right, and three fixed examples in the prompt got 52 for the same price. [The audit](lora_function/AUDIT-2.md) stops LoRAs of this kind.

[Does a second model's answer show when to ask a third?](second_model/RESULT.md) Not here: 993 of 1,217 right are expected, against 1,016 for asking the third by confidence and words. Gemma alone got 936 and Inkling 868. [The audit](second_model/AUDIT.md) stops this kind of test.

## A smaller model

[Can Inkling's weights shrink without changing its answers?](compact/RESULT.md) Not without changing them, but about as many stayed right in a first check on the processor. With everything at 4 bits it got 106 of 128 database questions right and the original 107. Converted, the model takes 14.75 GB instead of 18.88 GB. That copy now exists beside the untouched original and answers in Chrome. With the same graphics memory it is also faster there: [25% less time](compact/FAIR.md#what-happened) on eight questions that both answer at the same length, on a computer that can't hold the whole model. Whether it answers as well is [still open](compact/quality/RESULT.md): on 128 other questions the copy got 99 right and the original 106.

## Learning from corrections

[Can Inkling skip a read without changing an answer?](coda_skip/RESULT.md) Skipping 134 Coda reads saved 142 seconds and preserved all 480 decisions. The policy scored 369 with 120 consultations. A local rewrite scored 370 with none. [Inspect both wordings](coda_skip/view/README.md) or [read the regime audit](coda_skip/AUDIT.md).

[Does reading intermediate passes improve second opinions?](readouts/RESULT.md) On 240 unfamiliar requests, the learned tuned readout tied ordinary confidence routing at 167. Reading earlier states through the Coda reached 172 in a secondary comparison and cost 519 extra CPU seconds. [Inspect each request](readouts/view/README.md).

[Is it worth an hour to choose which solved rulebook messages Inkling sees?](house_rules/G3-SCREEN.md) No: plain decision trees that learned from 300 checked messages get 23.1 of 32 on average, and we had set the stop at 20. Inkling wasn't asked.

[Is there public recurring work with enough answered cases to test lessons?](routing_supply/RESULT.md) Not by our rules: the closest of 603 sources in public bug trackers fell 17 scored requests short. Two cheap tests of lessons made of single words showed no lead either, so Inkling wasn't asked.

[Can rules learned from past mistakes repair Inkling's own database queries?](repair_rules/RESULT.md) Hardly, in the form we tried: at most 18 of 349 wrong queries, where we had set the bar at 53. Inkling wasn't asked.

[Which example should Inkling keep?](lesson_choice/RESULT.md) Learning which single lesson to save scored 86/120 on 20 transfer jobs. Always keeping a confirmation when available scored 88. Retrieving one of six examples got 89 and showing all six got 92.

[Does undo reverse an actual answer change?](lesson_toggle/RESULT.md) In 17 jobs selected for a known change, removing the lesson repaired nine answers and spoiled eight. Restoring it returned the original answer every time. All three unchanged controls stayed stable.

[Can Inkling undo an earlier example in a conversation?](lesson_rewind/RESULT.md) Every restored job and every partner matched. A second process reproduced all 20 shortened prompts and all 11 conversation states. Every score moved but no vote changed.

[Does lesson count explain the gap?](lesson_balance/RESULT.md) With 97 lessons at the same byte cost, confirmations averaged 103.07/160 against 82 for corrections. All 1,310,720 subsets were evaluated on the same plain reader.

[Which lessons helped later answers?](lesson_removal/RESULT.md) The plain reader got 104/160 with all feedback and 82 with corrections alone. All 320 individual removals matched rebuilding, and all 320 reversals restored the original files.

[When should Inkling seek a second opinion?](consultation/RESULT.md) The local fallback got 141/160. A strategy that learned from earlier calls got 140 with six simulated consultations. None of the six could repair a local error.

[When should Inkling use local rules?](local_selection/RESULT.md) The learned reader and a simple score margin each solved 141 of 160 open requests. Switching from the margin to the reader fixed three answers and broke three.

[Which tool calls can one correction rescue?](field_referee/RESULT.md) Ordinary lookup solved 41 of 64 open requests. Even perfect choices on the best preselected 16 could reach only 44, below the cutoff of 45. No larger model was invoked. The [offline recount](field_referee/CHECKS.md) checks every selection.

[Can the same request need different answers for two projects?](inkling_warp_v17/PLAN.md) The [two-job rehearsal](inkling_warp_v17/practice/RESULT.md) recovered both survivors after removal. A [second device](inkling_warp_v17/bridge/PRACTICE.md) reproduced both practice decisions from the files without seeing the feedback. The full study covers 40 project roles. No learning effect follows from the rehearsal.

[Compare 84 recorded configurations](inkling_warp_v16/ledger/RESULT.md) or [inspect individual decisions offline](inkling_warp_v16/ledger/view/README.md). Keeping each job’s feedback raised Inkling from 101 to 128 of 160 later requests. A private correction reached 132. The comparison covers accuracy, memory, timing and which costs remain unmeasured.

[Why the single-role studies stopped](inkling_warp_v16/AUDIT.md) · [Twenty-job development task](inkling_warp_v16/TASK.md)

[In the local text client](inkling_warp_v16/owner/RESULT.md), a 2,566-byte print lesson survived a second process. Removing the lesson preserved a 3,064-token conversation, independently reconstructed on the device. Loading the file took 2.57 seconds after startup.

[Reusing a verified chat](inkling_warp_v16/quiet/RESULT.md) cut the median of two undo commands from 171.97 to 0.43 ms. The 46-command process went from 229.13 to 225.13 seconds, including startup and final reconstruction. A second process recovered the same visible turn and two facts.

[Undoing the latest correction](inkling_warp_v16/book/RESULT.md) recovered the earlier answer in all 20 jobs while the other job in each pair stayed exact. Keeping two revisions cost 645,157 file bytes and 3.06 GB of shared history buffers after teaching.

[In a 30-turn conversation](inkling_warp_v16/chat/RESULT.md), one private Reploid worker used 20 lessons and committed visible answers. All 40 applications matched their isolated results. Thirty were correct. After removing every lesson, replay from visible text recovered each turn's exact internal state. [Revising one correction](inkling_warp_v16/book/PLAN.md) is a separate test.

[Sixteen feedback turns per job](inkling_warp_v16/PLAIN.md) raised joint accuracy from 101 to 104 of 160 on the primary reader. [Application rules](inkling_warp_v16/RULES-RESULT.md) got 110.

[Keeping the corrected examples](inkling_warp_v16/CACHE.md) reached 128/160 on a physical GPU. Fourteen of the twenty jobs improved relative to base Inkling. Storing the conversations separately cost 6.42 GB of host snapshots.

[Choosing question order from earlier mistakes](inkling_warp_v16/position/RESULT.md) got 126/160 against 128 unchanged. Even choosing each correct field from either order after the fact reached only 131.

[A simple confidence warning](inkling_warp_v16/options/RESULT.md) caught 28 of 32 later errors by flagging 55 requests. The four missed errors rule out automatic trust. A limit on choosing a second complete answer explains why even the best fixed pair of recorded histories cannot reach 90% here.

[Using rules for uncertain choices](inkling_warp_v16/consult/FALLBACK.md) reached 141/160 after trying ten cutoffs on those answers. This is exploratory and includes 19 minutes of separate rule authoring. [Sharing one history](inkling_warp_v16/branch/RESULT.md) cut retained buffers to 2.98 GB while reproducing all 500 reference replies. Small corrections raised later accuracy from 128 to 132. Over all 480 original requests they added just two successes. Restoring one deleted job took 37.61 s.

[Keeping all experts directly accessible](inkling_warp_v16/resident/RESULT.md) reproduced the 500 decisions on Jupiter. The recorded worker time fell from 1,617 to 1,009 seconds and the peak tracked device requirement rose to 21.24 GB. [Packed expert reads](inkling_warp_v16/nibble/RESULT.md) matched all 500 pairs in 841 seconds on the same peer. The two runs used a fixed order. [All twenty jobs transferred](inkling_warp_v16/delivery/RESULT.md) from AMD to NVIDIA. After correction 158/160 answers agreed. The first answer took a median 215.46 seconds per job on Orin. [Keeping mistakes and new answers](inkling_warp_v16/surprise/RESULT.md) cut stored history by 48.8%. It gained one correct request in the later 160 and lost two across all 480.

[Retrieving four examples](inkling_warp_v16/RETRIEVE.md) scored 120/160 using 542 MB of host snapshots. [Picking a method per job](inkling_warp_v16/consult/RESULT.md) reached 125. The simpler full-history comparison still leads the three model paths.

[Against a larger local model](inkling_warp_v16/giant/RESULT.md), Inkling with saved examples solved 128/160, Qwen 35B with those same examples solved 116 and plain Qwen solved 103. Qwen answered faster. This development comparison does not settle full lifecycle cost.

[Six internal adapter controls](inkling_warp_v16/down/PLAIN.md) improved plain Inkling from 101 to 102–110/160 in a host replay of GPU observations. Both independent fits made the same 120 files. The strongest tied handwritten rules. None matched the 128 correct with all examples. [Training the same six controls with those examples present](inkling_warp_v16/down/CACHE.md) scored 122–130. The best repaired five requests and spoiled three.

[Rules Inkling wrote from its corrections](inkling_warp_v16/notes/RESULT.md) needed 786 MB of history and got 119/160. [Sharing correction signals across jobs](inkling_warp_v16/pool/RESULT.md) reached 134/160 in replay, up two over private corrections. Removing one job could change another job's answer. [Exact search](inkling_warp_v16/ledger/SEARCH.md) over the full-history model's existing two decisions could recover at most one more request.

## Reversible Inkling specialization

[See one edit go into Inkling's weights and come out again](replay/README.md), a page you open in a browser. With the edit Inkling wrote 8 of 8 small
functions in Hemlock, up from 0, and taking it out restored every bit of the three matrices. Simpler methods got 8 of 8 too.

[Can one loaded model switch adapters cleanly?](switching/README.md) Doppler's calls pass four checks on a made-up tiny model, if the caller clears the
conversation before it puts an adapter in. Reploid loses the old adapter when a new one fails to load. The one try on Inkling gave no result: the graphics driver ended it before the first switch.

[Can a prompt close the gap in shader repair?](wgsl/prompts/RESULT.md)
Nearly. With three solved repairs in the prompt, stock got 52 of 64 right at once. A free
thought got 59. It wrote 8 times as much, and the prompt read 5 times as much. The lead of 7
misses the 8 the rule asks for, so no LoRA is trained.

[Can stock Inkling write whole compute shaders?](wgsl/programs/RESULT.md) 21 of 32. Seven
of the 11 misses don't compile and four were cut off. By the plan's rule that is a skill to
teach, unless cheaper help than training mends enough. It does, as the next line says.

[When a shader fails, does it help more to say what failed, or to try again side by side?](wgsl/second_try/RESULT.md)
No difference that shows: the message mended 4 of the 11 failed shaders, two fresh starts 6.
Either is cheaper than training, so no LoRA is planned.

[Does odd-one-out leave room above plain Inkling?](odd_one_out/RESULT.md) In cost, not in quality: 219 of 236 puzzles
with a short thought and 191 at once. [Solved puzzles in the prompt](odd_one_out/CHEAP-RESULT.md) got only 199.
[One LoRA](odd_one_out/lora/RESULT.md) got 204, so this is closed.

[Does Inkling write rhyming verse to order?](verse/RESULT.md) After a thought, 8 of 12 poems were right. The best of
three cheap ways got 1. [One LoRA](verse/lora/RESULT.md) that writes them at once got 2 of 24, so this is closed.

[Where does Inkling stay weak, even after a thought?](weak_spots/RESULT.md) Nowhere that we found in
twelve kinds of work: 49 of 60 right. So the search for a missing skill ends on this route, and G4 looks for the same answers at less cost.

[Can a LoRA learn a shop's invented rulebook?](house_rules/RESULT.md) Not this one: 9 of 32 right at once. Stock
with short rules, solved messages and a thought got 31, and a program that Inkling gives the facts got 29. The LoRA is closed.

[Is a catalog of about 3,000 repair kits too large for a prompt and too hard for a small program?](kits/STEP0.md)
By the rule, yes: a program alone got 27 of 32, and 30 would have dropped it.

[Does stock Inkling as reader, with a program behind it, find the right kit?](kits/SCREEN.md) In 29 of 32 requests, one
short of the stop. [The next arms](kits/ARMS.md) were closed as a decision on spending, and no adapter is trained.

[Do ordinary classifiers leave room on bank customers' messages in 77 intents?](intents/COUNT.md) Yes, by the rule: the best
got 280 of 320, which leaves 40, and the rule asked for at least 30. No model ran.

[Does any cheap way decide 30 of 32 of those messages as the labels do?](intents/SCREEN.md) The three ordinary classifiers
got 27, 29 and 28. Stock Inkling got 27 at once and 27 with a thought, and a classifier on its states from 1,968 solved messages got 19. The full classifier wasn't bought, and nothing is trained.

[Why has no candidate for G4 qualified?](lora_function/AUDIT-4.md) The last six stopped at the gate, and none compared a
reversible change with an adapter. No candidate meets the three points that the next one needs. The owner was offered a choice
of three and answered in their own words. After the first stage that followed, we stopped spending on G4 and recommended a freeze, and the owner froze that experiment. [The audit before it](lora_function/AUDIT-3.md) stops knowledge that can be written as rules or a table.

[Is writing a LoRA cut into the weights any faster than keeping it beside them?](lora_function/state/beside/RESULT.md) Not by the 5%
that the rule asked for: on equal tokens it led by -3.3% on one set of 12 questions and by +4.6% on the other, with 12 of 12 right
either way. The side products that writing in saves take 0.40% of a step, timed alone. By our reading of the owner's rule the written-in form
of `r2b4` is retired on this runner, at sessions of 12 requests.

[We found no case for more GPU time among the 17 adapters we hold](lora_function/on_disk/RESULT.md). None has established a clear lead in right answers, on fresh cases, over the best way we know without one.

[Can a sine or another function of the stored weights copy a LoRA in fewer numbers?](lora_function/weights_only/RESULT.md) Not in the
forms we tried. On the weights of five adapters, with no model run, sines left out 37.2% of the state-tracking adapter's change and a plain cut with
as many numbers 28.5%. [A stack of a shift, a turn and two sines](lora_function/weights_only/STACKED.md) also lost to a plain cut, on all six matrices we fitted. We stopped copying finished LoRAs this way. A function trained on the job itself wasn't tested.
[Undo is exact in float32](lora_function/weights_only/ROUNDTRIP.md): two edits came out of 120 matrices with no wrong bit. Rounded to the stored BF16, 81.5% of
all those weights would equal the original again. [The plain cut can also be undone exactly inside BF16](lora_function/weights_only/BF16.md), with a record of about 212 KB.
[A sine of the stored weights can be written in and taken out exactly too](lora_function/lifting/RESULT.md), with no record. Its numbers were made up, so it carries no skill.

[Does a public LoRA write database queries better than stock Inkling at its best?](lora_function/quick/sql/RESULT2.md)
Not clearly: 109 of 128 right against 104, writing about as much. Stock got there
with three looked-up examples, five sentences on the form and no thought. The LoRA is dropped.

[Qwen checkpoint anchors](anchor_lifting_v2/README.md) fixed both earlier
synthetic counterexamples and restored overlapping edits exactly on CPU.
They scored 1/16 and 0/16 on fresh generation, behind four demonstrations
at 7/16 and 4/16. The base was at floor. The study closed before a proposer
fork and preserved the [early ridge result](inkling_activation_ridge_v1/README.md).

[Qwen trajectory anchors](trajectory_v3/README.md) improved range formatting
from 3/12 to 7/12 against trained LoRA at 12/12. The second task was at
ceiling. Development closed before opening the sealed inputs.

[Inkling 2 Mini on Jupiter](inkling_warp_v1/README.md) reached 18/24
and 17/24 on two archived range tasks with trajectory edits. On fresh
records and instructions all methods, including LoRA, scored 0/24 on both
exact JSON contracts. The same study measures the cost and local accuracy
of a layer-23 directional derivative.

[Inkling with the original instruction](inkling_warp_v2/README.md) scored
15/24 on both new metadata samples, versus 3/24 and 6/24 for base and
13/24 and 12/24 for the trained LoRAs. The unedited model already wrote
both numbers in 19 of the 21 corrections. A separate integer replay restored
overlapping edits exactly on the quantized representation. Each undo took
about 27 seconds for a single edit. No evolving proposer was tested.

[IQ03 on Jupiter](inkling_warp_v3/README.md) reproduced all 48 archived
edit outputs and reversed exactly on the same quantized representation.
It scored 30/48 versus 9/48 on the known range records. Packet-only undo
took 25.52 and 25.33 seconds, missing the three-second gate. The faster
resident switch kept 344,064 bytes of factors. No new holdout was opened.

[Bounded integer coupling](inkling_warp_v4/README.md) fit a 500-byte program
that improved 3/16 to 11/16 on independent records. A formatter fixed
the same eight responses. Undo recovered the quantized state in 56.3 ms.
On a separate missing-field development test, the edit and base scored
7/8 while four examples scored 8/8.

On [ST14 development requests](inkling_warp_v14/README.md) a 15,944-byte
shared rank-one edit solved 15 of 16 Hemlock functions. Sine and linear
lifts each solved one. Four examples solved all 16. Removing the 72
target updates from the public specialist preserved its 15 successes.
See the [decision](inkling_warp_v14/DECISION.md)
and [offline verification](inkling_warp_v14/REPLAY.md).

[ST15](inkling_warp_v15/README.md) ran two compact attention programs
on [one physical Doppler peer](inkling_warp_v15/DEVICE-RESULT.md).
Each scored 16/16 and kept all 15 original factual answers. Four prompt
examples also scored 16/16. With [prefix reuse](inkling_warp_v15/WARM-RESULT.md),
the scheduled edit took 185.76 seconds per set against 185.83 for cached
examples. Even perfect timing information [would save only 1.37%](inkling_warp_v15/CHOICE-TABLE.md)
by choosing among these programs on each request. The five percent
serving target remains unmet. [Using six outer experts during decoding](inkling_warp_v15/NARROW-RESULT.md)
reduced physical uploads by 20.49–20.91% with all 16 functions correct
for both attention programs **and** cached examples. This changes model
computation. On CPU, [limiting the available experts](inkling_warp_v15/RESIDENT-RESULT.md)
to half per layer after full prompt processing also kept all 16.
The [physical implementation](inkling_warp_v15/PARTITION-RESULT.md)
fetched no experts after the first answer token in 96 requests. Both
edits and cached examples kept 16/16. The scheduled edit took
127.82 s per panel against 129.77 s for examples, a 1.50% difference.
The same restriction on [longer factual answers](inkling_warp_v15/TRIPLES-RESULT.md)
lost five previously correct replies for the ordinary model, six for the
fresh specialist and nine for the scheduled specialist. Keep all experts
available by default. Starting the [attention specialist](inkling_warp_v15/ONSET-RESULT.md)
at the reply marker solved just three functions and the
[expert program](inkling_warp_v15/TURN-RESULT.md) solved none.
The rank-one correction added 0.635% to
paired WebGPU block time on a fixed trace. A separate
[3,160-byte expert program](inkling_warp_v15/ORDERS-RESULT.md)
lost one fact in one of three fits, despite bit-exact recovery. The
[verification script](inkling_warp_v15/verify.sh) checks recorded results
without running the model.

On [128 open assistant requests](inkling_warp_v15/CATALOG-RESULT.md)
retrieved examples supplied 59 complete calls. A [joint readout](inkling_warp_v15/RANGES-RESULT.md)
selected the operation and copied the arguments directly from the input,
solving 60. An earlier readout [at block six](inkling_warp_v15/READ-RESULT.md)
solved 61 but lost four net correct answers in one domain. Choosing
depth by [cross-validation](inkling_warp_v15/READ-FOLDS-RESULT.md)
solved 56. A [combination of the ordinary methods](inkling_warp_v15/CONTROLS-RESULT.md)
solved 67 after development selection. [One 12,360-byte attention edit](inkling_warp_v15/CALLS-RESULT.md)
solved 61 despite choosing the right tool 117 times. [Using the same grammar](inkling_warp_v15/USUAL-RESULT.md)
raised retrieval from 59 to 68 and the edit from 61 to 63.
[Checking familiar phrases](inkling_warp_v15/LOOKUP-RESULT.md) raised
retrieval to 74 and the best corrected edit to 70. Four
[output programs](inkling_warp_v15/TERMINAL-RESULT.md) got 33–43.
On 35 retrieval misses the [first wrong token](inkling_warp_v15/OUTLINES-RESULT.md)
came while naming a field. A change confined to copying its value
would arrive too late. Using the edit for two domains and retrieved
examples for four [got 76 on replay](inkling_warp_v15/BY-DOMAIN-RESULT.md).
An unedited combination picked in hindsight reached the same score.
The 4.23% estimated saving at 76 falls short of 5% and excludes switching.
These are 128 open development requests. See the [current scorecard](inkling_warp_v15/RUNG.md).

A [single Reploid session](inkling_warp_v15/switch/RESULT.md) loaded two
12,740-byte skills. Removing either reproduced the other’s output and logit
hash on the first request pair. Together they solved two of eight pairs.
Four cached examples solved seven. [Conversational CI policy switches](inkling_warp_v15/language/RESULT.md)
also favored simpler controls. Ordinary code solved 113/128 against
106 for the full prompt and 91 for compressed rules with retrieval.
The revised planner then missed [seven of 32 new requests](inkling_warp_v15/language/followup/RESULT.md).

A [private draft review](inkling_warp_v15/preview/RESULT.md) asked four questions
after one model reading. Independent files correctly answered all four on
45/64 drafts, against 52 for eight cached examples. The files caught every
disclosure in the 64 drafts and raised four false alarms.

On these same familiar drafts [feedback on fitting examples](inkling_warp_v15/signals/RESULT.md)
improved the cached reviewer from 52/64 to 57/64. The simpler rule got 56/64.

On the same drafts, [four isolated questions](inkling_warp_v15/branches/RESULT.md)
saved 18.59% over separate calls. They reproduced all 337 compared output
hashes but answered all four correctly on only 17/64 drafts.

The [same cached reviewer under three schedules](inkling_warp_v15/verified/RESULT.md)
kept all 52 correct reviews. The fastest schedule saved 2.72% over the
next fastest after setup and recovery, below the required 5%.

On the coding task, [delayed application](inkling_warp_v15/REPLY-RESULT.md)
after a supplied declaration gave 16/16. A [terminal intervention](inkling_warp_v15/TAPE-RESULT.md)
allowed exact reuse of measured histories, but one [repeat fit](inkling_warp_v15/REPEAT-RESULT.md)
lost a factual answer. Only one placement has satisfied the selection rule.
[Two versions of Reploid Grep](inkling_warp_v15/SCOPE-TRANSFER-RESULT.md)
also exposed a boundary error in a text parser, tested in memory only.
[On physical WebGPU](inkling_warp_v15/CHAT-RESULT.md), both full and late
adapters solved 26 of 36. With missing inputs checked first and one
interpretation translated for both versions, [four examples](inkling_warp_v15/LITERAL-RESULT.md)
covered all 36 on replay with no extra reads. This was a retrospective
application check. Self-Transform remains at Rung 2.

## Sequential adaptation

[Shift audit](shift_audit_v1/README.md) compares an endpoint bound with exact replay on recorded streams. It includes the failed rolling-window speed test and the separate MovieLens accuracy result. Run `./replay.sh check` from that directory.

## Tests

For [staged bin screens](lora_function/SCREEN.md), run
`(cd lora_function && python3 -B -m unittest test_screen_bins test_bins)`
with PyTorch, NumPy and tokenizers. These tests use synthetic replies.

From this directory, run `python3 -B check_inkling.py` to [check the six
intervention and lesson studies](check_inkling.py). Use Python 3.11 or
later with NumPy, Bash, shasum and Node 22. This checks the source and
result hashes, regrades the recorded decisions, rebuilds both inspectors
and runs the study tests. No network, model files or inference are needed.
For the distinction between exact physical replay and comparing derived
scores across platforms, see [Coda replay](coda_skip/PORTABILITY.md) and
[readout replay](readouts/CROSS_HOST.md).

From this directory, `npm test` runs all ten original CPU tests from a foreign
working directory. Each study also supports `npm test` locally. No dependency
installation, GPU, model download or study execution is required.

## Python neural-proposer studies

| Version | CPU tests from the Gamma root |
| --- | --- |
| [v1](self_transform_neural_proposer_v1/README.md) | `python -m unittest projects/self_transform/self_transform_neural_proposer_v1/test_neural_proposer.py` |
| [v2](self_transform_neural_proposer_v2/README.md) | `python -m unittest projects/self_transform/self_transform_neural_proposer_v2/test_proposer_v2.py` |
| [v3](self_transform_neural_proposer_v3/README.md) | `python -m unittest projects/self_transform/self_transform_neural_proposer_v3/test_proposer_v3.py` |
| [v4 development](self_transform_neural_proposer_v4_dev/README.md) | `python -m unittest projects/self_transform/self_transform_neural_proposer_v4_dev/test_identity_v4dev.py` |

Use a Python environment with PyTorch. These tests exercise CPU control paths.

## Node studies

| Version | Focused command from Gamma root |
| --- | --- |
| [self_transform_curvature_v1](self_transform_curvature_v1/README.md) | `node projects/self_transform/self_transform_curvature_v1/test.mjs` |
| [self_transform_secant_regen_v1](self_transform_secant_regen_v1/README.md) | `node projects/self_transform/self_transform_secant_regen_v1/test.mjs` |
| [self_transform_subspace_v1](self_transform_subspace_v1/README.md) | `node projects/self_transform/self_transform_subspace_v1/test.mjs` |
| [self_transform_transfer_audit_v1](self_transform_transfer_audit_v1/README.md) (development) | `(cd projects/self_transform/self_transform_transfer_audit_v1/benchmark && python3 -m unittest test_benchmark)` |
| [self_transform_v1](self_transform_v1/README.md) | `node projects/self_transform/self_transform_v1/test.mjs` |
| [self_transform_v2](self_transform_v2/README.md) | `node projects/self_transform/self_transform_v2/test.mjs` |
| [self_transform_v3](self_transform_v3/README.md) | `node projects/self_transform/self_transform_v3/test.mjs` |
| [self_transform_v4](self_transform_v4/README.md) | `node projects/self_transform/self_transform_v4/test.mjs` |
| [self_transform_v5](self_transform_v5/README.md) | `node projects/self_transform/self_transform_v5/test.mjs` |
| [self_transform_v6](self_transform_v6/README.md) | `node projects/self_transform/self_transform_v6/test.mjs` |
| [self_transform_v7](self_transform_v7/README.md) | `node projects/self_transform/self_transform_v7/test.mjs` |

## Reproduction boundaries

Existing sibling imports still resolve within this family. Runners locate their
workers and protocols through `import.meta.url`; source-hash keys and exclusive
output creation remain intact. Error/usage strings inside frozen modules may
show historical paths; the [relocation map](../../docs/path-relocations-20261116.json)
connects them to the current layout. Keep full sibling closures for v2-v7 and curvature reproductions.
Use each study README for explicit run/selection/confirmation commands and fresh
output paths. Historical receipts retain their original identifiers and paths.

## Reversible weight programs

The [character comparison](compact_programs_v1/README.md) is closed. Both specialists and the full adapter lost to the untouched model on sealed decisions. Target-only development gains cost 7–10 points on other languages. The [touched-block comparison](compact_programs_v1/touched_backup/README.md) measures the original packets, including a separate intermediate rewind.

The [six-way sensor screen](activity_programs_v1/README.md) qualified both full adapters. The reversible programs recovered 81.8% of the motion gain and 35.5% of the posture gain. The joint gate failed. No selector evolution was run.

[Inkling 2 Mini on CPU](inkling_cpu_v1/README.md) tied fixed search on parity. The threshold control had one base error in 24. The study stopped at validation, leaving the test unscored.

[Reversible lattice programs](lattice_subspace_v1/README.md) restored the quantized checkpoint exactly. In a synthetic shift screen the evolving basis beat the frozen fork in 24/24 streams and lost to reset Adam in 24/24. Neither promotion gate passed.

The [forward-only replay](forward_only_v1/README.md) held each arm to 16 scalar support calls. Evolution beat coordinate and full-space probes but lost to fixed Walsh and missed the frozen-fork comparison. Closed at development.
