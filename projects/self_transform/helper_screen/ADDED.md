# Arms added after the freeze

Added on 2026-12-18 before any output was graded. Inkling had answered 386 of the 480 requests when the first two arms were declared and 436 when the third was. No key had been joined to any output.

## Why

The [plan](PLAN.md) left out Inkling's own thinking because the pinned CPU reader stops at 128 tokens and cannot generate. That was the builder's mistake. [`inkling_warp_v12/turns/incremental.py`](../inkling_warp_v12/turns/incremental.py) already decodes with a cache on CPU inside a 1,024-token window.

Every study on this track has run Inkling with the system line `Thinking effort level: 0`. The model's chat template writes `0.9` when no level is given.

Level 0 does not forbid thinking. In an [earlier study](../inkling_warp_v12/turns/episode/base-scores.json) at that level, plain Inkling opened 15 of its 20 completed turns with a thinking segment. The base arm here forces the answer prefix, so Inkling never gets that choice.

## Arms

| Arm | System line | Thinking |
| --- | --- | --- |
| `inkling-t9` | `Thinking effort level: 0.9` | greedy, at most 400 tokens |
| `inkling-t2` | `Thinking effort level: 0.2` | greedy, at most 400 tokens |
| `inkling-t0` | `Thinking effort level: 0` | greedy, at most 400 tokens |

All use three passes, six CPU threads and the instruction text of the base arm.

The prompt ends at `<|message_model|>`. Inkling chooses its next token. If that token is `<|content_thinking|>`, the worker decodes until `<|end_message|>` or the 400-token limit and closes the message itself after a cut. Any other first token means no thinking for that request. The worker then appends `<|message_model|><|content_text|>Answer:` and reads the options as the base arm does.

The format was first read from the copy of the Inkling template shipped with llama.cpp. It was then checked against the official file pinned by [`generation.py`](../inkling_warp_v11/antiloop_generation/generation.py) (SHA-256 `53a9035f3255945704b5857657cfb00c1165090c0641c4f782a0cbf268cc16dc`): the effort line, the default of 0.9 and the thinking message are the same.

## Rules

- The decision rule, the two locked sets and the lock order are those of the plan. An added arm's outputs are hashed and committed before they are graded.
- The result reports these arms separately and says they were added after the freeze.
- The worker is checked on the practice items first. They decide nothing.
- `inkling-t0` against the base arm isolates permission to think. `inkling-t2` and `inkling-t9` against `inkling-t0` isolate the effort level.
- The order is `inkling-t9`, `inkling-t0`, `inkling-t2`. An arm that measured speed leaves no room for is dropped before any of its outputs exist.

## Added statistic

Items inside one job share a rule, so the plan's item-level error can overstate certainty. Two jobs swept 12 to 0 with 18 jobs tied give 4.90 item-level errors and 1.45 job-level errors.

The result therefore also gives each arm's lead in job-clustered standard errors: the net lead divided by the root of `n / (n - 1)` times the summed squared deviation of the `n` jobs' net leads from their mean.

The decision rule is unchanged. Where the two figures disagree about three errors, the result says so beside the decision.

## Added table

Declared on `2026-12-18` after the first group was graded and before any thinking output was graded.

The result will also list, for each of the 40 jobs, the correct answers out of 12 for the forced answer and for every thinking arm (`report.py evidence --jobs ARMS`). The table shows where thinking already reaches the ceiling and where the forced answer trails it. It serves as the [headroom check](../INTENT.md#anti-tunnel-vision-guardrails) for the next plan.

Twelve items cannot settle anything about one job. The table changes no decision here, and the forced-answer column was already derivable from the first group's grades.

## Pass counts with thinking, written after grading

Written on 2026-12-18 after both helper groups were graded, so it is exploratory and decides nothing under the plan.

The base arm read a forced answer after one, two and three passes of the middle blocks. Skipping the third pass lost 85 of its 230 correct answers. No arm has skipped a pass with thinking allowed. In the [owner's wording](../README.md#current-owner-priority-2026-12-18), skipping or reusing layers is a fold, and [the folding record](../FOLDING.md#what-predicting-a-representation-can-and-cannot-buy) lists this case as unmeasured.

[`passes.py`](passes.py) runs the thinking worker with the twelve middle blocks run a chosen number of times on every token. One pass makes 24 block calls a token, two make 36, three make 48 and four make 60. The question is whether thought tokens can stand in for a pass: a two-pass arm wins only if it reaches the three-pass arm's answers for fewer block calls in total, thought included.

- At three passes the loop must match the pinned reader before any other count runs. [`test_passes.py`](test_passes.py) checks the loop's order of calls without weights.
- It runs first on the 24 practice items, which decide nothing. A count that produces unusable thoughts there is dropped.
- A full run on the two locked sets would be a development comparison against `inkling-t9`. The sets have been graded, so it cannot support a claim on fresh work.

**Outcome, 2026-12-19.** On the 24 practice items, [one](evidence/practice/passes-1/calls.jsonl), [two](evidence/practice/passes-2/calls.jsonl) and [four](evidence/practice/passes-4/calls.jsonl) passes got 8, 9 and 8 right, against 24 for three. They closed 2, 1 and 1 of their 24 thoughts. All three counts are dropped under the rule above and none goes to the locked sets. This bounds changing the pass count on every token with unchanged weights. It does not test a fold whose weights were fitted to the new schedule.
