North-star link: A local helper that reliably beats plain Inkling gives the resident loop verified answers to learn from and gives independence something to be measured against. A pass count that matched three passes would be a cheaper way to run Inkling 2.
Headroom check: On 24 practice items written by the builder, plain Inkling answered 10. Qwen3.6 35B A3B answered 17 (eight repairs, one loss) and Qwen3.8 27B answered 16 (seven repairs, one loss). At those rates a 240-item set would show a lead near six paired standard errors, twice the three required. Nothing is fitted here, so no in-sample count enters the decision. CPU only. No GPU, blind reserve or promotion.

# Does any local helper reliably beat plain Inkling on multi-way jobs?

This is the screen that [INTENT](../INTENT.md#anti-tunnel-vision-guardrails) requires before a consultation or specialization loop is built. It measures plain answers only. It tests no routing, adoption or learning.

The two earlier panels asked Yes or No questions. There the same helper led Inkling by 16 answers on one panel and trailed by 20 on the next. These jobs have five to eight possible answers and need at least three steps.

## Jobs

Two authors each write 20 jobs with 12 items under the [writing contract](CONTRACT.md). They work in separate sessions and see only that contract. Set A uses ids `a01` to `a20` and set B uses `b01` to `b20`. A [mechanical validator](validate.py) checks sizes, answer balance and the 128-token limit of the CPU reader.

A separate judge answers each set from the [judging contract](JUDGE.md) without the author's answers. Before any model reads a set, remove every item where the judge disagrees or answers `unclear`. Remove a job left with fewer than ten items. A set needs at least 200 items. If it falls short, a new author writes replacement jobs under the same contract.

The builder wrote 36 practice items to test the workers and set the difficulty. They are in no set. On the 12 easy ones Inkling answered 11, which is why the contract asks for three steps.

These are development jobs with separate roles on one machine. Their outcomes are visible afterwards, so they cannot serve as a later blind test.

## Arms

Every arm answers every request once and sees the same rule, options and item. The base is plain Inkling 2 Mini with all three passes and thinking effort 0, read on six CPU threads by the [pinned reader](../inkling_cpu_v1/cpu.py).

| Arm | What runs |
| --- | --- |
| `q36` | Qwen3.6 35B A3B Q4_0, direct answer |
| `q36t` | The same model after up to 400 thinking tokens |
| `q38` | Qwen3.8 27B Q4_0, direct answer |
| `q38t` | The same model after up to 400 thinking tokens |
| `inkling-1`, `inkling-2` | Inkling's six final layers applied after one or two passes |

Inkling's answer is the highest-scoring option at the next token, after forcing any token all options share. A helper's answer is greedy decoding restricted to the options by a grammar. A thought that has not closed within its budget is cut and the answer is forced. Helpers run on llama.cpp b13000 with no device. Thread counts differ between arms, so times are recorded as costs and support no speed ranking.

Thinking is tested only for helpers. The CPU reader recomputes the whole prompt for each token and stops at 128 tokens, so Inkling's own thinking effort and longer prompts need a different runtime. That is a gap in the comparison of Inkling 2 with other Inkling 2.

## Decision

Set A is the first set and set B the second. For each arm count repairs (arm right, base wrong) and losses (base right, arm wrong) on the same requests. One paired standard error is the square root of repairs plus losses.

An arm passes when it leads the base by at least three paired standard errors on set A and by at least one answer on set B. The [grader](score.py) applies this rule and reports the lead with any one job removed.

- If a helper passes, it becomes the consultation source for the next study, and that study must charge its measured time.
- If no helper passes, no local model on this machine is a reliable source of better answers on jobs like these. A paid helper would then need the owner's approval.
- A pass-count arm is expected to trail. It is reported because a tie would make fewer passes the cheaper default.

Direct arms and the Inkling arms are graded first. Thinking arms are graded when they finish. Each group's outputs are hashed before the answer key is joined.

## Order of locks

1. This plan, both contracts, the workers, validator and grader are committed before any job is written.
2. Both job sets, the judges' answers and the removals are committed before a worker reads a request.
3. Worker outputs are hashed and committed before grading.

## Costs to record

Authoring and judging time as reported by those sessions. For each arm: wall time per request, tokens, peak memory and thread count. No network inference or paid credit is used.
