# Ordinary rules helped when the model was unsure

**On the same 160 familiar requests, Inkling with all the examples got 128 right. A retrospective choice between that answer and written rules got as many as 141.** This diagnostic used the answers to compare cutoffs. Keep 128 as the original physical result. No cutoff here qualifies for an unseen claim, changes the [predeclared selector](PLAN.md) or selects a new version of the [correction reader](../REGIME.md).

For each of two questions, compare the absolute difference of Inkling's Yes and No scores with the indicated cutoff. Below it, use the [independently written rules](../RULES-RESULT.md). Otherwise keep Inkling's answer. The original first answer stays in the context for the second. Give credit only when both final decisions are right. No corrections on the 160 enter the original learner or rules.

| Absolute gap below | Votes sent to code / 320 | First / 160 | Second / 160 | Both / 160 |
| ---: | ---: | ---: | ---: | ---: |
| 0 | 0 | 136 | 151 | 128 |
| 0.25 | 8 | 139 | 151 | 131 |
| 0.5 | 17 | 139 | 152 | 132 |
| 1 | 27 | 145 | 151 | 137 |
| 1.5 | 40 | 149 | 152 | 141 |
| 2 | 55 | 152 | 149 | 141 |
| 3 | 78 | 154 | 147 | 141 |
| 4 | 107 | 152 | 145 | 138 |
| 5 | 136 | 149 | 143 | 133 |
| 20 | 320 | 138 | 128 | 110 |

At the first of three tied settings, rules got 30 of the 40 deferred decisions right. Inkling got 16. On the remaining 280, Inkling got 271 and rules got 236. The combination repaired 17 complete requests and broke four. Eleven jobs improved, eight tied and one declined. If each job instead gets the first best cutoff on the other 19 jobs, the combined score drops to 136/160. That check also used familiar data. It does not remove the bias from proposing this approach after seeing the results.

A chooser that knew the answers could select the right complete reply from these two sources in 149 cases. Mixing the individual choices could recover three more. The remaining eight require a source of information or reasoning beyond selecting between these predictions.

## Cost and limits

* The [original GPU run](../CACHE.md) took 1,639.94 s for preparation, 320 feedback turns, 160 later requests, 20 repeats, checks and release. Its peak stored snapshots occupied 7,003,406,336 bytes. Fallback still requires that model path.
* The [code ledger](../receipts/ordinary/timing.json) records 1,145.672 s for another agent to write and check 73,064 bytes of source for 20 tasks. The 57.28 s mean cannot certify a per-job bound. Retain this expense even for the 1.5 cutoff.
* Replaying rules and selection on all 160 stored score pairs in a [fresh Mac process](fallback-cost.json) took 38.28 ms after 2.62 ms of code setup. The two measurements are from different hosts. No live combined latency, user data, autonomous authoring, release or Rung 3 result is claimed.

## Reproduce from the parent directory

Use a new destination for each output. The score report is deterministic. Timings vary.

```sh
python3 -B rebuild_open.py /new/open
python3 -B consult/fallback.py receipts /new/open/truth.json /new/sweep.json
cmp /new/sweep.json consult/sweep.json
python3 -B consult/time_fallback.py . /new/open/stream.json /new/sweep.json /new/cost.json
```
