North-star link: GOALS needs a useful adapter with a clear gain before a function can replace it. This tests the part of #4 where its first run showed one.
Headroom check: stock got 36 of 120 on these operations, 41 with wrapped objects opened. The adapter got 55. The same rates on 240 would give leads of 38 and 28, against the 24 needed.

# Does #4 clearly help on the operations it was trained for?

**Why a second test.** On [12 operations](../RESULT.md) the adapter led stock by 18 and needed 24. All of the gain was on the six operations like those on its card: reverse, count, pick, find, distinct and hyphens. This test was chosen after seeing that. It cannot undo the first result, and passing it supports a claim about these six operations only.

**Questions.** [make.py](make.py) draws 240 new ones: the six operations, the same four lengths, the same five kinds of text, two of each. Wording, lengths and answer format did not change. No question is repeated from the first draw. Some five-letter words return under another operation, because the list has only 26. The seed and key are private until both sets of answers are locked.

**Runs.** Stock and the adapter answer at once, with the worker and settings of the first run. Neither is graded until both are hashed and pushed.

**Rule.** The adapter qualifies for replacement on these six operations if it gets at least 24 more right than stock under the [frozen score](../grade.py), and at least 24 more under the [second score](../content.py), which opens wrapped objects. If it passes only the first, we report better formatting and stop. If it fails, #4 is dropped as a first target and the next adapter in the [ranking](../../ADAPTER_RANKING.md) takes its place.

**Added before any answer, 2026-12-20**, from a reviewing agent:

- Counting, finding and counting different characters gave 15 of the first run's 19 net gains. Those three are reported apart from reversing, picking and hyphens, under both scores. This does not change the rule.
- If the adapter misses, its operations are not divided again. [Adapter #7](../../ADAPTER_RANKING.md) is next.

**If it qualifies**, finding the updates that carry the skill starts at once on these questions. A replacement is then tested against the adapter on a third draw that repeats no question from the first two, with nearby abilities and exact undo. It must match or beat the adapter there. The report says which of the adapter's repairs survive.

**Limits.** This does not compare the adapter with thinking. Ordinary code answers every question.

Hashes: worker and questions in [FREEZE.sha256](FREEZE.sha256), key and seed in [PRIVATE.sha256](PRIVATE.sha256), scorers in [SCORERS.sha256](../SCORERS.sha256).
