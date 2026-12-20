# The character adapter misses again on its own operations

**On 240 new questions about the six operations from its card, adapter #4 got 100 right at once and stock got 82. That is 18 more, and the [rule](PLAN.md) needs 24 under each score. With wrapped objects opened, the lead is 7. So #4 is dropped as the first target.** Nothing is taken apart, and no replacement is fitted.

| | Stock | Adapter | Gained | Lost |
| --- | ---: | ---: | ---: | ---: |
| Frozen score | 82 of 240 | 100 of 240 | 27 | 9 |
| Second score, objects opened | 93 of 240 | 100 of 240 | 21 | 14 |
| Count, find, distinct (frozen) | 33 of 120 | 49 of 120 | 21 | 5 |
| Reverse, pick, hyphens (frozen) | 49 of 120 | 51 of 120 | 6 | 4 |
| Count, find, distinct (opened) | 43 of 120 | 49 of 120 | 16 | 10 |
| Reverse, pick, hyphens (opened) | 50 of 120 | 51 of 120 | 5 | 4 |

- **The gain is real but small.** 27 gained against 9 lost has a two-sided sign-test probability of 0.004. It is too small for the margin set before either run.
- **Most of it is one operation.** Counting different characters went from 0 to 10 of 40. Finding a character, which gave the most in the [first run](../RESULT.md), went 18 to 18. As agreed before grading, the operations are not divided again.
- **Format explains much of the rest.** Stock wrapped answers that the frozen grader does not open; the adapter did not. Opened, the lead falls from 18 to 7.

By length, frozen: 5 characters 33 to 39, 11 characters 20 to 28, 23 characters 21 to 21, 47 characters 8 to 12.

Both runs used the worker, settings and questions pinned in [FREEZE.sha256](FREEZE.sha256). Their answers were [hashed](evidence/OUTPUTS.sha256) and pushed in `a3d63cc82` before grading. The key was read only to grade. Tables: [frozen](evidence/grade-direct.json), [second score](evidence/content-direct.json), [the two groups](evidence/split.json).

**Two misses on #4.** Both runs agree: it helps a little, mostly by format and on one operation, and not enough to be worth replacing. The [next adapter](../../ADAPTER_RANKING.md), #7 on conflicting records, takes its place. Its stock baseline is queued on Jupiter.
