# Rewarding entire calls did not win an extra round of training

**The best whole-call update solved 24 of 64 validation requests, three fewer than continuing token training on the same data.** The best partial reward got 23. Both fall short of the [40 required](GROUP.md), before asking for five more than either control. Close this use of group rewards on the two small output programs. Neither proceeds to generation.

The [paired table](GROUP-TABLE.md) shows a useful difference between drawing a correct answer more often and making it the first choice. With the stage-dependent program the partial reward raised the expected number of exact samples in 64 independent draws from 13.96 to 19.87. The first choice rose from 18 to 23, tying the token update. With the static program whole-call credit raised that expected count from 15.64 to 19.34 while the greedy count stayed at 24. Those expectations use temperature one. They are not measured success counts.

## What ran

Each of two existing programs received three separate 64-step continuations, with a shared feature capture of 192 fitting and 64 validation requests. The group treatment computed expected standardized credit for four independent draws per request. It used no sampling, clipping of probability ratios or multiple updates from a single rollout. A separate exhaustive calculation over tiny trees agreed to within 5.34 × 10⁻¹⁶. These results concern this reward calculation on fixed final states, with the same grammar and optimizer budget as the token control.

Every feature and target batch matched its earlier digest. The six-thread CPU run used 791.47 s and peaked at 20,814,540 KiB. The checkpoint and original factual logits matched after the run. No active factual-retention score is inferred for any new packet. All reserves remained closed.

Reproduce the [table](GROUP-TABLE.md) with `python3 -B group_report.py group01`. [Worker events](receipts/group01.jsonl) and [hashes](GROUP-RESULT.sha256) cover the six produced programs. The recount checks scores and records. Independent regeneration would require the pinned model and private input.
