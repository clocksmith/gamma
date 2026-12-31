North-star link: [G4, replace one specialist](../../../README.md#replace-one-specialist) needs a LoRA that clearly beats stock Inkling before anything is fitted to it. This one doesn't.

# Result of round 2: the SQL LoRA is dropped

**Stock Inkling gets almost as many queries right while writing as little.** It needs three looked-up examples, five sentences on the form of the result, and no thought. It then gets 104 of 128 right and writes 4,050 tokens. The LoRA gets 109 and writes 4,160. [The rule](ROUND2.md), fixed beforehand, asks for at least 8 more, and that a coin toss does as well at most 1 time in 20. G4 stays at zero qualified skills.

| Arm | Told the form | Examples | Thinks | Right of 128 | Right, loosely | Tokens written | Tokens read | Seconds |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `stock`, round 1 | no | none | yes | 92 | 110 | 37,910 | 9,182 | 7,306 |
| `few`, round 1 | no | three fixed | yes | 97 | 111 | 38,199 | 20,240 | 7,629 |
| `told` | yes | three fixed | yes | 101 | 110 | 42,404 | 23,128 | 8,331 |
| `both` | yes | three looked up | yes | 104 | 111 | 45,112 | 28,280 | 9,647 |
| `best` | yes | three looked up | yes, high effort | 104 | 112 | 66,541 | 28,318 | 13,549 |
| **`fast`** | yes | three looked up | **no** | **104** | 112 | **4,050** | 28,280 | 3,042 |
| `lora` | no | none | no | **109** | 115 | 4,160 | 9,182 | 1,153 |

"Loosely" is the grader's second count, which forgives extra columns, repeated rows and their order. Only the first count and the tokens written decide, as the plan says. All arms ran on the processor. The seconds are unfair to `best`, `both` and `fast`, because the runner reads each question's own examples one token at a time.

| The LoRA against | Won | Lost | Lead | A coin toss does as well |
| --- | ---: | ---: | ---: | ---: |
| `stock` | 23 | 6 | 17 | 0.1 in 100 |
| `few` | 16 | 4 | 12 | 0.6 in 100 |
| `told` | 12 | 4 | 8 | 4 in 100 |
| `both` | 11 | 6 | 5 | 17 in 100 |
| `best` | 11 | 6 | 5 | 17 in 100 |
| **`fast`** | 13 | 8 | **5** | **19 in 100** |

The coin toss treats the questions as independent. They share 19 databases, so luck does more than this column says.

**Why the rule says drop.** To go on for its skill, the LoRA had to be clearly ahead of every stock arm. To go on for its cost, it had to be clearly ahead of every cheap one. `fast` is cheap, and the LoRA leads it by 5, so it fails both.

**The LoRA still reads less.** `fast` reads 3 times as many tokens, about 149 more for each question. The plan lets written tokens decide, so this didn't count.

**The lead of 5 can be real or luck.** If it is real, showing it 8 times in 10 would take at least 660 new questions, and more if they share databases. The LoRA was also picked for its lead on these same questions in round 1, which flatters it.

## What else it shows

**Thinking gave no net gain with these examples.** `both` and `fast` have the same prompts, and only `both` thinks. Each is right on 7 questions where the other is wrong. That leaves room for a small gain or a small loss. The thoughts wrote 11 times the tokens, and 16 times at high effort, for the same 104.

**The prompt took stock from 92 to 104.** That is `stock` against `both`, which both think. Leaving out the thought then kept the 104 and cut what is written to a ninth of round 1's. `fast` wins 16 questions from `stock` and loses 4. We had not planned these comparisons. Looking up examples also needs the 6,929 training questions at hand.

## Checks
- The LoRA gave round 1's 128 answers again, word for word, so round 1's `stock` and `few` stand as planned.
- [The answer files](ANSWERS2.sha256) were hashed and pushed before any was marked, in commit ee0319acb. They ran with [the published files](PINS2.sha256) and were marked with [round 1's grader](GRADER.sha256). The author's own mark gives the same seven totals.
- [rule2.py](rule2.py) read the marks, unchanged since before the run. It checked every arm's effort, prompts, positions and weights against the plan.
- A reviewer from another model family read the first draft of this page. The columns for tokens read and seconds, and four weaker wordings, come from that review.

**Limits.** The LoRA leads `fast` on 4 of the 19 databases and trails on 3. If the databases are drawn again, it stays ahead 84 times in 100. Spider has been public since 2018, so every arm may have seen these questions. A LoRA that is told the form or shown examples was not tried.
