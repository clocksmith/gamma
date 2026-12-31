North-star link: GOALS needs an adapter with a real, separate ability before any function can replace it. This checks whether adapter 7 has one, and on which passes it works.
Headroom check: room exists if stock answering at once gets 32 or fewer of 40. Above that no adapter could pass the rule below, and this one is dropped.

# Does Inkling need help settling conflicting records?

**Frozen before any answer.** [The adapter](https://huggingface.co/ekns/ceam-v12-inkling-2-mini-lora/tree/97934e1ff7638871254f182dd1752e6472155abd) is number 7 in the [ranking](../ADAPTER_RANKING.md). Its author reports 96 of 120 right against 34 for stock, both answering at once. We have not reproduced that.

**Questions.** [Forty short ledgers](README.md) ask which state is in force and which records prove it. Right means the correct letter and the correct records, in order. Spaces or a code fence around the reply are forgiven, and nothing else is. The seed stays private until the answers are locked.

| Arm | Adapter | Thought | Questions |
| --- | --- | --- | ---: |
| `direct` | none | none, level 0 | 40 short |
| `think` | none | level 0.2 | 40 short |
| `long` | none | none, level 0 | 12 of them, padded |
| `direct-111`, `long-111` | on every pass | none, level 0 | 40 and 12 |

**Rule.** The adapter arms run only if stock leaves room. It qualifies as a teacher if it answers at once and all of this holds:

1. at least 8 more right than stock at once;
2. at least 6 more right than thinking, or at most 2 net losses to thinking at half its decode steps or fewer;
3. more right than 15, which is the most any simple rule may score;
4. [60 questions on nearby abilities](../char/neighbors.py) show at most 3 net losses, both at once and after a thought.

**Reported apart.** The 32 questions with an answer, the 16 pairs with both twins right, the 8 without an answer, and the gains and losses in each. Eight gains that are all "unknown" would pass step 1, so the result must say where the gains fall.

**Long ledgers.** If the adapter leads stock by at least 4 of 12 on the padded set, the skill is said to hold on these padded ledgers. Four gains could be two pairs, so no wider claim is made. Otherwise it is reported for short ledgers alone. The lead on the same 12 short is shown beside it, since a lead of eight that shrinks to four has lost half. Twins share a ledger, so this is six comparisons at most.

**Cost.** Decode steps leave out reading the ledger. Passing step 2 on cost picks a teacher and proves no saving; that needs whole times, start to finish.

**Passes.** The author found that the second pass matters most. If the adapter qualifies, it runs with the second pass off (`101`) and with the third pass off (`110`). [The switch](../char/switch.py) must first match the ordinary installation exactly with every pass on, match the outer blocks alone with every pass off, and give the same answers read whole or token by token for each mixed setting. A run counts only if its `checks.json` holds a passing check for every setting used. An edit that is on for some passes only is a change to how the model runs, not a plain weight change, and is charged as one.

**Limits.** Ordinary code answers every question. Our prompts state which records count and the author's do not, so this is an instructed variant and scores are not comparable with the published ones. Every arm sees the same rules. The longest prompt is 2,900 tokens, because our reader is checked to 3,072 positions. Four cases in a family are too few for a percentage, so families are reported as counts. Thinking runs only at level 0.2.

## Changes before grading

On 2026-12-20, before stock had started on these questions, a reviewer found that the first headroom check did not match the rule. Stock at 27 at once and 33 after a thought would have closed the check, though an adapter at 39 would pass. Stock at 33 at once would have opened it, though a gain of 8 was then impossible. The check now follows from step 1. The rule did not change.

On 2026-12-20, still before any ledger answer existed, the same reviewer found that the [grader](grade.py) labeled some wrong short answers by the padded ledger's records. A short answer citing a record found only in the padding was called a wrong alias instead of an invented link. Labels now use only the records in the prompt that was answered. Scores and the rule did not change.

**What changed, named, 2026-12-20, before any ledger answer.** After the character adapter's gains turned out to be mostly format, a reviewing agent asked for a diagnostic. [pairs.py](pairs.py) compares two arms question by question. It counts pairs whose twins both get the right letter, and pairs both wholly right. It also counts corrected and broken decisions, repaired and broken citations, format repaired and broken, abstentions gained and lost, and wrong abstentions. The rule above still decides whether the adapter qualifies. But if it passes mostly by abstaining or by format, the result names that narrower ability. Twins differ in one fact, so the adapter is said to reconcile records only if more pairs have both letters right with it than without, counting only pairs where both arms gave a readable letter A to D on both twins, with that number shown. Pairs with a missing letter or a U are shown apart. The same reviewer showed that a missing ANSWER label alone could otherwise count as a gain. The named counts overlap.

**Two verdicts, named 2026-12-20, after stock was graded and before any adapter answer was read or graded.** Stock after a thought got 40 of 40, so step 2 needs 38 of 40 at once. [GOALS](../../README.md#what-done-means) sets a lower bar for starting to fit: "The LoRA clearly beats stock Inkling on development questions, both answering the same way." It puts thinking under the claim that a choice is best, and says "A check in a lower row never delays a higher one." So two verdicts are reported:

- **Teacher, as frozen.** All four steps above, unchanged, step 2 included. A miss below 38 is reported as a miss.
- **Start fitting, as GOALS says.** Step 1 (24 or more right at once, which also clears step 3), and the gain must be in the content. Two reviewers pointed out that without step 2, eight abstentions alone could reach 24. So fitting also needs more right on the 32 ledgers with an answer than stock has, and more readable pairs with both letters right than stock has, counted by [pairs.py](pairs.py). Otherwise the narrower gain is named and fitting does not start. Step 4 is reported here and is needed before any claim of a first result, as GOALS places nearby abilities there; it does not delay fitting.

Passing the second and missing the first means the adapter beats stock at once, not thinking, and the result says so in those words. No threshold changed.
