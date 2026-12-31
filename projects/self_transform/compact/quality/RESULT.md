North-star link: engineering beside the [goals](../../README.md#project-goals), not one of them. A smaller Inkling 2 Mini would make every goal's runs cheaper.
Headroom check: the original got 106 of these 128 questions right, so there was room to lose and some to win.

# Result: still open whether the smaller Inkling answers as well

**The 4-bit copy got 99 of 128 questions right in Chrome, and the original 106.** By [the rule](PLAN.md) fixed beforehand, 3 or fewer behind is as good, 10 or more is worse, and anything between is open. The copy is 7 behind, so the verdict is **open**. We can't say that it answers as well.

| | Original | 4-bit copy |
| --- | ---: | ---: |
| **Right of 128** | **106** | **99** |
| Sums, of 32 | 32 | 31 |
| Programs, of 32 | 31 | 32 |
| Facts, of 32 | 21 | 17 |
| Rules, of 32 | 22 | 19 |
| Only this one right | 10 | 3 |
| First half, second half | 55, 51 | 49, 50 |
| Time for all answers | 67.4 min | 42.3 min |
| Tokens written | 12,716 | 12,292 |
| Read from disk | 6,035 GB | 2,754 GB |
| Highest memory use | 10.67 GB | 10.64 GB |

**The loss is in facts and rules.** Sums and programs were near the ceiling for both, so they could hardly show one. Facts are notes, shifts and receipts to put in order. Rules are short texts with a set number of sentences, words or first letters.

**If the two were equally good,** a split as uneven as 10 to 3 would come up about 1 time in 11. So this isn't proof of a loss either. By [the plan's simulation](PLAN.md#the-rule), an open verdict is most common when the copy spoils 3 to 5 answers in 100.

**The copy was faster** on 126 of the 128 questions, and needed 37% less time in all. That isn't a clean measure of speed, because the two wrote different answers. [The speed test](../FAIR.md#what-happened) is the clean one: 25%.

## The test stopped once, and went on

**After 64 questions the rule said "worse",** with 58 right against 50, and the test stopped. Reading the answers, we found a fault in one check. Asked for sentences with given first letters, both versions wrote the letter as a label, as in "F: Bridges carry people across rivers." The check accepted that, and then counted the label as a word.

We repaired the check for both, which made it 55 against 49. We also closed four other gaps, among them that a sum's result must stand in the last line. Then we locked the checks and [wrote down how the test would go on](PLAN.md#added-after-the-first-64-questions), before any other question was asked.

**The final verdict doesn't depend on the repairs.** With the first checks all 128 questions stand at 110 against 101. That is 9 behind, and also open. But with them the test would have ended at 64, as "worse". The repairs changed the marks of six answers in all, four of the original's and two of the copy's.

One of those two is a matter of form. On `sums-29` the copy found the right number, 13, but put it first and its calculation after it. The question asks for the result in the last line.

## Checks

- [Every answer](made) is here, with the time and the bytes read. `node ask.mjs --read made/answers-1.jsonl made/answers-2.jsonl` marks them all again.
- The questions, checks and rule were pushed before the first answer (791a3aadc), and the repaired checks before the second half (918056023).
- A reviewer from another model family read the plan, the repair, both halves with all 256 answers, and this page. It found no wrong mark. Its corrections are in.
- The questions came in eight groups of 16. Each group went to one version and then to the other, which took turns to go first, on the same Mac, in the same Chrome, with the same limit on graphics memory. No answer was cut off. At most 0.0004 GB of the model came from the server instead of the disk.

## Limits

- 96 questions come from templates that a program filled in, and 32 ask for small programs that we chose. They are not a sample of what people ask.
- All answers were given without a thought. Thoughts are longer, and small errors could add up there.
- We knew the first half when we decided to go on.
- Other programs used about a third of one processor core on average while the test ran, and up to 5.6 cores for moments. That touches the times, not the marks.

## Next

**Which part costs the answers?** For an open verdict the plan names 128 more questions. Before that we look for the cause, because a copy without the costly part would need its own test anyway. The copy packs four parts more tightly: the experts of the last four layers, the attention matrices, the output head and the embedding. Attention is the first suspect, because [on the processor](../RESULT.md) it alone rewrote 41% of the queries. [which.py](which.py) asks the 64 fact and rule questions again with the parts switched one by one. These questions are known by now, so it can only point to a cause. A better copy would need new questions.
