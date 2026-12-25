# Regime audit: finding and mending mistakes on Spider SQL

**Stop here with this regime: Spider SQL written at once, one local second model, and a fitted list of doubtful answers.** Two tests in a row missed: [G1's](../error_signals/RESULT.md) by one query against the 8 it needed, and [G2's](RESULT.md) 22 behind where it needed 30 ahead. No third run with new signals, another prompt or another list.

- **Scale.** 1,217 questions on 36 databases. In G1, redrawing the databases moved the lead between two lists by about 10 either way. A gain of a few queries can't be seen here.
- **Headroom, whom to ask.** With the assumed decider and 304 calls, the list of `words` leads to 985 right. A list of nothing but wrong answers would lead to about 1,050. Agreement with a second model won 8.5 of these 65. For the second model's planned price, `words` alone would do better still.
- **Headroom, whether to use the reply.** Among the 304 most doubtful, always taking Gemma's answer gives 948 and a perfect choice 959. Everywhere, the best simple way gives 959 and a perfect choice 1,005.
- **Rivals.** The plain larger model, which G1 didn't compare, beats Inkling by 68. A method that keeps Inkling in the middle has to make up for that first.
- **The key.** On 106 requests both models are marked wrong and return the same rows in the same order. Some of these may be mistakes of the key or questions with two readings. We haven't checked. If so, they are lost for every method.

## What a next G2 test needs, before anything is run
1. **Work where neither model is simply better.** Each must be right on many requests where the other is wrong. Count that first, on answers that exist already.
2. **Room for the choice itself.** The best simple rule and a perfect choice must lie at least twice as far apart as the lead that the test asks for.
3. **A helper that costs clearly more than a thought of Inkling's own.** Otherwise thinking for itself, or asking always, is the rival to beat.

SQL round 2 of [G4](../lora_function/quick/sql/PLAN.md) is running. It shows what a thought of Inkling's own is worth on such questions, and point 3 needs that number.
