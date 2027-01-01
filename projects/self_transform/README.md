# Self-transform studies

**Can Inkling improve its own decisions and adapt its weights reversibly?**
Follow the [ordered research goals](#execution-order). For G4,
[qualify one specialist](#g4-specialization). Find
the updates that produce it, fit several functions to their layer responses,
then remove the adapter and test the transformed model on fresh requests.

[Research intent](INTENT.doc.jsonl) · [Rung 2 evidence](#where-the-evidence-stands) · [Nonlinear layer folding](FOLDING.doc.jsonl)

The Node studies and Python neural-proposer studies live here as sibling
versions. Each version owns its operator, tests and protocol.

[Current working manuscript](manuscript/README.md) connects the optimizer
forks to the weight-edit studies. Its [v1 snapshot](../../docs/papers/self-transform-matched-state/README.md)
remains unchanged.

## Finding its own errors

[Do Inkling's internal signals find wrong queries that its confidence misses?](error_signals/RESULT.doc.jsonl) No gain worth using: 221 of 349 wrong queries found against 220, where the rule asked for a lead of 8. The fresh questions stay unopened.

[Do they find the wrong answers that a thought limited to 100 tokens leaves?](closed_thoughts/RESULT.doc.jsonl) No: in 60 reviews a fit with the internal signals found 34 of 62 wrong answers, as many as the fit without them. The margin over the options alone found 38. No fresh questions are drawn. [The audit](error_signals/AUDIT.doc.jsonl) after four misses: no further G1 test is justified at this cost, and G1 stays open.

[Are there enough wrong queries after a thought to test the signals?](error_signals/THOUGHT-SCREEN.doc.jsonl) Hardly: 9 of 62 are wrong. A perfect list would lead every cheap rival by at least 4.26 of the 9, but a real score could hardly be measured on so few. No signal was read.

[Does a thought leave enough wrong answers on a shop's rulebook to test the signals?](house_rules/G1-SCREEN.doc.jsonl) No: 31 of 32 are right, and no finished thought is wrong, where the screen needed at least 6. No signal was read.

[Do Inkling's states find wrong answers to word problems that a strong rival misses?](word_problems/README.md) Not known. The first plan stopped before any model read its questions: its reader failed the checks for exactness and price. [A second plan](word_problems_v6/README.md) is locked, and no model has read its questions yet. More than one extra wrong answer per 50 reviews against four rivals at once would count as useful. Practice questions and then a screen of 400 come first, and either can stop it.

[Three candidate jobs for G1 and G2](ground/PLAN.doc.jsonl): small code changes, database queries and messy lists. [The first screen](ground/RESULT-1.doc.jsonl) found no silent mistake in eight code requests, and no guess where a fact was missing. So code changes don't go on. We haven't screened queries or lists yet, and [the audit](ground/AUDIT.doc.jsonl) puts both off.

[Tests that we planned and did not run](NOT_RUN.doc.jsonl), and why.

[Is the SQL LoRA worth it once reading is charged?](lora_function/quick/sql/cost/RESULT.doc.jsonl) No: 52 of 64 right, and three fixed examples in the prompt got 52 for the same price. [The audit](lora_function/AUDIT-2.doc.jsonl) stops LoRAs of this kind.

[Does a second model's answer show when to ask a third?](second_model/RESULT.doc.jsonl) Not here: 993 of 1,217 right are expected, against 1,016 for asking the third by confidence and words. Gemma alone got 936 and Inkling 868. [The audit](second_model/AUDIT.doc.jsonl) stops this kind of test.

## A smaller model

[Can Inkling's weights shrink without changing its answers?](compact/RESULT.doc.jsonl) Not without changing them, but about as many stayed right in a first check on the processor. With everything at 4 bits it got 106 of 128 database questions right and the original 107. Converted, the model takes 14.75 GB instead of 18.88 GB. That copy now exists beside the untouched original and answers in Chrome. With the same graphics memory it is also faster there: [25% less time](compact/FAIR.doc.jsonl#what-happened) on eight questions that both answer at the same length, on a computer that can't hold the whole model. Whether it answers as well is [still open](compact/quality/RESULT.doc.jsonl): on 128 other questions the copy got 99 right and the original 106.

## Learning from corrections

[Can Inkling skip a read without changing an answer?](coda_skip/RESULT.doc.jsonl) Skipping 134 Coda reads saved 142 seconds and preserved all 480 decisions. The policy scored 369 with 120 consultations. A local rewrite scored 370 with none. [Inspect both wordings](coda_skip/view/README.md) or [read the regime audit](coda_skip/AUDIT.doc.jsonl).

[Does reading intermediate passes improve second opinions?](readouts/RESULT.doc.jsonl) On 240 unfamiliar requests, the learned tuned readout tied ordinary confidence routing at 167. Reading earlier states through the Coda reached 172 in a secondary comparison and cost 519 extra CPU seconds. [Inspect each request](readouts/view/README.md).

[Is it worth an hour to choose which solved rulebook messages Inkling sees?](house_rules/G3-SCREEN.doc.jsonl) No: plain decision trees that learned from 300 checked messages get 23.1 of 32 on average, and we had set the stop at 20. Inkling wasn't asked.

[Is there public recurring work with enough answered cases to test lessons?](routing_supply/RESULT.doc.jsonl) Not by our rules: the closest of 603 sources in public bug trackers fell 17 scored requests short. Two cheap tests of lessons made of single words showed no lead either, so Inkling wasn't asked.

[Can rules learned from past mistakes repair Inkling's own database queries?](repair_rules/RESULT.doc.jsonl) Hardly, in the form we tried: at most 18 of 349 wrong queries, where we had set the bar at 53. Inkling wasn't asked.

[Which example should Inkling keep?](lesson_choice/RESULT.doc.jsonl) Learning which single lesson to save scored 86/120 on 20 transfer jobs. Always keeping a confirmation when available scored 88. Retrieving one of six examples got 89 and showing all six got 92.

[Does undo reverse an actual answer change?](lesson_toggle/RESULT.doc.jsonl) In 17 jobs selected for a known change, removing the lesson repaired nine answers and spoiled eight. Restoring it returned the original answer every time. All three unchanged controls stayed stable.

[Can Inkling undo an earlier example in a conversation?](lesson_rewind/RESULT.doc.jsonl) Every restored job and every partner matched. A second process reproduced all 20 shortened prompts and all 11 conversation states. Every score moved but no vote changed.

[Does lesson count explain the gap?](lesson_balance/RESULT.doc.jsonl) With 97 lessons at the same byte cost, confirmations averaged 103.07/160 against 82 for corrections. All 1,310,720 subsets were evaluated on the same plain reader.

[Which lessons helped later answers?](lesson_removal/RESULT.doc.jsonl) The plain reader got 104/160 with all feedback and 82 with corrections alone. All 320 individual removals matched rebuilding, and all 320 reversals restored the original files.

[When should Inkling seek a second opinion?](consultation/RESULT.doc.jsonl) The local fallback got 141/160. A strategy that learned from earlier calls got 140 with six simulated consultations. None of the six could repair a local error.

[When should Inkling use local rules?](local_selection/RESULT.doc.jsonl) The learned reader and a simple score margin each solved 141 of 160 open requests. Switching from the margin to the reader fixed three answers and broke three.

[Which tool calls can one correction rescue?](field_referee/RESULT.doc.jsonl) Ordinary lookup solved 41 of 64 open requests. Even perfect choices on the best preselected 16 could reach only 44, below the cutoff of 45. No larger model was invoked. The [offline recount](field_referee/CHECKS.doc.jsonl) checks every selection.

[Can the same request need different answers for two projects?](inkling_warp_v17/PLAN.doc.jsonl) The [two-job rehearsal](inkling_warp_v17/practice/RESULT.doc.jsonl) recovered both survivors after removal. A [second device](inkling_warp_v17/bridge/PRACTICE.doc.jsonl) reproduced both practice decisions from the files without seeing the feedback. The full study covers 40 project roles. No learning effect follows from the rehearsal.

[Compare 84 recorded configurations](inkling_warp_v16/ledger/RESULT.doc.jsonl) or [inspect individual decisions offline](inkling_warp_v16/ledger/view/README.md). Keeping each job’s feedback raised Inkling from 101 to 128 of 160 later requests. A private correction reached 132. The comparison covers accuracy, memory, timing and which costs remain unmeasured.

[Why the single-role studies stopped](inkling_warp_v16/AUDIT.doc.jsonl) · [Twenty-job development task](inkling_warp_v16/TASK.doc.jsonl)

[In the local text client](inkling_warp_v16/owner/RESULT.doc.jsonl), a 2,566-byte print lesson survived a second process. Removing the lesson preserved a 3,064-token conversation, independently reconstructed on the device. Loading the file took 2.57 seconds after startup.

[Reusing a verified chat](inkling_warp_v16/quiet/RESULT.doc.jsonl) cut the median of two undo commands from 171.97 to 0.43 ms. The 46-command process went from 229.13 to 225.13 seconds, including startup and final reconstruction. A second process recovered the same visible turn and two facts.

[Undoing the latest correction](inkling_warp_v16/book/RESULT.doc.jsonl) recovered the earlier answer in all 20 jobs while the other job in each pair stayed exact. Keeping two revisions cost 645,157 file bytes and 3.06 GB of shared history buffers after teaching.

[In a 30-turn conversation](inkling_warp_v16/chat/RESULT.doc.jsonl), one private Reploid worker used 20 lessons and committed visible answers. All 40 applications matched their isolated results. Thirty were correct. After removing every lesson, replay from visible text recovered each turn's exact internal state. [Revising one correction](inkling_warp_v16/book/PLAN.doc.jsonl) is a separate test.

[Sixteen feedback turns per job](inkling_warp_v16/PLAIN.doc.jsonl) raised joint accuracy from 101 to 104 of 160 on the primary reader. [Application rules](inkling_warp_v16/RULES-RESULT.doc.jsonl) got 110.

[Keeping the corrected examples](inkling_warp_v16/CACHE.doc.jsonl) reached 128/160 on a physical GPU. Fourteen of the twenty jobs improved relative to base Inkling. Storing the conversations separately cost 6.42 GB of host snapshots.

[Choosing question order from earlier mistakes](inkling_warp_v16/position/RESULT.doc.jsonl) got 126/160 against 128 unchanged. Even choosing each correct field from either order after the fact reached only 131.

[A simple confidence warning](inkling_warp_v16/options/RESULT.doc.jsonl) caught 28 of 32 later errors by flagging 55 requests. The four missed errors rule out automatic trust. A limit on choosing a second complete answer explains why even the best fixed pair of recorded histories cannot reach 90% here.

[Using rules for uncertain choices](inkling_warp_v16/consult/FALLBACK.doc.jsonl) reached 141/160 after trying ten cutoffs on those answers. This is exploratory and includes 19 minutes of separate rule authoring. [Sharing one history](inkling_warp_v16/branch/RESULT.doc.jsonl) cut retained buffers to 2.98 GB while reproducing all 500 reference replies. Small corrections raised later accuracy from 128 to 132. Over all 480 original requests they added just two successes. Restoring one deleted job took 37.61 s.

[Keeping all experts directly accessible](inkling_warp_v16/resident/RESULT.doc.jsonl) reproduced the 500 decisions on Jupiter. The recorded worker time fell from 1,617 to 1,009 seconds and the peak tracked device requirement rose to 21.24 GB. [Packed expert reads](inkling_warp_v16/nibble/RESULT.doc.jsonl) matched all 500 pairs in 841 seconds on the same peer. The two runs used a fixed order. [All twenty jobs transferred](inkling_warp_v16/delivery/RESULT.doc.jsonl) from AMD to NVIDIA. After correction 158/160 answers agreed. The first answer took a median 215.46 seconds per job on Orin. [Keeping mistakes and new answers](inkling_warp_v16/surprise/RESULT.doc.jsonl) cut stored history by 48.8%. It gained one correct request in the later 160 and lost two across all 480.

[Retrieving four examples](inkling_warp_v16/RETRIEVE.doc.jsonl) scored 120/160 using 542 MB of host snapshots. [Picking a method per job](inkling_warp_v16/consult/RESULT.doc.jsonl) reached 125. The simpler full-history comparison still leads the three model paths.

[Against a larger local model](inkling_warp_v16/giant/RESULT.doc.jsonl), Inkling with saved examples solved 128/160, Qwen 35B with those same examples solved 116 and plain Qwen solved 103. Qwen answered faster. This development comparison does not settle full lifecycle cost.

[Six internal adapter controls](inkling_warp_v16/down/PLAIN.doc.jsonl) improved plain Inkling from 101 to 102–110/160 in a host replay of GPU observations. Both independent fits made the same 120 files. The strongest tied handwritten rules. None matched the 128 correct with all examples. [Training the same six controls with those examples present](inkling_warp_v16/down/CACHE.doc.jsonl) scored 122–130. The best repaired five requests and spoiled three.

[Rules Inkling wrote from its corrections](inkling_warp_v16/notes/RESULT.doc.jsonl) needed 786 MB of history and got 119/160. [Sharing correction signals across jobs](inkling_warp_v16/pool/RESULT.doc.jsonl) reached 134/160 in replay, up two over private corrections. Removing one job could change another job's answer. [Exact search](inkling_warp_v16/ledger/SEARCH.doc.jsonl) over the full-history model's existing two decisions could recover at most one more request.

## Reversible Inkling specialization

[See one edit go into Inkling's weights and come out again](replay/README.md), a page you open in a browser. With the edit Inkling wrote 8 of 8 small
functions in Hemlock, up from 0, and taking it out restored every bit of the three matrices. Simpler methods got 8 of 8 too.

[Can one loaded model switch adapters cleanly?](switching/README.md) In one Inkling session, all 40 switches between two tiny adapters and none gave the
target's next-token scores again, bit for bit, on one repeated prompt. The caller clears the conversation first. Reploid itself still loses the old adapter when a new one fails to load.

[Can a prompt close the gap in shader repair?](wgsl/prompts/RESULT.doc.jsonl)
Nearly. With three solved repairs in the prompt, stock got 52 of 64 right at once. A free
thought got 59. It wrote 8 times as much, and the prompt read 5 times as much. The lead of 7
misses the 8 the rule asks for, so no LoRA is trained.

[Can stock Inkling write whole compute shaders?](wgsl/programs/RESULT.doc.jsonl) 21 of 32. Seven
of the 11 misses don't compile and four were cut off. By the plan's rule that is a skill to
teach, unless cheaper help than training mends enough. It does, as the next line says.

[When a shader fails, does it help more to say what failed, or to try again side by side?](wgsl/second_try/RESULT.doc.jsonl)
No difference that shows: the message mended 4 of the 11 failed shaders, two fresh starts 6.
Either is cheaper than training, so no LoRA is planned.

[Does odd-one-out leave room above plain Inkling?](odd_one_out/RESULT.doc.jsonl) In cost, not in quality: 219 of 236 puzzles
with a short thought and 191 at once. [Solved puzzles in the prompt](odd_one_out/CHEAP-RESULT.doc.jsonl) got only 199.
[One LoRA](odd_one_out/lora/RESULT.doc.jsonl) got 204, so this is closed.

[Does Inkling write rhyming verse to order?](verse/RESULT.doc.jsonl) After a thought, 8 of 12 poems were right. The best of
three cheap ways got 1. [One LoRA](verse/lora/RESULT.doc.jsonl) that writes them at once got 2 of 24, so this is closed.

[Where does Inkling stay weak, even after a thought?](weak_spots/RESULT.doc.jsonl) Nowhere that we found in
twelve kinds of work: 49 of 60 right. So the search for a missing skill ends on this route, and G4 looks for the same answers at less cost.

[Can a LoRA learn a shop's invented rulebook?](house_rules/RESULT.doc.jsonl) Not this one: 9 of 32 right at once. Stock
with short rules, solved messages and a thought got 31, and a program that Inkling gives the facts got 29. The LoRA is closed.

[Is a catalog of about 3,000 repair kits too large for a prompt and too hard for a small program?](kits/STEP0.doc.jsonl)
By the rule, yes: a program alone got 27 of 32, and 30 would have dropped it.

[Does stock Inkling as reader, with a program behind it, find the right kit?](kits/SCREEN.doc.jsonl) In 29 of 32 requests, one
short of the stop. [The next arms](kits/ARMS.doc.jsonl) were closed as a decision on spending, and no adapter is trained.

[Do ordinary classifiers leave room on bank customers' messages in 77 intents?](intents/COUNT.doc.jsonl) Yes, by the rule: the best
got 280 of 320, which leaves 40, and the rule asked for at least 30. No model ran.

[Does any cheap way decide 30 of 32 of those messages as the labels do?](intents/SCREEN.doc.jsonl) The three ordinary classifiers
got 27, 29 and 28. Stock Inkling got 27 at once and 27 with a thought, and a classifier on its states from 1,968 solved messages got 19. The full classifier wasn't bought, and nothing is trained.

[Why has no candidate for G4 qualified?](lora_function/AUDIT-4.doc.jsonl) The last six stopped at the gate, and none compared a
reversible change with an adapter. No candidate meets the three points that the next one needs. The owner was offered a choice
of three and answered in their own words. After the first stage that followed, we stopped spending on G4 and recommended a freeze, and the owner froze that experiment. [The audit before it](lora_function/AUDIT-3.doc.jsonl) stops knowledge that can be written as rules or a table.

[Is writing a LoRA cut into the weights any faster than keeping it beside them?](lora_function/state/beside/RESULT.doc.jsonl) Not by the 5%
that the rule asked for: on equal tokens it led by -3.3% on one set of 12 questions and by +4.6% on the other, with 12 of 12 right
either way. The side products that writing in saves take 0.40% of a step, timed alone. By our reading of the owner's rule the written-in form
of `r2b4` is retired on this runner, at sessions of 12 requests.

[We found no case for more GPU time among the 17 adapters we hold](lora_function/on_disk/RESULT.doc.jsonl). None has established a clear lead in right answers, on fresh cases, over the best way we know without one.

[Can a sine or another function of the stored weights copy a LoRA in fewer numbers?](lora_function/weights_only/RESULT.doc.jsonl) Not in the
forms we tried. On the weights of five adapters, with no model run, sines left out 37.2% of the state-tracking adapter's change and a plain cut with
as many numbers 28.5%. [A stack of a shift, a turn and two sines](lora_function/weights_only/STACKED.doc.jsonl) also lost to a plain cut, on all six matrices we fitted. We stopped copying finished LoRAs this way. A function trained on the job itself wasn't tested.
[Undo is exact in float32](lora_function/weights_only/ROUNDTRIP.doc.jsonl): two edits came out of 120 matrices with no wrong bit. Rounded to the stored BF16, 81.5% of
all those weights would equal the original again. [The plain cut can also be undone exactly inside BF16](lora_function/weights_only/BF16.doc.jsonl), with a record of about 212 KB.
[A sine of the stored weights can be written in and taken out exactly too](lora_function/lifting/RESULT.doc.jsonl), with no record. Its numbers were made up, so it carries no skill.

[Does a public LoRA write database queries better than stock Inkling at its best?](lora_function/quick/sql/RESULT2.doc.jsonl)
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
See the [decision](inkling_warp_v14/DECISION.doc.jsonl)
and [offline verification](inkling_warp_v14/REPLAY.doc.jsonl).

[ST15](inkling_warp_v15/README.md) ran two compact attention programs
on [one physical Doppler peer](inkling_warp_v15/DEVICE-RESULT.doc.jsonl).
Each scored 16/16 and kept all 15 original factual answers. Four prompt
examples also scored 16/16. With [prefix reuse](inkling_warp_v15/WARM-RESULT.doc.jsonl),
the scheduled edit took 185.76 seconds per set against 185.83 for cached
examples. Even perfect timing information [would save only 1.37%](inkling_warp_v15/CHOICE-TABLE.doc.jsonl)
by choosing among these programs on each request. The five percent
serving target remains unmet. [Using six outer experts during decoding](inkling_warp_v15/NARROW-RESULT.doc.jsonl)
reduced physical uploads by 20.49–20.91% with all 16 functions correct
for both attention programs **and** cached examples. This changes model
computation. On CPU, [limiting the available experts](inkling_warp_v15/RESIDENT-RESULT.doc.jsonl)
to half per layer after full prompt processing also kept all 16.
The [physical implementation](inkling_warp_v15/PARTITION-RESULT.doc.jsonl)
fetched no experts after the first answer token in 96 requests. Both
edits and cached examples kept 16/16. The scheduled edit took
127.82 s per panel against 129.77 s for examples, a 1.50% difference.
The same restriction on [longer factual answers](inkling_warp_v15/TRIPLES-RESULT.doc.jsonl)
lost five previously correct replies for the ordinary model, six for the
fresh specialist and nine for the scheduled specialist. Keep all experts
available by default. Starting the [attention specialist](inkling_warp_v15/ONSET-RESULT.doc.jsonl)
at the reply marker solved just three functions and the
[expert program](inkling_warp_v15/TURN-RESULT.doc.jsonl) solved none.
The rank-one correction added 0.635% to
paired WebGPU block time on a fixed trace. A separate
[3,160-byte expert program](inkling_warp_v15/ORDERS-RESULT.doc.jsonl)
lost one fact in one of three fits, despite bit-exact recovery. The
[verification script](inkling_warp_v15/verify.sh) checks recorded results
without running the model.

On [128 open assistant requests](inkling_warp_v15/CATALOG-RESULT.doc.jsonl)
retrieved examples supplied 59 complete calls. A [joint readout](inkling_warp_v15/RANGES-RESULT.doc.jsonl)
selected the operation and copied the arguments directly from the input,
solving 60. An earlier readout [at block six](inkling_warp_v15/READ-RESULT.doc.jsonl)
solved 61 but lost four net correct answers in one domain. Choosing
depth by [cross-validation](inkling_warp_v15/READ-FOLDS-RESULT.doc.jsonl)
solved 56. A [combination of the ordinary methods](inkling_warp_v15/CONTROLS-RESULT.doc.jsonl)
solved 67 after development selection. [One 12,360-byte attention edit](inkling_warp_v15/CALLS-RESULT.doc.jsonl)
solved 61 despite choosing the right tool 117 times. [Using the same grammar](inkling_warp_v15/USUAL-RESULT.doc.jsonl)
raised retrieval from 59 to 68 and the edit from 61 to 63.
[Checking familiar phrases](inkling_warp_v15/LOOKUP-RESULT.doc.jsonl) raised
retrieval to 74 and the best corrected edit to 70. Four
[output programs](inkling_warp_v15/TERMINAL-RESULT.doc.jsonl) got 33–43.
On 35 retrieval misses the [first wrong token](inkling_warp_v15/OUTLINES-RESULT.doc.jsonl)
came while naming a field. A change confined to copying its value
would arrive too late. Using the edit for two domains and retrieved
examples for four [got 76 on replay](inkling_warp_v15/BY-DOMAIN-RESULT.doc.jsonl).
An unedited combination picked in hindsight reached the same score.
The 4.23% estimated saving at 76 falls short of 5% and excludes switching.
These are 128 open development requests. See the [current scorecard](inkling_warp_v15/RUNG.doc.jsonl).

A [single Reploid session](inkling_warp_v15/switch/RESULT.doc.jsonl) loaded two
12,740-byte skills. Removing either reproduced the other’s output and logit
hash on the first request pair. Together they solved two of eight pairs.
Four cached examples solved seven. [Conversational CI policy switches](inkling_warp_v15/language/RESULT.doc.jsonl)
also favored simpler controls. Ordinary code solved 113/128 against
106 for the full prompt and 91 for compressed rules with retrieval.
The revised planner then missed [seven of 32 new requests](inkling_warp_v15/language/followup/RESULT.doc.jsonl).

A [private draft review](inkling_warp_v15/preview/RESULT.doc.jsonl) asked four questions
after one model reading. Independent files correctly answered all four on
45/64 drafts, against 52 for eight cached examples. The files caught every
disclosure in the 64 drafts and raised four false alarms.

On these same familiar drafts [feedback on fitting examples](inkling_warp_v15/signals/RESULT.doc.jsonl)
improved the cached reviewer from 52/64 to 57/64. The simpler rule got 56/64.

On the same drafts, [four isolated questions](inkling_warp_v15/branches/RESULT.doc.jsonl)
saved 18.59% over separate calls. They reproduced all 337 compared output
hashes but answered all four correctly on only 17/64 drafts.

The [same cached reviewer under three schedules](inkling_warp_v15/verified/RESULT.doc.jsonl)
kept all 52 correct reviews. The fastest schedule saved 2.72% over the
next fastest after setup and recovery, below the required 5%.

On the coding task, [delayed application](inkling_warp_v15/REPLY-RESULT.doc.jsonl)
after a supplied declaration gave 16/16. A [terminal intervention](inkling_warp_v15/TAPE-RESULT.doc.jsonl)
allowed exact reuse of measured histories, but one [repeat fit](inkling_warp_v15/REPEAT-RESULT.doc.jsonl)
lost a factual answer. Only one placement has satisfied the selection rule.
[Two versions of Reploid Grep](inkling_warp_v15/SCOPE-TRANSFER-RESULT.doc.jsonl)
also exposed a boundary error in a text parser, tested in memory only.
[On physical WebGPU](inkling_warp_v15/CHAT-RESULT.doc.jsonl), both full and late
adapters solved 26 of 36. With missing inputs checked first and one
interpretation translated for both versions, [four examples](inkling_warp_v15/LITERAL-RESULT.doc.jsonl)
covered all 36 on replay with no extra reads. This was a retrospective
application check. Self-Transform remains at Rung 2.

## Sequential adaptation

[Shift audit](shift_audit_v1/README.md) compares an endpoint bound with exact replay on recorded streams. It includes the failed rolling-window speed test and the separate MovieLens accuracy result. Run `./replay.sh check` from that directory.

## Tests

For [staged bin screens](lora_function/SCREEN.doc.jsonl), run
`(cd lora_function && python3 -B -m unittest test_screen_bins test_bins)`
with PyTorch, NumPy and tokenizers. These tests use synthetic replies.

From this directory, run `python3 -B check_inkling.py` to [check the six
intervention and lesson studies](check_inkling.py). Use Python 3.11 or
later with NumPy, Bash, shasum and Node 22. This checks the source and
result hashes, regrades the recorded decisions, rebuilds both inspectors
and runs the study tests. No network, model files or inference are needed.
For the distinction between exact physical replay and comparing derived
scores across platforms, see [Coda replay](coda_skip/PORTABILITY.doc.jsonl) and
[readout replay](readouts/CROSS_HOST.doc.jsonl).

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

## Project goals

<details>
<summary>Inkling goals</summary>

<!-- project-goals:start -->

Pursue these hypotheses from most immediately plausible to most ambitious:
**G1 → G2 → G3 → G4 → G5 → G6.**

[Intent and evidence requirements](INTENT.doc.jsonl) · [Current evidence](#where-the-evidence-stands) · [Study index](README.md)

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
than [simple confidence](coda_skip/RESULT.doc.jsonl). Count missed errors and false
alarms; compare calibrated alternatives using only information available when
the decision is made.

## G2. Intervention

**Hypothesis:** Inkling can predict when outside help improves its work and
whether to adopt a reply.

**Goal:** Beat [local fallback and confidence routing](consultation/RESULT.doc.jsonl)
on matched requests by choosing whether to consult and whether to use the
answer. Include skipped requests, rejected replies, every call, context shared
and [extra computation](readouts/RESULT.doc.jsonl) in the full cost.

## G3. Learning

**Hypothesis:** Selecting verified corrections, confirmations and external
answers for retention improves future performance beyond ordinary example
retrieval.

**Goal:** Beat [keeping or retrieving examples](lesson_choice/RESULT.doc.jsonl) at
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
[specialization method](SPECIALIZATION.doc.jsonl#replace-one-specialist). Qualify one
skill, then a second.

### Switch, combine and scale

Demonstrate mid-chat activation, switching, removal and composition of two
individually qualified skills, then at least twenty interleaved jobs. Aim for
[1,000 specialties](SPECIALTIES.doc.jsonl) on demand; count only qualified skills.
Follow the [composition checks](SPECIALIZATION.doc.jsonl#switch-combine-and-scale).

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
strategies under the [Rung 4 controls](INTENT.doc.jsonl#rung-4-recursive-learning-improvement).
<!-- end goals -->

## Where the evidence stands

**No goal is met yet, as of 2026-12-27.**

| Goal | Best evidence so far | What is missing | Next decisive step |
| --- | --- | --- | --- |
| G1 | [Missed](error_signals/RESULT.doc.jsonl): internal signals found 221 of 349 wrong queries, ordinary signals 220. The rule asked for a lead of 8. [Missed again](closed_thoughts/RESULT.doc.jsonl) on thoughts limited to 100 tokens: a fit with the internal signals found 34 of 62 wrong answers in 60 reviews, as many as the fit without them, and the margin over the options alone found 38. That makes four misses, two in routing and two in ranking errors | **A design that can resolve small gains at a price we can pay, or marked answers whose states are already saved.** [The audit](error_signals/AUDIT.doc.jsonl) found no qualifying gain in four tests, on work whose facts stand in the prompt. Also missing is work with many wrong answers left after a thought. [Twelve kinds of work](weak_spots/RESULT.doc.jsonl) didn't show it: 49 of 60 right. But that search would have dropped a kind that is a third wrong 59% of the time after four requests, and opened it 21% of the time, if requests are independent, equally hard and none is cut | **[A second test on word problems](word_problems_v6/README.md) is locked and hasn't run.** [The first](word_problems/README.md) stopped before any model read its questions, because its reader failed the checks for exactness and price. The second starts with practice questions and a screen of 400, and either can stop it. A pass wouldn't meet G1 yet, because the questions are public. At the cost of the old reader, no further G1 test is justified. [The audit](error_signals/AUDIT.doc.jsonl#what-reopens-g1) says what reopens it. Two ideas were weighed and don't run. [Facts from memory](NOT_RUN.doc.jsonl#g1-facts-from-memory) stay untested: an hour would see only a gain about twice the most we expect. [Superseded values in real code](NOT_RUN.doc.jsonl#g1-superseded-values-in-real-code) stopped on supply. [The replay on thoughts limited to 100 tokens](closed_thoughts/RESULT.doc.jsonl) stopped, so no fresh questions are drawn. Limiting the thought had left 62 of 240 stored answers wrong, at about 1.2 processor minutes each. Before that, queries written after a thought were the only ground among our results: [a count on answers that exist](error_signals/GROUND.doc.jsonl) found 9 wrong among 62 finished queries that returned rows. [Step 0 of a screen on them](error_signals/THOUGHT-SCREEN.doc.jsonl) ran. The model reading was withdrawn: on made-up data its rule missed even strong signals, and counting the columns that a query returns already catches 4.74 of the 9 in 15 reviews. So signals during a thought stay untested. In two illustrative scenarios, comparing with the control alone would need 296 or 552 new questions, about 8 to 15 hours of processor for answers with a thought and at once, and the full test could need more. It isn't bought. Both ways got 104 of 128 right: thinking corrected seven answers and spoiled seven, so no net gain in accuracy here justifies its extra cost. This is reopened for work where a thought clearly helps and still leaves many wrong answers. [A shop's rulebook](house_rules/G1-SCREEN.doc.jsonl) and [rhyming verse](verse/RESULT.doc.jsonl) weren't ground. [A search in real code changes](NOT_RUN.doc.jsonl#g1-small-real-code-changes) left ten that are fair to two readers, that their commit's test tells apart and that fit the reader's window. [Stock Inkling made them](small_changes/RESULT.doc.jsonl) at once and with a thought, as [a headroom check](small_changes/PLAN.doc.jsonl): none confirmed right at once, and with a completed thought 4 passed their commit's tests, 2 are silent misses and 4 are unknown, because their thought reached its limit. Two of the 4 differ from the intended change, one with a known fault. That passes. It earned only a count of public code changes, and [that isn't run](NOT_RUN.doc.jsonl#g1-a-count-of-fresh-public-code-changes): the 44 requests that it was planned for would give about 9 silent misses, where two simulated scenarios with a gain of .75 to .85 in AUC took 65 and 110. [A screen of made-up code changes](NOT_RUN.doc.jsonl#g1-small-code-changes-that-we-make-up) isn't run either: a free thought costs more than a first screen may, and a pass with a short one would only earn a plan to measure a gain that no test has shown. The pass shows nothing about G1 yet, and ten requests are few. Six replies at once gave the old function back. [A cheaper rival](small_changes/RIVAL-RESULT.doc.jsonl) ran on the same ten: told at once that the function has to change, and asked again where it came back unchanged, Inkling got none confirmed right, so the thought leads. This wording and a second ask didn't match the thought's passes, and why the thought helped stays open. That only settles how a larger test on code changes would ask, and none is planned. On 2026-12-27 the owner authorized a public suite of several hundred coding tasks as a source of real requests. It stays unspent: two files of a public set were fetched for a count, and no suite is used for internal signals now |
| G2 | [Missed](second_model/RESULT.doc.jsonl): 993 of 1,217 right expected, against 1,016 for the best rival | [Work where neither model is simply better](second_model/AUDIT.doc.jsonl#what-a-next-g2-test-needs-before-anything-is-run), counted first. The twelve kinds are none, and nor is [a shop's rulebook](house_rules/RESULT.doc.jsonl#what-it-means) | None ready |
| G3 | [Missed](lesson_choice/RESULT.doc.jsonl): chosen lessons 86 of 120, always keeping a confirmation 88, showing all six examples 92. [Two later designs](NOT_RUN.doc.jsonl) were too weak to run | A job with hundreds of checked answers whose rules depend on meaning | None ready. [A screen on a shop's rulebook](house_rules/G3-SCREEN.doc.jsonl) stopped before any model ran: a small program that learns from 300 checked messages gets 23 of 32 there on average, so we don't spend an hour on choosing lessons for the prompt; [a count on real flight questions](atis_supply/RESULT.doc.jsonl) leaves about as many new combinations as a gain of 5% needs if a model got all of them right, so no model run is bought for those alone. On the same questions, [dropping the examples that a small program had flagged](atis_retention/RESULT.doc.jsonl) gave 8 of 12 right against 10 with all of them kept, and stopped there. [Eight of 60 pairs of public bug fixes had a "teaches" label for the last earlier fix in the same file, and one disputed duplicate was credited](fix_lessons/RESULT.doc.jsonl). That is under our spending rule, so Inkling isn't tested on it. [None of 603 sources in public bug trackers met all our rules](routing_supply/RESULT.doc.jsonl). The closest fell 17 scored requests short, so Inkling isn't tested there. [Rules that repair Inkling's own database queries](repair_rules/RESULT.doc.jsonl) reached at most 18 of 349 wrong ones, against a bar of 53, and stopped before any model ran |
| G4 | No qualified skill. [Odd-one-out](odd_one_out/RESULT.doc.jsonl) leaves room in cost: 219 of 236 right with a thought, 191 at once | A skill that cheaper help doesn't supply | [Solved puzzles in the prompt weren't enough](odd_one_out/CHEAP-RESULT.doc.jsonl): 199. [One LoRA](odd_one_out/lora/RESULT.doc.jsonl) got 204 and is closed. [Rhyming verse](verse/RESULT.doc.jsonl) leaves more: 8 of 12 right with a thought, 1 with cheap help. [Its LoRA](verse/lora/RESULT.doc.jsonl) got 2 of 24 and is closed. Both had to skip the thought. [The SQL LoRA](lora_function/quick/sql/cost/RESULT.doc.jsonl) got 52 of 64, and three fixed examples got 52 for the same price. [The audit](lora_function/AUDIT-2.doc.jsonl) stops LoRAs of this kind. [A shop's rulebook](house_rules/RESULT.doc.jsonl) has newly invented rules. Its LoRA got 9 of 32, a thought 31 and a program 29, so it is closed. By the audit the goal went to the owner, not another LoRA. On 2026-12-27 the owner kept it open under a new regime: reversible weight transforms that aren't LoRAs, or adapters over attention and MLP or distilled from thoughts, tested on knowledge too large to fit in a prompt. [A first step without a model](kits/STEP0.doc.jsonl) didn't drop a made-up catalog of 2,952 repair kits: the shortest table tried takes 14,249 tokens against a window of 8,192, and a small program got 27 of 32 requests, under the stop at 30. In [the screen with the model](kits/SCREEN.doc.jsonl), stock Inkling read each of 32 fresh messages and that program found the kit: 29 right, one short of the stop at 30, and 28 for the program alone. So the frozen stop didn't hold. Afterwards [the catalog was closed](kits/ARMS.doc.jsonl) as a decision on spending: a clear lead on these 32 needs all 32 right, and an adapter would save about 4 seconds a request. The arms with looked-up passages don't run and nothing is trained, which shows nothing for or against an adapter. [The audit that followed](lora_function/AUDIT-3.doc.jsonl) stops knowledge that can be written as rules or a table, because the rulebook and the catalog both ended. The next candidate is knowledge that only decided cases hold: public customer messages in 77 intents. In [a count without a model](intents/COUNT.doc.jsonl#after-the-count) the best ordinary classifier got 280 of 320. That leaves 40 possible gains, above the 30 that the rule required. In [a screen on 32 later messages](intents/SCREEN.doc.jsonl), any rival that got 30 right would have stopped the idea, and none did. The three free classifiers got 27, 29 and 28. Stock Inkling got 27 at once and 27 with a thought. A classifier on stock's states, fitted on 1,968 solved messages, got 19. The full classifier wasn't bought and nothing is trained: a published classifier on fixed encoders gets 93.36% of this set's test, and the scenario for an adapter was 93.75%. [The fourth audit](lora_function/AUDIT-4.doc.jsonl) found that none of the last six candidates compared a reversible change with an adapter, and that no candidate in the record meets the three points that a next one needs. It gave the owner a choice of three. The owner answered the same evening in their own words: stop searching for marginal benchmark wins, and focus on one use case, which is to specialize a running model dynamically, improve held-out tasks and undo the transform exactly. A tiny external classifier or a LoRA that wins on quality, cost and latency retires a candidate. A first stage tested the form, not a skill: [the state-tracking cut `r2b4` written into the weights against the same file kept beside them](lora_function/state/beside/RESULT.doc.jsonl), on one loaded model and two sets of 12 open questions. On equal tokens writing in led by -3.3% on one set and by +4.6% on the other, where the rule asked for 5% on both. The later block was the faster one in both sets, so the run doesn't say which form is faster. All five blocks got 12 of 12 right, and every byte was restored. The side products that writing in saves took 0.40% of a step, and 0.49% at 32 directions a matrix, so no run with another small cut follows. By our reading of the owner's rule a tie goes to the simpler form, and `r2b4` written in is retired on this runner at this session length. The owner hasn't ruled on ties. None of our candidates has shown all three parts of the use case against a simpler baseline. **So nothing further is bought for G4, and [we recommend that the owner freeze it](lora_function/AUDIT-4.doc.jsonl#after-the-first-stage-we-stop-spending-on-g4) as a negative result on what we tried.** That doesn't show that no such skill exists, and exact undo on a running model stands. We suggest reopening it for a clear benefit on held-out tasks over the strongest cheap alternative that applies, or for a concrete need in deployment. **The same evening the owner froze this experiment as a negative result,** kept the reversible mechanism and the option to reopen it "for a use case where an adapter genuinely beats simpler alternatives", and ended the spending on this benchmark. A screen of one hour on a graphics chip for shader repair was asked for on 2026-12-28 through a relay that we couldn't confirm at its source. [It isn't run](NOT_RUN.doc.jsonl#g4-one-hour-on-a-graphics-chip-for-shader-repair): nothing shows that it fits in an hour with training counted, and neither a cleared chip, a trainer for it nor new tasks are ready here |
| G5 | Not tested | A qualified skill, and a gain in G2 or G3 | Waits for these |
| G6 | Not tested on Inkling | Several qualified skills to learn from | Waits for G4 |

**Rung 2.** These development results guide the next experiment.

| Study | What it tells us |
| --- | --- |
| [ST14](inkling_warp_v14/README.md#what-the-specialist-contributes) | The specialist solved 15/16. Removing 72 query, key and value updates preserved every outcome. Those updates alone solved 0/16. Check the target before fitting. |
| [ST9](inkling_warp_v9/README.md) | A rank-one LoRA changed only layer 23’s attention output projection. On one archived miss, the columns omitted by the compact edit alone fixed the answer. Check which inputs the edit covers. |
| [ST8](inkling_warp_v8/TABLES.doc.jsonl) | Sine and rotation each scored 27/32. Rank-one LoRA scored 28/32. [Exact undo](inkling_warp_v8/README.md) covered Q16 after lossy conversion from FP16. |
| [LoRA to function](lora_function/RESULT.doc.jsonl) | Trained on the task, 612 bytes of translation kept 11 and 15 of 15 repairs. No nonlinear form has met its rule for beating that. Asked for Python instead, translation broke no answers and the fold broke 10 of 28. |
| [Swift adapter](lora_function/swift/RESULT.doc.jsonl) | Saved about 19% of decode steps with three to five fewer right in 240. Missed the original 25% screen; continue rank-4 follow-up on fresh cases with matched quality and full cost. Character editing remains a separate track. |
| [Thinking control](helper_screen/RESULT.doc.jsonl) | Inkling solved 474–477/480 with thinking and 230/480 with forced answers. A weak control can exaggerate the benefit. |
| [State tracking #3 blind](lora_function/state/fresh/RESULT.doc.jsonl) | On the blind draw, full #3 scored 118/120 with 44% fewer steps (28,340 vs. 50,494), the 524 KB file scored 118/120 with 42% fewer steps (29,455), and stock scored 119/120—missing its frozen bar by one (the earlier draw was #3 120/120, 46% fewer steps). G4 remains at zero qualified skills. |
| [Solved examples on #3](lora_function/state/examples/RESULT.doc.jsonl) | On 36 open questions, three solved examples in the prompt gave stock Inkling 89% of the custom file's step saving without editing weights. |
| [Equal-size r2b4 on #3](lora_function/state/even/RESULT.doc.jsonl) | An ordinary equal-size quantized low-rank cut (`r2b4`) tied `#3`'s custom file and was smaller—confirming equal-size ordinary LoRA and unmerged adapters must gate G4 directly. |
| [SQL LoRA, round 2](lora_function/quick/sql/RESULT2.doc.jsonl) | The LoRA got 109 of 128 queries right. Stock with looked-up examples and no thought got 104 and wrote as little, but read 3 times as much. The LoRA is dropped. Thinking gave no net gain with those examples. |
| [SQL LoRA, at full cost](lora_function/quick/sql/cost/RESULT.doc.jsonl) | On 64 new questions the LoRA and three fixed examples in the prompt got 52 each, for the same price. Closed. |
| [Shader repair by prompt](wgsl/prompts/RESULT.doc.jsonl) | Stock with three solved repairs and no thought got 52 of 64 right, a free thought 59. The lead of 7 missed the 8 that the rule asks for, so no LoRA is trained. |

The owner’s [shortlist](SPECIALTIES.doc.jsonl) from 2026-12-18 includes rhyming
poetry, odd-one-out word puzzles and WGSL writing or repair. The [WGSL repair
set](wgsl/RESULT.doc.jsonl) missed its quality gate. Four of six misses in the
best setting were cut short. On [48 new tasks](wgsl/sealed/RESULT.doc.jsonl),
thinking repaired 44 and answering at once 27. [On 64 more](wgsl/prompts/RESULT.doc.jsonl)
answering at once got 45, with solved repairs in the prompt 52, and thinking
59. Its lead of 7 is one short of what we ask for before training a LoRA.
On [whole compute shaders](wgsl/programs/RESULT.doc.jsonl) it got 21 of 32 right. A
[second attempt](wgsl/second_try/RESULT.doc.jsonl) mended 4 to 6 of the 11 misses. That is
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

<!-- project-goals:end -->

</details>
