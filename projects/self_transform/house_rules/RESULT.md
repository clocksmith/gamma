North-star link: [G4, replace one specialist](../README.md#replace-one-specialist) needs a skill that cheaper help doesn't give stock Inkling.
Headroom check: measured below. At once, the best prompt gets 13 of 32 right. With a thought it gets 31.

# A shop's rulebook: the LoRA missed

**The LoRA is closed. It got 9 of 32 test messages right at once. Inkling writing down the facts for a program got 29, and stock with the short rules and a thought got 31. [The plan](PLAN.md#step-3-one-lora) closes a LoRA that is more than 2 behind that bar. This one is 22 behind, so the other 96 messages aren't asked.**

| Arm | In the prompt | Right of 32 | Wrong action | Wrong fee | Wrong signature | Tokens written |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `short_shown_thinks`, the bar | the short rules, 12 solved messages, and a thought at low effort | **31** | 1 | 0 | 1 | 21,901 |
| `rules_shown_thinks` | the whole rulebook, 12 solved messages, and a thought at high effort | 27 | 5 | 1 | 5 | 53,508 |
| `facts` | how to write down nine facts, and 12 solved messages. Code decides | **29** | 1 | 2 | 1 | 1,989 |
| `rules_shown` | the whole rulebook and 12 solved messages | 13 | 12 | 6 | 11 | 846 |
| `short_shown` | the short rules and 12 solved messages | 13 | 13 | 7 | 15 | 849 |
| `rules` | the whole rulebook | 9 | 21 | 6 | 13 | 835 |
| `short` | the short rules | 7 | 19 | 10 | 15 | 847 |
| **The LoRA** | the message alone, without the rules | **9** | 15 | 12 | 19 | 851 |

All arms answered the same 32 messages. Only the two marked with a thought had one. One answer can be wrong in several ways. Two answers of `short` held no decision that the judge could read. Every answer of the LoRA held one.

## What this says

- **A thought does it.** The same prompt gets 13 at once and 31 with a thought. The thought costs 26 times the writing: 21,901 tokens against 849. On Jupiter's processor the 32 answers took 64 minutes with a thought, 8 at a time, and 9 minutes at once, 12 at a time.
- **The LoRA didn't replace the thought.** It got 9 without the rules in its prompt. Stock with the rules in its prompt and no thought got 9 and 7. All 32 of the LoRA's answers were readable decisions. We still can't tell how much of the rulebook it learned. Stock without the rules was asked the same 32 cases afterwards, in the lessons' wordings, and got none right, but there the LoRA has also learned the form of the answer. On the test's own wordings stock without the rules was never asked.
- **It isn't ahead of the best prompt at once either.** Of the messages that only one of the two got right, the LoRA has 4 and `short_shown` 8.
- **A program gets close for far less writing.** 29 right for 1,989 tokens written, against 21,901 for the thought's 31. Somebody has to write the rules as code first.
- **A longer thought over the whole rulebook did worse.** 27 of 32 for 2.4 times the writing. Five of its thoughts ran out of room before they closed.

**The training.** The LoRA saw 1,200 messages in the A wordings with their right answers, each once, in 253 updates. That took 4 hours 39 minutes on Jupiter's processor. The checkpoint after update 225 was kept, because its loss on 32 held-back A messages was the lowest: 0.078, from 2.14 at the start. Its 32 test answers took 5 minutes.

## What it means

**For G4.** [The second audit](../lora_function/AUDIT-2.md) asked for knowledge that stock lacks, so that a thought alone couldn't supply it. These rules were newly invented. Once the prompt held them, a thought did the rest. It is the third LoRA trained here that had to do at once what stock does with a thought, after [odd-one-out](../odd_one_out/lora/RESULT.md) and [verse](../verse/lora/RESULT.md), and the third miss. The audit says what follows: the goal itself goes to the owner, not another LoRA.

**For G1.** [A screen](G1-SCREEN.md) wanted to test Inkling's internal signals on the wrong answers that a thought leaves here. Its first count, which costs no computing, ended it: all 31 answers with a finished thought are right. No signal was tested.

**For G2.** A perfect choice between the two ways that work can't be more right than the thought alone: it is right on every message where the facts and code are, and on 2 more. A choice could still save work.

**For G3.** [A screen](G3-SCREEN.md) on choosing which solved messages Inkling sees stopped at its first count too, before any model ran. Three plain decision trees, grown on 300 of the LoRA's lessons with nobody writing a rule, decide 23.06 of the 32 from the facts that Inkling wrote down, on average over 100 draws of 300. From all 1,200 lessons they get 27. So we don't spend an hour on choosing lessons for the prompt here. The trees learned from each lesson's true facts, and the LoRA saw only messages and answers, so 27 against 9 isn't a fair match.

## What the miss doesn't show

- **One LoRA, one setting, no search.** Rank 8 on the query, key and value matrices, 1,200 lessons seen once. Larger adapters, longer training and training on whole thoughts aren't tested.
- **32 messages.** The LoRA is 22 behind on these 32. The 4 against 8 at once is too small to say which of the two is better.
- **One invented rulebook, and messages from sentence patterns.** [The plan's limits](PLAN.md#limits) stand.
- **Rewording left the LoRA at 9 of 32.** This count was added after the LoRA's first reading and decides nothing. [reworded.py](reworded.py) wrote the same 32 cases again in the lessons' wordings, and [paired.py](paired.py) marked them. Seven stayed right, two became right and two became wrong, so the wording changed single answers and not the count. `short_shown` got 17 where it had 13, 8 gained and 4 lost, too few to tell the wordings apart. Stock without the rules got none of the 32 right. That is the LoRA's lead in the lessons' wordings, the form of the answer included, and no measure of the rules it knows. The check that no reworded message is a lesson covers the lessons, those held back included, and the 32 original messages.

## Checks

- [The answers' hashes](ANSWERS.sha256) were pushed before any was marked, and the files are the same on both computers. The trained LoRA's two hashes were pushed before its first answer existed.
- [read.py](read.py) marked every arm that counts in the plan's rounds. It was fixed before anything was asked, and it checked each such arm's prompts and effort against [the published hashes](MADE.sha256). It skips the LoRA for SQL, which the runner insists on and nobody reads.
- [decide.py](decide.py) applied step 3's rule over 12 receipts, and checked that all have one model and runner and that the LoRA is the one whose hash was published.
- `short` and `rules` were asked again in the LoRA's round. Their answers came out as in step 1 in every field but the time taken: 7 and 9 right again.
- No answer was cut short in the plan's rounds. One thought of the bar's arm never closed. Its answer ended, is wrong, and counts as wrong.
- The reworded count came later. Its three hashes were pushed before [paired.py](paired.py) marked it, and that script checked its prompts against [the published hashes](MADE.sha256), the model and the LoRA. One answer of stock without the rules didn't end there; it counts as wrong.

## How it ran

Training started on 2026-12-26 at 16:54 ET and ended at 21:34 with all 253 updates. A first start at 16:33 had stopped itself after 13 updates: [step 2](PLAN.md#step-2-the-bar) ran beside it, and the engine wants 32 GB free at every update. So the three ran one after the other: the training, the LoRA's first 32 answers, then stock with a thought, which ended on 2026-12-27 at 02:17 ET. Nothing of the stopped runs was marked.

## Said before the LoRA or the bar was read

**Which arms go on, said before the LoRA or the bar is read.** Two prompts are level at 13. If the LoRA isn't closed after 32, `short_shown` is the prompt at once that is asked the other 96 messages, because it reads less. If the two arms with a thought are level too, `short_shown_thinks` goes on, for the same reason.

**How the LoRA's answers are checked, said before any is read.** [decide.py](decide.py) checks the runs against each other and applies [step 3's rule](PLAN.md#step-3-one-lora), so nothing is chosen by hand.

- Every run has to hold exactly its planned arms, with the model and runner of step 1. The LoRA has to be the trained one. Its hash is published beside the hashes of its answers.
- `short` and `rules` are asked again in the LoRA's first run. Their answers have to come out as in step 1 in every field but the time taken. If one differs, the runs can't be compared, and nothing is marked until we know why.
- The arm with a thought that goes on is the better of the two on the first 32, and the script refuses another one later.
- After 128 messages, "clearly ahead" is counted on the messages that only one of the two got right, the LoRA or `short_shown`. The LoRA needs 8 more of them than `short_shown` has, and a lead that a coin toss gives at most 1 time in 20. So 13 against 5 passes, and 14 against 6 doesn't.
- In steps 2 and 3 the round for the bar holds two arms that count for nothing: the LoRA for SQL, and stock without the rules. The runner refuses a round of two arms. Our reviewer found that before anything ran.
