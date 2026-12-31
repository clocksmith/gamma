North-star link: [G4, replace one specialist](../../../README.md#replace-one-specialist) needs a LoRA whose skill stock Inkling lacks. This is the first skill of the [quick round](../../QUICK.md).
Headroom check: the author reports stock at 38 of 45 and 12 of 20 on the two sets used here, and the LoRA at 45 and 19. Whether stock with more thought and three examples still leaves room is what the round finds out.

# Row 14: decide a case under a written policy

**The task.** A policy lists rules in order, then a request lists its facts. The reply names the decision, the rule that decides, the facts it read and any fact that is missing. The most severe rule that fires wins.

**The LoRA.** [nodehome-inkling2-mini-policy-adjudicate](https://huggingface.co/RoosterCogburn77/nodehome-inkling2-mini-policy-adjudicate/tree/b1f0046f0c681ff3027b96452dfafb7300a8e0cf), rank 16 on five attention weights in all 24 blocks. Our loader takes it as it is.

**The questions.** 32 of the author's own held-out ones, from [policy-adjudicate-v1](https://huggingface.co/datasets/RoosterCogburn77/policy-adjudicate-v1/tree/378bf6ac000335121a015e2521f8d3f3a04e7965):

- 16 from the set with kinds of rule that training did not have;
- 8 pairs from the set where one changed fact flips the decision.

They are the first in file order that pass the check below.

**What we left out, and why.** [policy.py](policy.py) works out every answer from the words of the question. It matches the author's key on all 801 published cases, but only by following four habits that the question does not state:

| Habit of the key | What the question says | Answers it changes |
| --- | --- | ---: |
| A rule that cannot be checked counts only if it would deny or escalate | Any such rule counts | 17 |
| A rule with two conditions cannot be checked once either fact is missing | Nothing, though "x or y" is already met when x is | 6 |
| Missing facts are named only when they change the decision | `missing` lists the facts that a rule could not check | 107 |
| Of several rules that cannot be checked, the first is named | Nothing. The most severe would do as well | 7 |

A LoRA can learn a habit from its training data, and stock cannot know it. So every question here has the same answer whichever way all four are read. 157 of the 801 cases fail that, and part of the gain that the author reports may come from them. Our first two drafts of the 32 held such questions, six of them in the second. None had been asked. A second reviewer, with a solver of their own, found the second habit and pointed to the third and fourth.

**The settings.** Greedy.

| Arm | Effort | Examples | Positions |
| --- | --- | --- | ---: |
| Stock | low, as the author ran it | none | 3,072 |
| Strong stock | medium | 3, with the author's own worked thoughts | 4,722 |
| The LoRA | low | none | 3,072 |

An answer may take 256 tokens. A thought has at least 2,399 in every arm, and the author allowed 2,048 for thought and answer together. The examples are the first training case that is denied, the first approved and the first escalated for a missing fact. They show the way of thinking that the LoRA was trained on, so strong stock gets the best help that we can give it in a prompt.

**The mark.** A reply is right if its last line is its only answer line and matches the key exactly: decision, rule, facts and missing facts. We also report how often the decision alone is right. That count does not change the verdict.

**The order:**

1. A practice run of the whole path on two training questions. It is not graded.
2. The round: `quick.sh policy low medium 3072 256`. [PINS.sha256](PINS.sha256) names everything it reads.
3. The hashes of the three answer files are published before anyone grades.
4. `policy.py mark`, then [quick_read.py](../../quick_read.py) on each of the two sets of marks, both programs named in [GRADER.sha256](GRADER.sha256).

**Changed 2026-12-23, after the run began and before it had written any answer. There are now two marks.** A third reviewer, with a solver of their own, found one more thing that the question leaves open, and we had missed it. When a missing fact turns an approve into an escalate, the question asks for "the deciding rule" and the facts it read. It does not say whether that is the rule that could not be checked or the approve it overturned. The author's key names the unchecked rule and lists no facts. Four of the 32 are like that: `missing-7004`, `missing-7031`, `exception-7034` and `exception-7034t`. A LoRA that learned the habit could gain all four from it, and 6 more right is enough to be kept.

- **Exact:** the mark above, unchanged.
- **Open:** on those four, only the decision and the missing facts have to match. The other 28 are marked as before.

[quick_read.py](../../quick_read.py) reads each set. **The LoRA is kept only if both readings keep it,** and if one of them does so only for cost, that is the verdict. If the two verdicts differ in any other way, the round is a tie and goes to 64. Later rounds are marked both ways too. The questions, the key, the settings and quick_read.py are the same as before. One of the three examples shown to strong stock is such a case, so strong stock has seen the habit once.

**A limit we cannot remove.** The LoRA's card says it was trained on 1,800 cases. The dataset holds 600 of them. None of the 32 questions or their policies is among those 600, but we cannot check the other 1,200.

**If it ties,** the next round adds the next 16 of each set under the same rule. After that come the rest of both sets, then the author's third held-out set, up to 128. 141 published questions pass the check.
