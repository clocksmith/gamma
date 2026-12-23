North-star link: [G4, replace one specialist](../GOALS.md#replace-one-specialist) needs a LoRA whose skill stock Inkling lacks. This finds one sooner by trying more kinds of skill, 32 questions each.
Headroom check: of the [64 listed adapters](ADAPTER_RANKING.md#ranked-candidates) we have tested the behavior of eight (rows 2, 3, 4, 7, 12, 13, 25 and 62). The one that got furthest gave a file that [missed by one answer in 120](state/fresh/RESULT.md). The authors of rows we have not tried report gains of 20 points and more.

# Quick round: 32 questions a skill, many kinds of skill

**Proposed 2026-12-23. The owner's direction reached this page through another session, so no run starts until they confirm it here.** The numbers of questions are theirs: 32 first, then 64 and 128 to break ties, with the final confidence rule set later. The sorting lines below are ours and provisional.

**A quick round sorts. It claims nothing.** It uses the authors' own held-out questions and graders. The blind-test rules apply to what survives it.

## The round

Stock and the LoRA answer the same 32 questions, at the setting its author used, greedy, in one process, taking turns. The questions, grader and settings are pinned before the run.

| After 32 | Verdict | Next |
| --- | --- | --- |
| At least 6 more right than stock, and a coin toss would do as well at most 1 time in 20 | **Keep** | The two checks below |
| At most 1 fewer right and at least half right, in fewer seconds, and in fewer steps with the whole 95% interval below zero | **Keep, for cost** | The two checks below |
| Otherwise, at least 2 more right | **Tie** | 64 questions, then 128 |
| Anything else | **Drop** | The next skill |

Why 6: if the LoRA is no better than stock and they differ on 8 of the 32, it leads by 6 or more about 4% of the time. If they differ on 16, luck does that about 11% of the time, so the coin toss is asked as well: it takes each question on which they differ and asks how often chance alone would favour the LoRA as much. A LoRA needs to be about 19 points better to reach 6 half of the time. Smaller gains land in the tie row and need more questions.

The lines grow with the round, so that luck passes them no more often. At 64 questions 8 more is kept and 4 more is a tie. At 128, 12 more is kept, and 6 more goes to the owner. The other limits stay as they are.

[quick.py](quick.py) runs a round and [quick_read.py](quick_read.py) applies this table to the marks that each skill's own grader gives.

**Two checks on the same 32 before anything is cut from a LoRA we keep.** Each has already ended a target here.

1. **Stock with more thought.** If its author ran stock at once or at low effort, stock also answers at the next effort up. [#4 and #7 both lost to stock's thought](AUDIT.md).
2. **Stock with solved examples in the prompt.** Hemlock lost there, and [#3 is being tested now](state/examples/PLAN.md). The runner cannot show examples yet. That is added when a LoRA is kept.

## The skills, in order

Numbers are the authors' own. "Expected" is their gain scaled to 32 questions.

| Order | [Row](ADAPTER_RANKING.md#ranked-candidates) | Skill | Stock to LoRA, by the author | Expected | Graded by |
| ---: | ---: | --- | --- | ---: | --- |
| 1 | 14 | Decide a case under a written policy | 38 to 45 of 45 on its out-of-distribution set, 12 to 19 of 20 on cases whose facts flip the decision | +8, with 16 from each set | Exact checker |
| 2 | 26 | Pull fields from a document, null when absent | 30% to 100% of 40 trap documents perfect | +22 | Exact fields |
| 3 | 11 | Write a GPU kernel | 1 to 19 of 32 | +18 | Running it |
| 4 | 23 | Turn a finance request into a tool plan | 0 to 38 of 39 | +31 | Strict JSON check |
| 5 | 28 | Answer from a source, or say it does not | 86.0 to 95.0 points | +3 | The author's scoring rules |
| 6 | 49 | Write a database query | 71.5% to 80.0% of 1,034 | +3 | Running the query |

**What each row still needs:**

- **14** loads as it is. Its author ran both at low effort and says stock tends to give a short answer there, so check 1 matters.
- **26** also changes the image part of the model. Our loader refuses such a file today. These questions are text only, so the loader will skip those weights and say so.
- **11** is graded for right answers only, since speed needs a GPU. Triton can run a kernel on a CPU in its interpreter mode, which we have not tried. The author tested 32 kernels. Two published files hold 20 of them, and the other 12 still have to be found. The author also says stock ran out of room at 1,024 tokens, so our round gives both more.
- **23** may only teach a format, strict JSON with six keys. Stock scores zero, and check 2 is likely to settle it.
- **28 and 49** should land in the tie row, by their authors' own numbers. For 28, what counts as right has to be fixed first, since its author scores in points and says most of the lead is the form of the reply. 49 needs the public Spider databases.

**Changed from the list we were sent, and why:**

| Row | Skill | Change |
| ---: | --- | --- |
| 5 | Multi-hop lookup | Out. Its page and its sibling's (22) no longer open to the public, and we never downloaded either. Row 49 takes its place. |
| 15 | Purchase approval | Row 14 instead. It is the same kind of skill with an exact checker and single questions. Row 15 is scored by episode, held six orders it should not have, and missed its author's own bar. |
| 10 | Stopping once it has the answer | Later. Stock fails this way in 11.9% of replies, so 32 questions would show about 4 failures. |
| 6 | How a complaint will be closed | Later. It predicts what a company did, so even a careful reader gets many wrong, and its author gives no score for stock. |
| 17 | Grounded writing | Later. Its score comes from another model as judge, not from an exact check. |
| 39 | Coding tools | Later. Its author reports the same tasks solved with 16.5% fewer tokens, over long runs in real repositories. |

**Limits.** Authors' questions may favour their own LoRA. Six skills are not all skills. A drop says that 32 questions showed no large gain, not that the LoRA has none.
