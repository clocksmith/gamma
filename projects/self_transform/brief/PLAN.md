North-star link: A prepared edit must beat the best plain Inkling mode on quality or cost. This run measures the cheapest plain way to shorten its thinking, so an edit is not credited with what one sentence can do.
Headroom check: On the [helper screen](../helper_screen/RESULT.md) thinking at 0.2 got 474 of 480, so only cost is left. It spent a mean of 147 thought tokens a request, 151 where the forced answer was wrong and 144 where it was already right.

# Can plain Inkling think less and stay right?

A development measurement on CPU. It supports no specialization claim: ordinary code answers every [item](../job_set/README.md).

| Arm | Level | Thought cap | Added to the request |
| --- | --- | ---: | --- |
| `full` | 0.2 | 400 | nothing |
| `ask` | 0.2 | 400 | `Think in under 30 words.` |
| `ask0` | 0 | 400 | `Think in under 30 words.` |
| `cap` | 0.2 | 64 | nothing; a thought still open at 64 tokens is closed and the answer forced |

The 240 [requests](evidence/requests.jsonl) are new: six for each of the 40 screen jobs, drawn with seed `brief1`. All arms use three passes, six threads, twelve lanes and one model load, in the order above. Prompts run to 136 tokens. The [worker](brief.py) reproduces the screen worker's prompt for `full` on all 240.

**Rule.** An arm replaces `full` as the bar for later edits if it loses at most five more answers than it repairs, and spends at most half the decode steps. Among arms that pass, the bar is the one with the fewest steps. If none passes, `full` stays the bar. Steps are compared because wall time depends on what else the machine is doing; both are reported.

Outputs are hashed and committed before [grading](grade.py). The builder drew the items and holds the key, so this is not a blind test.

Files are pinned in [FREEZE.sha256](FREEZE.sha256).
