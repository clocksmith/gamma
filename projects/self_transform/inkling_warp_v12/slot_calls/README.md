# Can a small change to Inkling learn to fill arguments?

A classifier with a code generator completed **38/128** development calls on 32 actions, below the frozen 64-call veto. It selected 101 actions correctly and recovered every ordered typed value on 49 requests. These are the best complete results from [twelve outside procedures](OUTSIDE.doc.jsonl). Repeating those fits and the first lexical control from the original feature cache reproduced every per-request score and output digest. No independent re-extraction of those features is implied.

This admits a comparison of six ordinary LoRA ranks on the same development set. It does not admit a complex fit. Rank 32 must gain **at least 20 calls** over rank four, beat the base, examples and every outside procedure, reach 80% fitting token accuracy and preserve every originally correct factual probe. No score from the 192 reserved items enters either test.

[Task and motivation](PLAN.doc.jsonl) · [Outside controls](FROZEN.doc.jsonl) · [Frozen rank test](RANK.doc.jsonl) · [Independent checks](audit_rank.py) · [Reproduction, isolation and limitations](REPLAY.doc.jsonl)

Run `bash verify.sh --outside` to check the first decision. These are development results on a derived subset of [MASSIVE 1.1](https://arxiv.org/abs/2204.08582), by FitzGerald and colleagues, Amazon.com Inc. or affiliates, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The split, call syntax and evaluation are specific to this study. No command is executed.

## Completed comparison

[All eight generation results](RANKS.doc.jsonl) failed to admit compact fitting. Rank 32 improved on rank four by nine calls against a required twenty and lost a factual probe. [The paired breakdown](../call_parts/TABLES.doc.jsonl) separates action, field and value errors. The 192 reserved requests remain unused. [The restart](INTERRUPTION.doc.jsonl) preserved the six final fits.
