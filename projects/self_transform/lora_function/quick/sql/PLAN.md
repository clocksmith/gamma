North-star link: [G4, replace one specialist](../../../README.md#replace-one-specialist) needs a LoRA whose skill stock Inkling lacks. This is the second skill of the [quick round](../../QUICK.md).
Headroom check: the author reports the LoRA about 10 points above stock at the same setting, and never tried examples or thinking. This round measures stock with three examples first, because that is the cheapest thing that could close the gap.

# Row 49: write a database query

**The task.** The prompt holds a database's tables and a question. The reply is one SQLite query. It is right if it returns the same rows as the key's query.

**The LoRA.** [inkling2-mini-spider-sql](https://huggingface.co/raunak2007/inkling2-mini-spider-sql/tree/bf48fe5c), branch `exec-feedback`, rank 32. The author finds it 2 points better than the version in our ranking, over three paired training runs. They compared the two on these same questions.

**The questions.** 128 of the 1,034 in the development part of [Spider](https://yale-lily.github.io/spider), in the order of a hash. No two have the same key query, because Spider asks most queries twice in other words. They cover 19 databases. The rebuilt prompts match the author's, all 1,034 of them.

| Arm | Thinking effort | Examples | Positions |
| --- | --- | --- | ---: |
| `stock` | none, as the author ran it | none | 3,200 |
| `few` | none | three from the training part | 3,782 |
| `lora` | none, as the author ran it | none | 3,200 |

An answer may take 1,024 tokens, as the author had, and a thought at least as many. Effort "none" asks the model not to think but does not stop it, so we report how many replies thought. Decoding is greedy. The examples are one plain query, one that joins and groups, and one with a query inside another. They are short, so that most prompts stay within the 1,024 tokens that 20 of the model's 24 blocks can see. One example was passed over because its published query is wrong.

**Each database's tables are read once in each arm** and [copied](../../shared.py) for its other questions, as a server with a prompt cache does. Every prompt keeps exactly the tokens it had. Before the round, one of the shortest and one of the longest prompts in each arm are read both ways and must give the same next tokens. The first reading counts in the arm's time.

**The rule,** against the better stock arm:

| The LoRA | Next |
| --- | --- |
| At least 12 more right, and a coin toss would do as well at most 1 time in 20 | Round 2, below |
| Otherwise, at least 6 more right | The owner decides |
| Anything else | Dropped |

These are the [quick round's](../../QUICK.md#the-round) numbers for 128 questions, without its row for a LoRA that is only cheaper. No arm here thinks at length, so a LoRA that merely ties a stock arm saves little.

**Round 2 comes before any blind test.** It asks the same questions of stock with thinking, with the three examples, and with examples looked up among the training questions, which the LoRA has also seen. A LoRA that stock with thinking beats at a similar cost is dropped there.

**The order:**

1. [run.sh](run.sh) with everything in [PINS.sha256](PINS.sha256).
2. The hashes of the three answer files are published before anyone marks them.
3. [grade.py](grade.py), then [quick_read.py](../../quick_read.py), both named in [GRADER.sha256](GRADER.sha256). Two more marks are reported beside it and decide nothing: the author's own, and a looser one that forgives extra columns, repeated rows and their order. The author's reads from the first "select" or "with", even inside a sentence, so words before a right query make it wrong. Ours reads on.
4. quick_read.py also prints "keep, for cost". Here the table above decides, by the lead alone.

**Limits.** Spider has been public since 2018, so the model may have seen these questions. That holds for every arm. Three key queries return no rows, so any query that returns none is right there. A final test needs new questions.

**Who did what.** One agent built the questions, the key and the grader. The author's mark in our grader equals the author's own code on 3,810 replies. Another wrote the runner. A third reviewed both before the run. The review changed the examples, which had been too long, the check before the round, the rule and the grader.

**Not published here:** the questions, examples and key, because Spider's licence (CC BY-SA 4.0) differs from this repository's. [build.py](build.py) makes them again, and the hashes say whether they are the same. Spider is by Yu et al., EMNLP 2018.

**Changed after two stops, before any question was asked (2026-12-23).** Each arm starts with two checks that read a prompt whole and in pieces, and both readings must agree. The first start stopped in the arm with examples, 0.48 apart, and the second in the LoRA's arm, 8.7 apart. The limit is 0.01.

- **Cause.** Each time, two experts scored within 0.000001 of each other for one word. Rounding picked a different one in each reading, and later words moved. With the same experts forced on both, the readings were 0.00008 and 0.0002 apart.
- **Change.** Both checks now force the experts of the whole reading on the pieces. They also fail if the pieces would have picked an expert that scores 0.001 or more behind, or a different one more than once in 1,000 picks, counted apart before and after the first single word.
- **Not changed.** The code that answers the questions, the questions, the arms and the rule. No answer had been written.

A reviewer from another model family read both changes before the last start. [The pins](PINS.sha256) differ from the first ones in `shared.py` and `quick.py` alone.

**The run, 2026-12-24.** All 128 questions in all three arms. [The hashes of the answer files](ANSWERS.sha256) were pushed before any answer was marked or read. One thing was already known from the runner's counts: stock wrote about 296 tokens a question, stock with examples 298, and the LoRA 33. So the rule's remark that no arm thinks at length was wrong, and a tie would save more than it says. The rule does not change for that. The cost is reported beside the score.
