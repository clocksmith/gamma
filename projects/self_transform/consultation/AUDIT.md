# Regime audit after two intervention pilots

**The learned policy called on four genuine local errors in six attempts. Qwen could fix none of those four.** Across the [20 open jobs](../local_selection/RESULT.md), Qwen could fix six of the 19 local errors and would spoil 31 correct answers if always accepted. Recognizing a local mistake and predicting that a particular helper can fix it are different skills.

## Was the call limit binding?

Each possible repair fell in a different batch. Even under the one-call limit, perfect foresight could raise the local score from 141 to 147 out of 160. The [learned policy](RESULT.md) skipped four of those batches. In the other two it picked a different local error. The table uses one-based group and turn numbers.

| Group | Turn | Request Qwen could fix | Did Inkling and rules agree? | Request selected |
| ---: | ---: | --- | --- | --- |
| 1 | 2 | j05-15 | Yes | j01-02 |
| 2 | 1 | j06-19 | No | None |
| 2 | 2 | j10-22 | Yes | None |
| 2 | 5 | j07-23 | No | j08-13 |
| 2 | 7 | j07-22 | Yes | None |
| 3 | 5 | j14-14 | No | None |

Three of the six fixes were also available by switching local decisions. The other three required help even if we could choose perfectly between the local options. These are hindsight counts. The strongest tested consultation policy only tied the local score and needed 32 simulated calls.

## What should change?

The pilots used all 16 examples per job. Neither imposed a binding byte cap on the learner. The second received just six verified replies, with no positive example of a repair. More space for those same observations would provide no new successes to learn from. The jobs also varied in difficulty and the last group offered no repairs. Fewer consultations there tell us little about independence.

Retire this routing design on these requests. Keep the margin fallback as the local comparison. For a fresh test, obtain verified outcomes for both local and assisted answers on a separate teaching sample, including requests the current router would skip. Charge for collecting that sample. Freeze the policy before evaluating unfamiliar jobs, compare against the same information and call budget, and measure the value of each saved lesson on later requests. Preserve a no-help arm throughout.

## Recount

From this directory, run the following offline checks. The [recount](audit.py) reconstructs batches from the original request order and joins each selected call to its local answer, recorded reply and grade. It never fits a policy.

```sh
shasum -a 256 -c -s INPUTS.sha256
shasum -a 256 -c -s RESULT.sha256
python3 -B audit.py
```
