North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a LoRA whose skill stock Inkling lacks. This finds one sooner by trying more kinds of skill, 32 questions each.
Headroom check: of the [64 listed adapters](ADAPTER_RANKING.md#ranked-candidates) we have tested the behavior of eight (rows 2, 3, 4, 7, 12, 13, 25 and 62). The one that got furthest gave a file that [missed by one answer in 120](state/fresh/RESULT.md). The authors of rows we have not tried report gains of 20 points and more.

# Quick round: 32 questions a skill, many kinds of skill

**Approved 2026-12-23.** The owner told the builder directly to publish the first skill, [row 14](quick/policy/PLAN.md), and run its 32 questions. The numbers of questions for the whole round, 32 first and then 64 and 128 to break ties, reached us as the owner's through another session, with the final confidence rule set later. The sorting lines below are ours and provisional.

**A quick round sorts. It claims nothing.** It uses the authors' own held-out questions and graders. The blind-test rules apply to what survives it.

## The round

Three arms answer the same 32 questions, greedy, in one process, taking turns:

- **Stock at the author's setting.** It shows whether we see the gain the author reports. If not, our setup is the first suspect.
- **Strong stock:** the next thinking effort up, with three solved examples in the prompt. The examples come from the author's training questions.
- **The LoRA** at the author's setting.

The LoRA is compared with the better of the two stock arms. To be kept for cost, it must also be cheaper than the other one if that is at most 1 behind. The questions, examples, grader and settings are pinned before the run.

| After 32, against the better stock arm | Verdict | Next |
| --- | --- | --- |
| At least 6 more right, and a coin toss would do as well at most 1 time in 20 | **Keep** | Its own plan and a blind test |
| At most 1 fewer right and at least half right, in fewer seconds, and in fewer steps with the whole 95% interval below zero | **Keep, for cost** | Its own plan and a blind test |
| Otherwise, at least 2 more right | **Tie** | 64 questions, then 128 |
| Anything else | **Drop** | The next skill |

**Why strong stock is in the first round.** #4 and #7 [lost to stock's thought](AUDIT.md), Hemlock lost to four examples, and Swift lost to being asked to be brief. We found each of those late. The audit already says to screen stock's thought first. An outside review on 2026-12-23 pointed out that the first draft of this page did not.

**Why 6.** If the LoRA is no better than stock and they differ on 8 of the 32, it leads by 6 or more about 4% of the time. If they differ on 16, luck does that about 11% of the time, so the coin toss is asked as well: it takes each question on which they differ and asks how often chance alone would favour the LoRA as much. A LoRA needs to be about 19 points better to reach 6 half of the time. Smaller gains land in the tie row and need more questions.

The lines grow with the round. At 64 questions 8 more is kept and 4 more is a tie. At 128, 12 more is kept, and 6 more goes to the owner. The other limits stay as they are.

[quick.py](quick.py) runs a round. [quick_read.py](quick_read.py) applies this table to the marks that each skill's own grader gives. Seconds count the reading of the examples. A server that keeps a fixed opening would pay for that once, so a LoRA kept for cost must show its saving that way too in its own plan.

## On paper, four of the six are out (2026-12-23)

Two reviewers read the authors' published replies, tables and weight headers for all 64 rows, without running a model. They agree on this:

| Row | What the gain is | Now |
| ---: | --- | --- |
| 26 | All 28 documents that stock failed have one cause: the text says "zero data breach fines", stock writes 0 and the key wants null. Count 0 as right and stock gets 40 of 40 | Dropped |
| 23 | The scorer wants six exact keys. The prompt calls four of them optional | Dropped |
| 28 | By meaning the LoRA is 8 of 1,302 worse on answerable questions and 4 of 441 better at abstaining. The rest is one fixed sentence and citing every sentence | Dropped |
| 11 | A renamed copy of the given function passes, and the author cut stock off at 1,024 tokens | Dropped unless the checker also measures speed |
| 49 | Better queries, or habits of the key. The author never tried examples or thinking | [Kept for round 2](quick/sql/RESULT.md), then [dropped](quick/sql/RESULT2.md): 109 of 128 right, but stock gets 104 with better examples and writes as little. [For cost](quick/sql/cost/RESULT.md) three fixed examples match it |

Row 10 was the other hope, for a fault in 12% of replies. The fault all but goes away when replies are not sampled at random: 1 of 40 for stock and 2 of 40 for the LoRA. That is free, and we already do it.

Row 14's run was interrupted after 12 questions in each arm. Those answers stay unmarked, and it has not been restarted. Looking back, [a program](on_disk/RESULT.md) written with the published cases in view gets all 201 of the author's test cases, so we don't plan to.

[Row 49](quick/sql/PLAN.md) needs more than 32 questions. If its whole gain survives, 32 questions would show it 17% of the time and 128 would 74% of the time, by a reviewer's count from the author's fixed and broken answers. Its round also needs an arm that this page forgot: stock at the LoRA's own effort with the three examples. On [#3](state/examples/RESULT.md) that cheap arm gave most of the saving.

Beside it we screened a skill that we would have taught ourselves, calling Reploid's tools. [Stock can already do it](calls/RESULT.md) once it is shown how.

## The skills, in order

Numbers are the authors' own, against stock at their setting. "Expected" is that gain scaled to 32 questions. Against strong stock we expect less, and we do not know how much.

| Order | [Row](ADAPTER_RANKING.md#ranked-candidates) | Skill | Stock to LoRA, by the author | Expected | Graded by |
| ---: | ---: | --- | --- | ---: | --- |
| 1 | 14 | Decide a case under a written policy | 38 to 45 of 45 on its out-of-distribution set, 12 to 19 of 20 on cases whose facts flip the decision | +8, with 16 from each set | Exact checker |
| 2 | 26 | Pull fields from a document, null when absent | 30% to 100% of 40 trap documents perfect | +22 | Exact fields |
| 3 | 11 | Write a GPU kernel | 1 to 19 of 32 | +18 | Running it |
| 4 | 23 | Turn a finance request into a tool plan | 0 to 38 of 39 | +31 | Strict JSON check |
| 5 | 28 | Answer from a source, or say it does not | 86.0 to 95.0 points | +3 | The author's scoring rules |
| 6 | 49 | Write a database query | 71.5% to 80.0% of 1,034 | +3 | Running the query |

**What each row still needs:**

- **14** is ready: [its plan](quick/policy/PLAN.md). Its author ran both at low effort and says stock tends to give a short answer there, so more thought may close the gap.
- **26** also changes the image part of the model. These questions are text only, so the loader skips those weights and counts them.
- **11** is graded for right answers only, since speed needs a GPU. Triton can run a kernel on a CPU in its interpreter mode, which we have not tried. The author tested 32 kernels. Two published files hold 20 of them, and the other 12 still have to be found. The author also says stock ran out of room at 1,024 tokens, so our round gives both more.
- **23** may only teach a format, strict JSON with six keys. Stock scores zero, and the examples are likely to settle it.
- **28 and 49** are the thinnest gains here, so they go last. They are kept for variety. For 28, what counts as right has to be fixed first, since its author scores in points and says most of the lead is the form of the reply. 49 needs the public Spider databases.

**Changed from the list we were sent, and why:**

| Row | Skill | Change |
| ---: | --- | --- |
| 5 | Multi-hop lookup | Out. Its page and its sibling's (22) no longer open to the public, and we never downloaded either. Row 49 takes its place. |
| 15 | Purchase approval | Row 14 instead. It is the same kind of skill with an exact checker and single questions. Row 15 is scored by episode, held six orders it should not have, and missed its author's own bar. |
| 10 | Stopping once it has the answer | Later. Stock fails this way in 11.9% of replies, so 32 questions would show about 4 failures. |
| 6 | How a complaint will be closed | Later. It predicts what a company did, so even a careful reader gets many wrong, and its author gives no score for stock. |
| 17 | Grounded writing | Later. Its score comes from another model as judge, not from an exact check. |
| 39 | Coding tools | Later. Its author reports the same tasks solved with 16.5% fewer tokens, over long runs in real repositories. |

**What a kept skill must still show.** A cut file is the LoRA's own change in fewer bytes, which other work already does. What is ours to test is putting it into the live weights and taking it out exactly, with no second copy kept. So its plan also measures the plain alternative, the same small file kept beside the weights, in seconds and in memory. We have not measured that yet.

## Execution and runner rules (2026-12-23)

- **Detached execution and clean recovery.** Launch timed runs detached (`systemd-run --user --collect` or a detached `tmux` session) so terminal disconnects cannot interrupt them. Keep interrupted partial outputs sealed and ungraded; never resume or mix partial runs with fresh ones.
- **Jupiter GPU lease and Reploid coexistence.** Coordinate the `jupiter-gpu` bus lease with its holder before any GPU run. Do not evict `reploid-inkling-jupiter` without owner approval (note Jupiter's 120 GB shared GPU pool vs. the 0.5 GB dedicated slice reported by `rocm-smi`).
- **Qualifying a faster runner.** Keep row 14 (`quick/policy/PLAN.md`) unchanged if restarted under its published plan. For any batched GPU or cached-prefix runner upgrade, qualify it first on 4–8 fixed practice items (within-GPU batch/prefix invariance plus scoped CPU/GPU scored parity, peak memory, and end-to-end throughput) and keep all three arms matched on one backend.
- **The GPU reader reads as the CPU does (2026-12-23).** [device.py](device.py) passed [device_check.py](device_check.py) on Jupiter, and [the record](device_check.json) holds every number. Four prompts of 203 to 1,670 tokens gave the same next token as the CPU at every position, with and without a LoRA, and so did twelve prompts side by side. Seven readers broken on purpose all failed. The first run failed on one pick between two experts with nearly equal scores. We changed that limit from 0.0001 to 0.001 after we had traced the failure to rounding, and a reviewer from another model family agreed. The smallest gap in a broken reader that picks wrongly is 0.06. **Not shown yet:** whole answers, and taking a LoRA out again, on the GPU.
- **No graded round runs on the GPU yet (2026-12-24).** [quick.py](quick.py) can now run a whole round there with `--device cuda`, and [quick.sh](quick.sh) with `DEVICE=cuda`. The check of whole answers failed one rule on its last set. That set has three practice questions after a long opening of solved examples. The CPU read one of the GPU's texts again, with the GPU's experts. At one or more of its 2,854 tokens the two states lay 0.079 apart, and the limit is 0.05. Every next token there was the same, and the other texts and sets were within all limits. One token alone breaks the limit. On the same text two builds of PyTorch on the CPU lie only 0.018 apart there, and the GPU 0.079 to 0.119 from them. But with the text one token shorter, one CPU build moves by 0.052 itself. So we have shown neither that the GPU is off nor that rounding explains it. The limit stays, and the GPU is not cleared. [device_answers.py](device_answers.py) holds the rules and sets, and [the record](evidence/gpu-answers.jsonl) every result and the diagnosis. [device.py](device.py) has changed since the record above. It now takes the memory for a whole batch at once, because a practice round ran out of memory while its cache grew. [Finding wrong queries](../error_signals/PLAN.md) uses this [shared.py](shared.py) and `quick.py`, on the CPU.
- **Parallel preparation.** While one timed screen holds the execution host, prepare upcoming skills (`#26` text-only vision-weight filter, `#11` untruncated kernel harness) concurrently.

**Limits.** Authors' questions may favour their own LoRA. Six skills are not all skills. A drop says that 32 questions showed no large gain, not that the LoRA has none.
