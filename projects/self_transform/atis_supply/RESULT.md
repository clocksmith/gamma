# Can new combinations of familiar rules earn a gain on ATIS?

**2026-12-29. Hardly. By our two definitions, even a perfect model would end within three questions of our bar, and by a stricter one far below it, so we don't buy a model run for this. That is a decision on spending, not proof that new combinations never help.** Inkling didn't run.

ATIS holds real people's questions about flights, each with a reference query over one database. We ran [the first test that we had set on paper](../NOT_RUN.md#g3-choose-which-lessons-to-keep): count the questions whose conventions are all familiar but never met together, and see how many a cheap program already gets right. What it misses is the most that a model could add there. The bar is 5% of the answered questions.

| New combinations, by | All 481 answered, bar 25: missed of new | Only the 423 whose answer has rows, bar 22 |
| --- | ---: | ---: |
| [The plan's definition](atis_count.py) | 23 of 36 | 22 of 29 |
| [A second one, written without seeing the first](atis_atoms.py) | 22 of 32 | 21 of 27 |
| Either of the two | 24 of 38 | 23 of 31 |
| The second, read more strictly | 8 of 12 | 7 of 10 |

**The verdict is close, and it isn't the plan's own.** The [frozen plan](PLAN.md) says to go on, because its own cheap programs are weak: 240 and 126 of 463 right. An independent reviewer's [program](rival.py), frozen before it met these questions, got 340. What it misses bounds the gain over it. On all answered questions, no row of the table reaches the bar. With only the answers that have rows, the plan's definition reaches it exactly, the second misses it by one, and the two together pass it by one. To reach 22 on the plan's definition, a model must fix all 22 misses and lose nothing. Counting either definition, it could fix 22 of 23 without losses, or all 23 with one loss.

**The table is a recount, made after the first totals were known.** The first count stopped a query after 30 million steps, which left 23 of the 486 questions out. On the other 463, with a bar of 24, the program missed 22 of 34 and 21 of 32. The recount gave those queries 15 seconds. The plan's definition reads the first query given for a question, and the second reads all of them. Five still didn't finish, and none of them is a new combination. We also separated empty answers, because two empty results can match by luck.

**What this doesn't show.** That the set has no room left. The program still misses 123 of the 463 questions. Where all reference queries agree and return rows, it gets 183 of 280. Whether all the conventions fit in the prompt is open too: 45 solved examples show every recurring one, and we estimate 6,500 to 10,200 tokens for them against a window of 8,192.

**The references are imperfect.** For [133 of the 486 questions](disagree.py), the queries given for one question return different rows. We score against the first, as the source does. That is a convention, not proof that it is right.

## Data and how to repeat it

The source is [text2sql-data](https://github.com/jkkummerfeld/text2sql-data) (Finegan-Dollak and others, 2018). It lists no licence for ATIS, so no question, query or database is in this repository. The counts use the development questions. [split.py](split.py) sets the test questions aside, and we haven't looked at them.

1. Fetch `data/atis.json` and `data/atis-db.added-in-2020.sqlite` from there.
2. `python3 split.py atis.json TRAIN.json DEV.json`
3. `python3 atis_count.py TRAIN.json DEV.json DB` gives the plan's count, and `python3 rival.py TRAIN.json DEV.json DB` the program's.
4. `python3 full_empty.py atis_count.py atis_atoms.py rival.py TRAIN.json DEV.json DB 15` gives the table. [masks.py](masks.py) and [cross.py](cross.py) give the first count. `cross.py` also writes solved examples to `cover.json`: don't publish that file.

| File | SHA-256 |
| --- | --- |
| `atis.json` | `ce2d0bf341718061dc0e2ecc50d200b191121c762bb29c24b28749a2ebc9f4c7` |
| Training questions | `f81f7c5eec6adde8ad7c5d79ecc79b9589e80e26573eabe239d1b41a71f00e36` |
| Development questions | `fc61d41f6a31fc23aef9456fe3e8a56af54a4003a1ef29b2ef5db0bc8ee1cdd8` |
| Database | `6cf29523bf21199282faaba386ff4e571d61cae6d2d60f1cdd10a5f53437c141` |
