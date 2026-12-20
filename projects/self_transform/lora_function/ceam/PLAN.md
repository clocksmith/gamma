North-star link: GOALS needs an adapter with a real, separate ability before any function can replace it. This checks whether adapter 7 has one, and on which passes it works.
Headroom check: room exists if thinking misses at least 8 of 40, or if answering at once gets at least 8 fewer than thinking. Otherwise this adapter is dropped.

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

**Long ledgers.** The result is called a searching skill only if the adapter also leads stock by at least 4 of 12 on the padded set. Otherwise it is reported for short ledgers alone.

**Passes.** The author found that the second pass matters most. If the adapter qualifies, it runs with the second pass off (`101`) and with the third pass off (`110`). [The switch](../char/switch.py) must first match the ordinary installation exactly with every pass on, match the outer blocks alone with every pass off, and give the same answers read whole or token by token for each mixed setting. An edit that is on for some passes only is a change to how the model runs, not a plain weight change, and is charged as one.

**Limits.** Ordinary code answers every question. Our prompts state which records count and the author's do not, so scores are not comparable with the published ones. The longest prompt is 2,900 tokens, because our reader is checked to 3,072 positions. Four cases in a family are too few for a percentage, so families are reported as counts. Thinking runs only at level 0.2.
