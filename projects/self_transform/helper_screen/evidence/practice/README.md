# Practice records

The builder wrote these 36 items to test the workers and set the difficulty. They are in neither job set and decide nothing.

| Items | Plain Inkling | `q36` | `q36t` | `q38` | `q38t` |
| --- | ---: | ---: | ---: | ---: | ---: |
| 12 easy (`out-*`) | 11 | 10 | 12 | 11 | not run |
| 24 harder (`hard-*`) | 10 | 17 | 24 | 16 | 24 |

With one and two passes Inkling answered 1 and 7 of the easy items and 7 and 6 of the harder ones. Keys are in `../../practice_key.json` and `../../practice_hard_key.json`. The builder corrected one key (`h4-05`) by hand before any helper ran.

## Inkling thinking worker

The [added](../../ADDED.doc.jsonl) worker ran the 24 harder items twice before any registered thinking arm started.

| Run | Right of 24 | Thoughts started | Thoughts closed unaided | Thinking tokens | Seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| `hard-inkling-plain`: level 0, thinking forbidden | 10 | 0 | 0 | 0 | 297.94 |
| `hard-inkling-t9`: level 0.9, at most 400 thinking tokens | 24 | 24 | 24 | 3,312 | 1,203.17 |

- With thinking forbidden the worker reproduced the base arm: the same 24 choices, and scores within 0.00002.
- At level 0 Inkling's own next token was the thinking token on all 24 items. The base arm's forced `Answer:` prefix removes that choice.
- The cached decoder matched the pinned reader within 0.00015 on six positions in two lanes, with the same greedy tokens.
- Thoughts ran from 71 to 222 tokens. No thought reached the limit.
