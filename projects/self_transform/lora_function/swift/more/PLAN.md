North-star link: GOALS asks for a working adapter before a function replaces it. This asks whether Swift's shorter thinking is worth replacing, or whether one number does the same.
Headroom check: rank 4 took 19% fewer steps than stock on the [first 240 questions](../RESULT.md). Stock was right on 238, so only cost can improve. If a one-number setting matches rank 4 there is nothing to replace, and this stops.

# Does Swift save more thinking than one number can?

**Frozen 2026-12-20, before launch.** It runs on Jupiter after the [character](../../char/trained/PLAN.md) runs ahead of it in the queue.

**Written after the first Swift result, on new questions.** The first screen, its 75% limit and its verdict stay as recorded. This test has no percentage limit. The owner's coordinating agent relayed the request to go on with rank 4 and drop that limit.

| Arm | What changes | Runs |
| --- | --- | --- |
| stock | nothing, thinking level 0.2 | 240 questions |
| `r4` | [Swift rank 4](../ADAPTERS.sha256), 3.2 MB | the same 240 |
| `cap-C` | the thought is closed after C tokens | read from stock's thoughts |
| `push-B` | B is added to the score of the token that ends a thought | read from stock's thoughts |

**Why the rivals need no run of their own.** Until a cap or a push stops it, a thought is stock's own, token for token. [One stock thought](simple.py) therefore gives its length under every setting, and only the forced answer is read again. [A test](test_simple.py) shows this on a toy model. The worker also runs one cap and one push for real on the first 12 questions, and reads every stock thought again at its own full length. The run counts only if all 24 live thoughts, choices and step counts match, and all 240 full-length choices match stock's.

**Settings** come from [thought lengths on the old questions](tune.py), never from answers. [settings.json](settings.json) holds eight:

| Setting | Steps on the old 240 | Share of stock's 38,380 |
| --- | ---: | ---: |
| `cap-133`, matched to rank 4's 31,055 | 31,037 | 80.9% |
| `cap-160` | 34,103 | 88.9% |
| `cap-120` | 28,944 | 75.4% |
| `cap-100` | 25,132 | 65.5% |
| `cap-80` | 20,718 | 54.0% |
| `cap-60` | 15,960 | 41.6% |
| `push-19.95`, the largest push tuned | 37,173 | 96.9% |
| `push-19.0` | 37,619 | 98.0% |

No push up to 20 came close to rank 4's steps, so six of the eight are caps. The first cap and the first push are the two run live.

**Rule.** "Close" means at most five more answers lost than gained against stock, the accuracy limit of the first screen. The best simple setting is the close one with the fewest steps, or stock if none is close. It is picked with the answers in hand from eight settings, which favors the rivals. Rank 32 is not run: on the old questions it was right on everything rank 4 was, and on two more, in 129 fewer steps. So a pass here says nothing about rank 4 against other ranks, except in bytes. Rank 4 goes on only if all three hold:

- it is close to stock;
- it takes fewer steps than stock;
- it takes fewer steps than the best simple setting.

The shared limit can hide a trade: with 235 right for rank 4 and 234 for a shorter rival, both are close and the rival wins. So the result also lists the settings that no other beats on both right answers and steps, and the cheapest simple setting with at least as many right as rank 4. If that changes the picture, the result says so. The rule above still decides.

Each step gap must stay below zero in the middle 95% of 10,000 draws of the 40 question types.

**Whether the run counts** is checked by [valid.py](valid.py), apart from the verdict, before the verdict is read: both named settings 12 of 12 live, and all 240 questions read again once each with stock's choice. A reviewing agent found that [grade.py](grade.py) reports these checks without gating on them. valid.py was added on 2026-12-20, before any answer existed. The worker, grader and rule did not change.

**The push is read exactly, 2026-12-20, before any answer.** Two reviewing agents showed that the first version could disagree with a live push. It kept one rounded margin a choice, and a live run adds the push in float32 and breaks a tie by the lower token. One case stops live and goes on offline; the other the reverse. [simple.py](simple.py) now keeps the end token's score, the best other score and its token at each choice, and repeats the live comparison. [Tests](test_simple.py) cover both cases, and a push set exactly at the rounding edge, at every choice of 40 toy models. A push also reaches the choice that opens a thought. If it would skip a thought there for any question, it cannot be read from stock's thoughts. That setting is then dropped from the comparison and reported, and its live check is not needed. A push left in the comparison then has no live check of its own. The result names the settings that stayed and claims no live agreement for that push. If the decision on rank 4 turns on it, that push is run live before any stronger claim. The live push on the first 12 questions still checks all of this on the real model. Scores of a lane can still differ in their last bits when the batch around it changes, and that check is what covers it. The settings, questions and rule did not change. tune.py set the settings from lengths with the old rounded margin, which can differ by one choice at an edge.

**Costs, reported and not judged.** Stock and rank 4 take turns going first, batch by batch. Reading the adapter, installing it, running, and taking it out are [timed apart](more.py). Twelve questions also run one at a time. Memory is recorded at its peak and while the adapter is in. This installer holds a second dense copy of 96 matrices, 1,728 MiB, whatever the rank. With H seconds to switch and d seconds saved a question against the best simple setting, switching pays after more than H/d questions, or never if d is not above zero. The rivals' seconds are worked out from their steps and marked so.

**Asking for less** is kept as a reference and not run again. On the old 240, ["Think in under 30 words."](../../../brief/RESULT.md) got 236 right in 35,395 steps. Rank 4 got 233 in 31,055: one gained, four lost, 12% fewer steps.

**Undo.** After every batch each matrix must be the same object as before. At the end a hash over the bytes of all 96 must match the one taken at the start.

**If rank 4 goes on:** the [60 nearby questions](../../char/neighbors.py), at once and after a thought. Then remove and restore its matrices by type and by block range. A reversible function is fitted only if some part carries the saving alone, and it meets new questions, rank 4, a compressed adapter of equal size and the best simple setting.

**Limits.** Ordinary code answers every question, so this cannot show that the saving is useful. Stock is near the ceiling, so accuracy can show damage and not gain. These are new draws from the same 40 question makers, not questions by a separate author, so this is development evidence. The separately written set that the first plan promised is still owed before any claim about a replacement. The 240 [new questions](requests.jsonl) were drawn with [the job sampler](../../../job_set/sample.py), six a job, avoiding the old 240 and the screen set. Its seed was drawn at random after the code was pinned. The seed and key are private until the answers are hashed and pushed: [PRIVATE.sha256](PRIVATE.sha256). Code is pinned in [MORE.sha256](MORE.sha256), questions and settings in [DATA.sha256](DATA.sha256).
