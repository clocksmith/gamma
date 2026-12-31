North-star link: [G4, replace one specialist](../../README.md#replace-one-specialist) needs a useful skill that no cheaper help gives stock Inkling. This tests two kinds of cheaper help on the shaders that Inkling gets wrong.
Headroom check: it comes from [the whole-shader test](../programs/PLAN.md), which is running. With fewer than 8 failed shaders there is too little to mend, and this doesn't run.

# A second attempt at a failed shader: say what failed, or try again side by side?

**Published before the whole-shader test has an answer.** That test asks stock Inkling once for each of 32 shaders. Here the shaders that fail one small test get up to two more attempts, in two ways that cost about the same.

| Way | What Inkling sees | Its two attempts |
| --- | --- | --- |
| `told` | its failed answer and the message about it | one after the other. The second comes only if the first fails too, and sees that failure |
| `branches` | the first prompt again, nothing about the failure | two at once in separate lanes. Each token is drawn, at temperature 0.7, so that they differ |

**Why two ways.** One idea is that several trains of thought, side by side on one set of weights, find what a single one misses. They need a check that picks one. But with a check at hand, the plain rival is to say what failed and let Inkling mend it. That needs no second lane. So branches have to beat it before anyone builds them.

**These are the simplest branches.** They differ only by the tokens drawn. Branches that split in the middle of a thought, or start from slightly changed inner states, come later, and only if this finds room for them.

## The one small test

[check.mjs](check.mjs) does what a developer with a single test could do. It compiles the shader and runs it on one case, the largest with at most 96 numbers. It picks the case from the task, not from any answer. The other cases, at least three for each task, stay unseen until the marking.

- **It doesn't compile:** the message is the compiler's first error and the line it points at.
- **It gives a wrong result:** the message holds the numbers in every buffer before the run, the first wrong number, and up to 16 of the numbers that should stand there. If a task has no case with at most 96 numbers, it leaves the buffers out.

The check passes all 40 good shaders of that test and catches 80 of its 120 known wrong ones. So it will miss some of Inkling's mistakes. A wrong shader that passes gets no second attempt, and we count these.

**What a way hands in** is its first attempt that passes the check, or else its second. It counts as mended only if it is right on all cases.

Thought and answer have the same limits in both ways: 3,000 and 1,000 tokens, at effort 0.2. The window is 8,192. The first attempt may think for over 5,000. A second one can't, because `told` also has to hold the failed answer and the message. So both ways stop at 3,000. The model, the notes, the solved example and the processor engine are the whole-shader test's.

## The rule

*n* is the number of failed shaders. "Enough" is at least 4 and at least a quarter of *n*.

| Result | Means | What follows |
| --- | --- | --- |
| *n* is below 8 | Not run | Nothing |
| neither way mends enough | **Neither** | A second attempt isn't the cheaper help. If the whole-shader test says "a skill to teach", a LoRA may be planned |
| `branches` mends enough and at least 3 more | **Branches** | A test of 2 and 4 branches on new tasks, against `told` and one longer thought at the same cost |
| `told` mends enough and at least 3 more | **The message** | Branches are dropped for tasks with a check like this |
| anything else | **No difference that shows** | The message stays the plain choice. Branches aren't built for this |

What luck does ([rule.py](rule.py) `--chance`), for 14 failed shaders. The first two columns say how often a single attempt mends one. Each way has two, some shaders are easier than others, and what is easy for one way is easy for the other.

| One attempt, told | One attempt, fresh | Branches | The message | No difference | Neither |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 10% | 10% | 9% | 9% | 26% | 56% |
| 20% | 20% | 14% | 14% | 66% | 7% |
| 30% | 30% | 14% | 14% | 71% | 0% |
| 20% | 40% | 65% | 1% | 34% | 0% |
| 20% | 50% | 82% | 0% | 18% | 0% |
| 50% | 20% | 0% | 82% | 18% | 0% |

So it finds a large difference and often misses a smaller one. Where both are equally good, it still names a winner up to 28 times in 100, branches in half of these. With 20 failed shaders that is 36. So "branches" leads only to a test on new tasks, and "the message" says only that nobody should build branches on this evidence.

**It claims nothing about the goals.** It uses questions that Inkling has already failed, and the plan's author will know which. It only says which test comes next.

## The order

1. The whole-shader test ends, its hashes are pushed, it is marked, and its own rule is applied.
2. check.mjs looks at the 32 answers. The hash of what it finds is pushed.
3. `fresh1`, `fresh2` and `told1` run in turns in one process ([again.py](again.py)). Their hashes are pushed.
4. check.mjs looks at them. The shaders that `told1` still gets wrong go to `told2`. Its hashes are pushed.
5. Only then are the four marked on all cases, and [rule.py](rule.py) decides. If the message mended nearly all, the branches could be skipped. We run them anyway, so that nobody sees a mark before the last answer.

A practice run does the same with the failed shaders of the whole-shader test's 8 practice tasks, to find mistakes in the code.

By our estimate steps 3 and 4 take four to six hours for 14 failed shaders. [SECOND.sha256](SECOND.sha256) names the worker and its script, which [second.sh](second.sh) checks before each step. The questions, notes and engine are pinned by [the first test](../programs/MADE.sha256).

## Limits

- The limit of 3,000 tokens may cost `branches` more than `told`, because a fresh start has more to think through. The result counts the thoughts that were cut in each way.
- `told` doesn't see its earlier thought, only its answer and the message. It decodes greedily, so its second attempt differs only through the new failure.
- One temperature is tried, which is our guess. The makers' files that we hold name none.
- `told` reads more: the failed answer and the message, on top of the first prompt. The result shows tokens read and written for each way.
- The case in the message may be the kind that shows a mistake best or worst. We pick it by size alone.
- One longer thought from the start, at high effort, isn't tried here. It would be a rival in the next test.
- A reviewer from another model family read the first draft. Whole numbers in full, every buffer in the message, the wider window, the rule for an empty second step, and the honest table of luck come from that review.
