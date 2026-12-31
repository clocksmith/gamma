North-star link: [G4, replace one specialist](../../../README.md#replace-one-specialist) needs a LoRA whose skill stock Inkling lacks. This is [row 49](PLAN.md)'s second round, in which stock gets its best try.
Headroom check: in [round 1](RESULT.md) the LoRA got 109 of 128 right and stock's best arm 97, but 115 against 111 when the form of the result is forgiven. Telling stock that form could close most of the gap.

# Row 49, round 2: does the LoRA beat stock at its best?

**Published on 2026-12-24, before any answer to round 2 existed.** Two blanks are filled in below before the run. It asks the same 128 questions, with the same tables and the same grader. Only stock's prompts are new.

**One idea came after round 1's result.** We saw there that most of the LoRA's lead is the form of the result, so now we tell stock the form. The LoRA is not told, so this can only help stock.

## The arms

| Arm | Effort | Examples | Told the form | May think | Hours on the CPU |
| --- | --- | --- | --- | --- | ---: |
| `told` | none | round 1's three | yes | yes | 2.1 |
| `best` | high | three looked up | yes | yes | 3.0 to 5.2 |
| `both` | none | three looked up | yes | yes | 2.7 |
| `fast` | none | three looked up | yes | no | 1.0 |
| `lora`, again | none | none | no | yes, but it never did | 0.3 |
| `few` and `stock`, only if run again | none | three, and none | no | yes | 2.1 and 2.0 |

**The four new arms and the LoRA take 9 to 11 hours on the CPU.** The hours come from round 1's seconds, on a computer that was busy: 0.18 a token written, 0.024 a token read together with others, and 0.13 a token read alone. For high effort they assume 350 to 700 tokens a question. We have no such figures for the GPU.

**Two arms were designed and cut:** looked-up examples without the form, and high effort with round 1's three examples. Each is part of an arm above, and more arms would favour stock by luck.

**Effort.** Effort "none" does not stop stock from thinking. In round 1 it wrote about 296 tokens a question. In our earlier tests a higher effort made the thoughts longer and got no more right:

| Test | Effort none | Low, 0.2 | High, 0.9 |
| --- | ---: | ---: | ---: |
| [Work questions](../../../helper_screen/RESULT.md), right of 480 | 477 | 474 | 474 |
| Tokens in a thought | 179 | 147 | 212 |
| [Shader repairs](../../../wgsl/RESULT.md), right of 24 | | 15 | 15 |
| Tokens in a thought | | 1,071 | 2,507 |

`best` takes high because it is what the model's own template uses when nobody sets an effort. Then nobody can say that stock was held back. It gets 1,024 more positions, because 19 of the 24 shader thoughts were cut off.

**`both` is `best` at the effort that round 1 used.** 20 of the model's 24 blocks see only the latest 1,024 tokens. After a thought of 600 tokens, none of the 128 questions would still have all its tables in view there. If high effort thinks that long, `best` could lose for that reason alone.

**`fast` is stock at the LoRA's price.** Its answer is opened for it, so it cannot think. Without it, "keep the LoRA for its cost" would mean only that nobody had tried stock without a thought.

## The examples looked up for each question

- **From where:** the 6,929 training questions that the LoRA learned from. None of their 140 databases is among the 19 here.
- **How:** by shared words and pairs of neighbouring words, where rare ones count more. Words that name a table or column of the question's own database are blanked first, so the lookup finds queries of the same shape and not of the same topic. It uses no model, and only the question and its tables.
- **How well,** tried on 1,200 training questions against the other training databases:

| Lookup | A query of the right form among the first 3 |
| --- | ---: |
| Round 1's three fixed examples | 38% |
| Plain word overlap | 61% |
| Pairs too, nothing blanked | 64% |
| **As built** | **71%** |

Five examples would give 77% and eight 82%, but they push the tables out of view.

**Where they stand.** The order is tables, form, examples, question, so what matters most at the end stands late. The tables and the form are the same for all questions on a database, so they are still read once. The examples differ, so each question reads its own 140 tokens or so. Examples before the tables would have made every question read its tables again, 372 tokens on average. The examples come without their own tables, because those would not fit.

| Arm | Read once for each database, all 19 | Read for each question, mean | Longest prompt | Positions | All tables in view at the start | After 330 more tokens |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `lora`, `stock` | 7,025 | 17 | 1,088 | 3,200 | 119 | 109 |
| `few` | 18,083 | 17 | 1,670 | 3,782 | 119 | 109 |
| `told` | 20,971 | 17 | 1,822 | 3,934 | 119 | 109 |
| `best` | 10,340 | 140 | 1,403 | 4,641 | 109 | 90 |
| `both`, `fast` | 10,302 | 140 | 1,401 | 3,615 | 109 | 90 |

The last two columns count questions, of 128, for the 20 blocks. The other four see everything. The LoRA and `fast` write about 33 tokens, so only the first of the two applies to them.

## What stock is told

Six habits in five sentences, 151 tokens. Each comes from counts over the training part, and [count_form.py](count_form.py) makes them again.

| Told | In the training part |
| --- | --- |
| Return only the columns asked for. Leave out ids, counts and the value you sort by, unless asked | When a query sorts and takes one row, it leaves the sort value out in 842 of 938. An id comes back unasked in 144 of 4,880, and a count in 18 of 4,890. Of those 4,890, 696 queries do count something, and 678 of them keep the count to themselves |
| In the order the question names them | 452 of 480 |
| Keep repeated rows, and use DISTINCT only if the question says different, distinct or unique | No DISTINCT in 6,101 of 6,386 that do not say so. DISTINCT in 424 of 543 that do, and most of the others group instead |
| Sort only if asked. For the most or the least, sort and take one row | Unsorted in 5,299 of 5,344 with no word for an order. One row by sorting 938 times, all ties kept 53 times |
| For a number per group, return the group too, and leave out groups with nothing to count | The group is there in 525 of 531. No query of the 6,929 uses LEFT JOIN |
| Do not merge, round or rename columns | None of the 6,929 does |

## Where it runs

**On the GPU, if the runner is qualified by 12:00 ET on 2026-12-24. If not, on the CPU.** This is decided once, before the run. A run that stops is set aside unmarked, and the whole round starts again. No round mixes the two.

**Decided on 2026-12-24, before any answer of this round: the CPU.** The check of whole answers failed one of its rules on the GPU, on the last set, so the two blanks below stay empty. We had decided beforehand that a failure there sends the round to the CPU. [QUICK.md](../../QUICK.md) has the numbers. The round starts when the test of [finding wrong queries](../../../error_signals/PLAN.md) leaves the computer free, because the two do not fit in its memory together.

### On the GPU

**All seven arms run there together, in one process:** `stock`, `few`, `told`, `best`, `both`, `fast` and `lora`. None of round 1's answers is used.

**The GPU round's own marks count.** We already know round 1's marks for `few` and `stock`. They are shown beside the new ones and decide nothing, whatever either of them is.

Fixed before the run:

| What | Value |
| --- | --- |
| Lanes, the same for all seven arms, from the builder's measured limit | ____ |
| Most GPU memory | 34 GB |
| The CPU's saved readings for this LoRA, SHA-256 | ____ |
| The runner, qualified at this round's sizes | a prompt of 1,822 tokens, and 4,641 positions with that many lanes, with and without the LoRA |

- **The published check does not cover these sizes.** [Its record](../../device_check.json) stops at prompts of 1,670 tokens, and its readings (`8d4b408b96c6…`) are for this LoRA. So the CPU's readings are made again with this round's longest prompt, and their hash goes into the table.
- **Memory.** A lane takes 1.8 GB when all 4,641 positions are full. The published check reached 34 GB.
- **An arm may drop its openings.** An opening is the reading of one database's tables that its questions share. If the openings of seven arms do not fit in memory together, an arm drops its own when another arm's turn starts and reads them again at its next turn. That changes seconds and no answer. Tokens read are then still counted once for each database, and the second readings are shown beside them.
- **Each arm must reproduce the CPU's readings before it answers.** The runner stops if one does not.

### On the CPU

[PINS2.sha256](PINS2.sha256) names every file of the round's folder. `quick.py`, `shared.py` and `quick.sh` are newer than in round 1. With them, a practice round of eight made-up questions ran through all five arms on the CPU on 2026-12-24. The LoRA's eight answers were the same as with the older files.

**`stock` and `few` are not run again, if the LoRA repeats itself.** Their prompts, settings, batches and weights would be the same, and the decoding is greedy. But two experts can score so alike that rounding picks between them, so sameness has to be seen. The LoRA runs again for 20 minutes. If all 128 of its answers are the same as before, round 1's answers for `few` and `stock` stand. If one differs, `few`, `stock` and the LoRA are run again before any mark, and that LoRA has to match this round's. If it does not either, all seven arms run in one process.

[rule2.py](rule2.py) refuses to read round 1's arms unless the LoRA's answers and its weights are the same in both runs. The seconds of the two runs are not compared.

## The rule

"Best" is the stock arm with the most right, `few` and `stock` included. A stock arm is **cheap** if it is `fast`, or if it writes at most 3 times the LoRA's tokens. **Clearly ahead** means at least 8 more right, and a coin toss would do as well at most 1 time in 20.

| The LoRA is | Next |
| --- | --- |
| Clearly ahead of every stock arm | **A blind test of its skill,** with new questions |
| Not that, but at most 3 behind the best, and clearly ahead of every cheap arm | **A blind test of its cost alone.** It has to be as right as the best stock arm for fewer tokens |
| 4 or 5 behind the best, and clearly ahead of every cheap arm | **The owner decides** |
| Anything else | **Dropped** |

**Why the owner has a line.** Round 1 had one too. This LoRA is our only candidate. Without the line, a LoRA that only ties stock at a far lower cost would be dropped by luck about 30% of the time, and going on costs one blind test.

A blind test compares the LoRA with the best stock arm and `fast`, both named beforehand. **A blind test of cost alone must also ask stock with a short thought,** capped at 30 to 60 tokens. The cap is fixed before that test. It costs little more than the LoRA, and nobody has tried it here. The runner cannot cap a thought that short yet.

**Tokens written decide the cost,** thoughts included. They do not depend on what else the computer does. Tokens read and seconds are reported beside them and decide nothing. The runner reads each question's own examples one token at a time, which a server would not do, so its seconds are unfair to `best`, `both` and `fast`. By round 1's seconds a token read together costs about a seventh of one written.

**A second count is reported beside the verdict and decides nothing.** The coin toss treats the 128 questions as independent, but they share 19 databases. So rule2.py also prints the LoRA's lead on each database, by number and not by name. Then it draws the 19 databases again 10,000 times with a fixed seed, and says how often the LoRA is still ahead. A lead of 12 that comes from one database alone would survive 64% of these draws.

## What chance does

[rule2.py](rule2.py) prints all of this with `--chance`. It takes round 1's marks as fixed: 109 for the LoRA, 97 for `few` and 92 for `stock`. On the GPU they may differ a little.

**Picking the best of several arms favours stock by about 3 questions.** Suppose nothing helps, and each of the four new arms would get 97 on average. The best of them and `few` still gets about 100.2. This is why the lead asked for is 8 and not round 1's 12, and why the LoRA may be 3 behind and not 1. We do not know how often two stock arms differ. The numbers assume about 15 questions of 128. With 11 or 29 the gain is 2.9 or 3.9.

**Luck favours the LoRA too.** It is here because it led by 12, exactly the line. If its true lead over `few` were 6, it would pass that line 11% of the time, and then show a lead of 14 on average. A new question set removes both effects.

| `told`, `best` and `both` would each get | `fast` would get | Skill | Cost alone | The owner | Dropped |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 97 | 90 | 69% | 31% | 0% | 1% |
| 97 | 97 | 64% | 20% | 0% | 16% |
| 103 | 90 | 11% | 87% | 1% | 1% |
| 103 | 97 | 11% | 73% | 0% | 16% |
| 103 | 103 | 9% | 22% | 0% | 69% |
| 109 | 90 | 0% | 70% | 19% | 11% |
| 109 | 97 | 0% | 65% | 14% | 21% |
| 109 | 103 | 0% | 27% | 2% | 70% |
| 109 | 109 | 0% | 1% | 0% | 99% |
| 115 | 90 | 0% | 5% | 15% | 81% |
| 115 | 97 | 0% | 5% | 14% | 81% |

So if nothing helps stock, the LoRA goes on 99% of the time, or 84% if stock is as good without a thought. If the prompt gives the skill at the same price, it is dropped 99% of the time.

**A tie and a loss.** Say `fast` would get 90. A LoRA exactly as good as each of the three thinking arms goes on for its cost 70% of the time, to the owner 19%, and is dropped 11%. If each of the three is 6 better than the LoRA, that is 5%, 15% and 81%. With `fast` at 97 a tie is dropped 21% of the time, because then the LoRA is not always clearly ahead of it.

**The blind test needs more questions than this round.** To find a true lead 8 times in 10, it takes about 160 questions if the lead is 10 in 128, 250 if it is 8, and 450 if it is 6.

## The order

1. The runner gets an option for further stock arms, each with its own prompts. It refuses an arm whose prompt does not start with the same tables and end with the same question. It is published with the pins, before the run. `grade.py` already takes any arm.
2. The place is decided, and the two blanks above are filled if it is the GPU.
3. The pins, this plan, [build2.py](build2.py), [rule2.py](rule2.py) and the hashes of the made files are published.
4. [run2-gpu.sh](run2-gpu.sh) runs seven arms, or [run2.sh](run2.sh) five.
5. On the CPU, the LoRA's answers are compared with round 1's, as text, before any mark.
6. The hashes of the new answers are published. Then `grade.py` marks and `rule2.py` reads. rule2.py first checks each arm's receipt against this plan: its effort, prompts, positions and examples, and that only `lora` had the LoRA. `quick_read.py` cannot read this round, because its rule and its arms are others.

If an arm is added or cut, this page and the made files say so before the run.

## Limits

- The questions are the ones round 1 used. This round can drop the LoRA or send it on. It cannot show a skill.
- **The coin toss ignores that questions share databases,** and so does the table of chances. Chance is larger than they say. The count by database shows how much hangs on a few of them, but 19 are few.
- Spider has been public since 2018. Every arm may have seen these questions.
- One of the 128 has the same words as a training question on another database. The lookup may show that one's query. The LoRA learned from the same row.
- Some published training queries are wrong. We did not check the 330 that are shown.
- One wording of the form, one lookup and one number of examples are tried. A better prompt may exist.
- A LoRA that was told the form too might gain as well. That is not tried.

**Who did what.** One agent wrote the prompts, the rule and the tests. It saw the 128 questions without answers and the training part. It did not open the key, any answer, the marks or the list of questions won and lost, and it read only four lines of the grader, those that take the names of the arms. A reviewer read the first draft. The arm `both`, the refusals, the count by database, the part on the GPU and the short thought in the blind test come from that review. So does the owner's line in the rule. The other numbers of the rule did not change.

**Not published here:** the questions, the examples and the made files, because of [Spider's licence](PLAN.md). The hashes say whether a copy is the same.
