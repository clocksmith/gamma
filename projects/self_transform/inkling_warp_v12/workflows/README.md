# Only the counting policy qualified

On the [frozen development screen](PLAN.doc.jsonl), Inkling learned to generate the appropriate complete-input rule in **8/8** new Cedar descriptions. It succeeded on **3/8** Vale descriptions. The Vale rule must decide what to do if one measurement is missing. Both rank-four adapters trained end to end on the same three attention sites. Neither received a solved joint example. These were ordinary resident LoRA teachers. The [compact comparison](../policy_edits/PLAN.doc.jsonl) may proceed on Cedar alone.

| Method | Cedar | Vale | Joint |
|---|---:|---:|---:|
| Original checkpoint plus common syntax example | 1/8 | 0/8 | 0/16 |
| Add full rules | 3/8 | 0/8 | 0/16 |
| Add four examples per active rulebook | 8/8 | 8/8 | 14/16 |
| Solo adapters or sum of the two | 8/8 | 3/8 | 1/16 |
| Nearest training report with templates | 3/8 | 4/8 | 11/16 |
| Domain terms with templates, development cases visible | 8/8 | 8/8 | 15/16 |

The [full table](TABLES.doc.jsonl) gives evaluation costs and the weaker controls. The two adapter orders produced identical answers on all sixteen combined requests. A fixed branch combining their separate generations reached 3/16 at the cost of both calls. The joint sum usually gave the same policy for every request, adding the counts in 15/16 programs and copying the available observation in 15/16. All sixteen were legal programs. A syntax repair left those scores unchanged.

## What did the token score conceal?

Vale's adapter predicted 799 of 808 training tokens under teacher forcing. On development descriptions it handled every instance of two readings and every instance of no readings. All five failed functions erred on **exactly one missing input**. Six of eight selected review and none suppressed release. This motivates a [separate test](../decisions/PLAN.doc.jsonl) of how much of training loss measures the choice between policies. The original enrollment result is final.

All four resident configurations preserved the 15/16 factual score with no new error. The prompt control paid 10,064 prompt tokens across the 16 joint requests, representing 1,664 distinct prefix nodes within batches, versus 1,952 tokens and 650 nodes with the summed adapters. It still wins decisively on joint accuracy. Each fit received 16 different requests, the examples arm four per skill, and the term list had development exposure. These comparisons establish difficulty and plausible competitors only.

## Reproduce

Use the [fit contract](FIT.doc.jsonl), [frozen inputs](policies.json), [partition rules](PARTITIONS.doc.jsonl), and [run script](start.sh) with the [generation environment](../generation/REPLAY.doc.jsonl). Use `bash verify.sh` here for the record audit, including an independent finite-domain evaluator, output signatures, adapter digests, request counts and full model return. No emitted program is run on the host. Only bounded parsed arithmetic trees are evaluated. Raw token IDs stay with the inference host. All cases are development records.
