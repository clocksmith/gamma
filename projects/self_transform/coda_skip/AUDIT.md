# Regime audit after two readout tests

**Stop routing variations on both development panels.** The [first primary method](../readouts/RESULT.md) tied confidence at 167/240. In the [second comparison](RESULT.md), Coda saved work without changing decisions, yet the policy scored 369/480 against 370 for a simple local rewrite. Keep the exact computation result separate from any claim that extra reads improve answers.

## Why another tuning pass would be misleading

- **Scale.** Training used 20 jobs. The first evaluation used 20 different jobs and the second another 20. The second count of 480 covers 240 distinct items asked two ways. The learner saw only 144 routing examples and 36 disagreements for learning adoption. These short, explicit rules leave live conversations, unfamiliar user corrections and organic requests untested.
- **Headroom.** Seven of the 120 selected replies could repair a mistake. A perfect gate on that list tops out at 375, three short of the required 378. The actual gate kept every repair and prevented three of nine losses. On all 480 requests Qwen offered 37 repairs and risked 57 losses. At the same per-batch cap perfect choices could reach 404. Finding useful calls before paying remains the problem.
- **Budget.** No per-skill byte cap restricted these policies. The shortcut retained up to 55.96 MB of early states, saving 142.27 seconds against the full policy. Even so, its serving components totaled 2,513.65 seconds against 1,524.10 for the local rewrite. More memory alone cannot supply a missing repair on a frozen list.
- **Rivals.** Confidence found the most local mistakes and introduced eight net losses under automatic adoption. Prioritizing a local No matched the rewrite on individual answers, using 120 calls and solving both phrasings on 21 fewer pairs. Qwen was faster here but less accurate alone. No adapter, task-specific program or full conversation comparison was run.

## Boundary for the next decision

Retain the observed five-call results, all skipped alternatives and the exact bounds as evidence. Never tune on either evaluation group. A new intervention study would need different work with independently adjudicated outcomes, enough useful and harmful alternatives on each kind of request, and a prospective comparison against inexpensive reformulations with verified meaning. Require the consultation list itself to have room to win before attributing a miss to adoption. Charge for checking any proposed equivalence.

For now prefer the simple local method where the complement relation is guaranteed. Do not adopt this learned router or spend a promotion reserve on it. [Reversibility](../lesson_rewind/RESULT.md), [lesson transfer](../lesson_choice/RESULT.md) and causal improvement in the learning rule remain separate questions. Rung 2 stands.
