North-star link: [G1](../GOALS.md#g1-self-awareness) needs work that still leaves many wrong answers after a thought. Real changes to real code may be such work. G2 and G3 look for the same, each with conditions of its own.
Headroom check: this is the headroom check, on 12 requests. It can end the idea or earn a full screen. It can't show room.

# Plan: does Inkling get small, real code changes wrong after a thought?

**Stock Inkling gets 12 real changes to make, each with a thought. If 3 to 9 of its finished answers are wrong, a full screen is earned, on other items. Anything else ends this form of the idea, or gives no verdict if the limits cut too many.** Nothing has been asked yet.

**Why real changes.** [Four](../weak_spots/RESULT.md) [searches](../house_rules/RESULT.md) [for](../verse/RESULT.md) [such work](../error_signals/THOUGHT-SCREEN.md) used requests that settle everything their check looks at, and a thought is good at those. A commit message leaves things open, as people do.

## The items

- **Source:** small commits in the owner's other repositories. **Items, replies and marks are never committed here, and no repository is named. Only counts and hashes are published.**
- **A reviewer picks them** from a list in an order drawn beforehand, and sees no reply of Inkling's before the 12 are fixed. An item is usable if
  1. the change is one function that can be replaced as a whole,
  2. the message says what the commit's test asks for, and doesn't contain the change,
  3. that test fails with the old function and passes with the new one, on the same tree,
  4. file and message have at most 4,000 bytes together, and the new function at most 1,000, so that it fits the answer's limit, and
  5. neither holds `<|`, which starts Inkling's own marks.
- **The first 12 usable ones are asked.** If there are fewer than 12, nothing is asked.
- The author of this page has seen no item and no repository, only counts.

## The arm

One arm: the request alone, with a thought at effort 0.2, greedy, 12 side by side on Jupiter's processor. No solved example, no lookup, no retry. **That is enough to stop,** because work that Inkling does well without help is no ground. It isn't enough to show room, because help may mend the rest.

[template.py](template.py) writes the request: the whole file, the message, the name of the one function to change, and the form of the reply. The reply is the complete new function in one code block. The request says to keep what the function does now where the message leaves something open. Inkling isn't told that a hidden test decides.

| Limit | Tokens | Why |
| --- | ---: | --- |
| Prompt | 2,100 | 4,000 bytes of our own JavaScript and Python are about 1,550 to 1,620 tokens in the middle and up to 1,870 in 95 of 100 pieces. The request's own words take about 80. A longer prompt is refused before the model loads |
| Thought | 1,500 | At the limit the thought is closed by force and the answer opened |
| Answer | 500 | About 1,000 bytes of code |

## The rule

**Right** means that the commit's test passes with the reply's function in place of the old one. **Cut** means not right, and the thought or the answer hit its limit. **Finished wrong** is every other miss. [rule.py](rule.py) reads the marks and prints counts only.

| Of the 12 | What follows |
| --- | --- |
| More than 3 cut | **No verdict.** The limits decided, not the work |
| 0 to 2 finished wrong | **Stop:** too few |
| 3 to 9 finished wrong | **Go on:** a full screen is earned, on other items, with help and a larger model as rivals. Whether it is bought is decided apart |
| 10 to 12 finished wrong | **Stop:** too hard, or the messages say too little. This test can't tell which |

They are read in this order. After a stop nobody picks easier items from the same list.

**What luck does,** in 20,000 made-up draws a row ([every row](chance.txt)). All requests are taken as equally hard and independent.

| True share finished wrong | Goes on, nothing cut | Goes on, a tenth cut | Goes on, a quarter cut |
| ---: | ---: | ---: | ---: |
| a tenth | 11% | 11% | 9% |
| a fifth | 45% | 44% | 34% |
| a third | 82% | 80% | 58% |
| half | 96% | 94% | 63% |
| two thirds | 82% | 79% | 46% |
| four fifths | 44% | 41% | |
| nine tenths | 11% | 9% | |

So it stops work with a third wrong about 1 time in 5. If a quarter is cut, it ends without a verdict about 1 time in 3.

## Cost

By [measured prices](../NOT_RUN.md#g4-several-adapters-on-one-inkling-and-the-sql-lora-at-full-cost), 0.044 seconds for a token read and 0.131 for one written, with 12 at once. Three finished runs took 0.98 to 1.35 times what these prices give, so each range runs from 1 to 1.35.

| If each request reads and writes | Minutes for the 12 |
| --- | ---: |
| 1,800 and 890, as long as [shader repairs](../wgsl/prompts/RESULT.md) with a thought | 39 to 53 |
| 1,800 and 1,500 | 55 to 74 |
| 2,100 and 2,000, every limit reached | 71 to 96 |

**So it may run past the hour that [GOALS.md](../GOALS.md#execution-order) usually gives a screen.** Loading the model and its checks come on top. If the run is stopped, it is void, and no part of it is marked.

## Order

1. A reviewer reads this page, the template and the rule once.
2. The reviewer fixes the 12 items. Their hash and the hashes of the code are published.
3. `template.py ITEMS.jsonl QUESTIONS.jsonl`, then `change.py OUT QUESTIONS.jsonl --count`, which prints the prompts' sizes and loads no model.
4. `change.py OUT QUESTIONS.jsonl` runs once. [change.py](change.py) is [weak.py](../weak_spots/weak.py) with other limits.
5. The hash of the answers is published before any is marked.
6. The reviewer's swap test marks them, and `rule.py` applies the rule.

## Limits

- Twelve requests, one wording, one effort level, one greedy reply. Small changes only, so nothing here speaks for larger ones.
- **A wrong reply may be a fair reading of a short message.** The reviewer's check of the messages is the only guard against that.
- **Length and difficulty are mixed.** 20 of the 24 blocks see only the latest 1,024 tokens directly. A longer file has partly left that view when the answer starts, and a long thought pushes out the rest.
- The commit's test may miss a mistake, or refuse another good solution.
- The commits may have been written with the help of a model, and their style may suit another model.
- For G1 the commit's test must stay hidden from every score, because it finds the mistakes itself.
