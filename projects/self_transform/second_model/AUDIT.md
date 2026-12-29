# Regime audit: finding and mending mistakes on Spider SQL

**Stop here with this regime: Spider SQL written at once, one local second model, and a fitted list of doubtful answers.** Two tests in a row missed: [G1's](../error_signals/RESULT.md) by one query against the 8 it needed, and [G2's](RESULT.md) 22 behind where it needed 30 ahead. No third run with new signals, another prompt or another list.

- **Scale.** 1,217 questions on 36 databases. In G1, redrawing the databases moved the lead between two lists by about 10 either way. A gain of a few queries can't be seen here.
- **Headroom, whom to ask.** With the assumed decider and 304 calls, the list of `words` leads to 985 right. A list of nothing but wrong answers would lead to about 1,050. Agreement with a second model won 8.5 of these 65. For the second model's planned price, `words` alone would do better still.
- **Headroom, whether to use the reply.** Among the 304 most doubtful, always taking Gemma's answer gives 948 and a perfect choice 959. Everywhere, the best simple way gives 959 and a perfect choice 1,005.
- **Rivals.** The plain larger model, which G1 didn't compare, beats Inkling by 68. A method that keeps Inkling in the middle has to make up for that first.
- **The key.** On 106 requests both models are marked wrong and return the same rows in the same order. Some of these may be mistakes of the key or questions with two readings. We haven't checked. If so, they are lost for every method.

## How much room do earlier tasks have?
We counted this on answers that exist already, without running a model. [The script](room.py) and [its output](evidence/room.txt) cover the yes-or-no and counting tasks. "Simple" is the best of: always one model, or the helper wherever Inkling is most in doubt, with the best number picked in hindsight. "Room" is what a perfect choice between the two answers would add.

| Task and helper | Requests | Simple | Perfect | Room |
| --- | ---: | ---: | ---: | ---: |
| Counting, Inkling directly, Qwen 35B directly | 480 | 233 | 293 | 12.5% |
| **The same, but Inkling thinks first** | 480 | 477 | 477 | **0.0%** |
| Counting, Inkling directly, Qwen 27B directly | 480 | 288 | 334 | 9.6% |
| **The same, but Inkling thinks first** | 480 | 477 | 479 | **0.4%** |
| [Yes or no](../readouts/RESULT.md), both directly | 240 | 179 | 204 | 10.4% |
| [Yes or no, second set](../coda_skip/RESULT.md), both directly | 480 | 370 | 405 | 7.3% |
| Spider SQL, both directly, Gemma | 1,217 | 959 | 1,005 | 3.8% |
| [Twenty jobs with local rules](../consultation/RESULT.md), Qwen 35B | 160 | 141 | 147 | 3.8% |

**Room of 5% or more, 60 in 1,217, shows only where Inkling had to answer without thinking.** Where its thoughts were measured, on the counting tasks, the room is gone. On the yes-or-no sets nobody has measured them. So no earlier task is ready for a G2 test.

## What a next G2 test needs, before anything is run
1. **Work where neither model is simply better.** Each must be right on many requests where the other is wrong. Count that first, on answers that exist already.
2. **Room for the choice itself.** The best simple rule and a perfect choice must lie at least twice as far apart as the lead that the test asks for. That is a rule of thumb for picking a task and changes no fixed rule. Count it with Inkling's own thought as one of the simple ways.
3. **A helper that costs clearly more than a thought of Inkling's own.** Otherwise thinking for itself, or asking always, is the rival to beat.

**What a thought is worth on SQL, added on 2026-12-25.** With looked-up examples there was no net gain: 104 of 128 right with it and 104 without, for 11 times the tokens written ([round 2 of the SQL skill](../lora_function/quick/sql/RESULT2.md)). Each way is right on 7 questions where the other is wrong, so a perfect choice between them could gain 5.5%. That is an upper limit, and part of it is luck.

**Published generative and repair records checked, added 2026-12-29.** We found no further paired outputs to count in the published studies listed here: `wgsl/`, `weak_spots/`, `house_rules/`, `verse/`, `odd_one_out/`, `brief/` and `lora_function/quick/sql/`. Counting headroom directly against stock Inkling's own thought and cheap local fallbacks:

- [WGSL logic repair (`wgsl/prompts`)](../wgsl/prompts/RESULT.md): stock with a free thought already solves 59 of 64 (92.2%), leaving **at most 5 of 64 (7.8%)** over a thought.
- [Whole WGSL compute shaders (`wgsl/programs`)](../wgsl/programs/RESULT.md) and [second try](../wgsl/second_try/RESULT.md): stock with a free thought solves 21 of 32 (7 broken, 4 cut, 0 finished compiling-wrong) and the better recorded fresh draw on the 11 small-test failures reaches 27 of 32 (5 misses: 4 non-compiling, 1 compiling-wrong), leaving **at most 1 of 32 over compiler routing with four or more calls, and at most 3 of 32 below that** (assuming a perfect helper, one fixed reply per request, whole answers taken or left, the same local retry cost, and a budget counted in calls).
- **Scope:** published records only; sealed reserves remain closed and untouched.
