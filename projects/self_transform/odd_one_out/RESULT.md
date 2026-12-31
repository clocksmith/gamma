North-star link: Odd-one-out is on the owner's shortlist for [G4](../README.md#replace-one-specialist), and unlike the rule jobs no short program answers it.
Headroom check: this was the headroom check. Guessing gets one in five.

# Result: odd-one-out leaves room in cost, not in quality

**With a short thought, stock Inkling finds the odd word in 219 of 236 puzzles. Answering at once, it finds 191.** By [the plan's reading](PLAN.md), fixed beforehand, that is **cost room**: a prepared edit could reach the thought's answers without the thought. There is no quality room, because the thought misses fewer than one in ten.

| | Set C, of 119 | Set D, of 117 | Tokens of thought for each puzzle |
| --- | ---: | ---: | ---: |
| At once | 97 | 94 | none |
| With a thought | 112 | 107 | 106 on average, 68 in the middle |
| Misses with a thought | 5.9% | 8.5% | |

In both arms the answer is the likeliest of the five words, as the plan's worker reads it.

**The thought repaired 28 answers and spoiled none.** On C its lead of 15 is 3.9 standard errors, where the plan asks for 3, and on D it leads again.

| Level | At once | With a thought |
| --- | ---: | ---: |
| Easy, of 80 | 77 | 77 |
| Medium, of 79 | 62 | 73 |
| Hard, of 77 | 52 | 69 |

Twelve thoughts were cut at the plan's limit of 400 tokens, and 9 of the 17 misses are among them. So a longer thought may get more.

## Checks

- [The hashes of the answers](ANSWERS.sha256) were pushed before any was graded, in commit 903882fbc. [read.py](read.py), which applies the plan's reading, was pushed before that, in 42cf277a0.
- The questions and keys are [the ones frozen on 2026-12-19](FREEZE.sha256). The worker is the helper screen's, with the same hashes, on Jupiter's processor.

## Limits

- Models of one family wrote and judged the puzzles. What is clear to them may not be clear to a person.
- The words of a category aren't scored, only the odd word.
- This is a development measurement. It has no rival and no LoRA.

## Next

[Do solved puzzles in the prompt replace the thought?](CHEAP.md) That is cheaper than training, so it comes first.
