# Norm-capped helper row on nine fresh development problems

The learned input row added one verified solve over both output-only controls. The ordinary helper's short summary solved that same problem at lower cost. The frozen scorer returned `REVIEW_MIXED`. Park this installation recipe for solver use. There are zero cases on which to learn when it beats both cheaper alternatives. The predictor, free search and sealed evaluations stay gated. Rung 4 remains locked.

## Matched completions

Qwen3-4B-Instruct-2507 ran once on Jupiter's Radeon 8060S with bf16 and greedy decoding. Each arm received the same three problems per family, a forced call with identical operands, and 240 seconds per family for preparation and completion through verification. All 36 continuations reached the verifier inside the deadline. The source, checkpoint files, cases, cap rule, and decisions were frozen on Gamma main at `cdfb45294` before the run. [Protocol](../../FRESH_CAPPED_DEV.doc.jsonl) · [Freeze](../../fresh_capped_freeze.json)

| Arm | Apportionment | Musical triads | Tile symmetries | Verified solves | Total charged time |
| --- | ---: | ---: | ---: | ---: | ---: |
| Named helper with short summary | 0/3 | 0/3 | 1/3 | 1/9 | 53.77 s |
| Independently fitted output row | 0/3 | 0/3 | 0/3 | 0/9 | 177.20 s |
| Fitted output and capped input row | 0/3 | 0/3 | 1/3 | 1/9 | 367.94 s |
| Same fitted output with input update disabled | 0/3 | 0/3 | 0/3 | 0/9 | 304.61 s |

Totals include cold model and adapter setup charged equally per family, summary construction or teacher generation and fitting, prefill, generation, and verification. Both readouts of the joint fit pay its full cost independently. The named summaries were constructed from the shared helper manual and took 38–46 tokens. The measured run used 6.84 times as much charged time for the joint arm as for the summary. Those numbers apply to one greedy continuation per problem. [Raw measurements](raw.json)

## What the learned row changed

On `fresh_shared_symmetries`, all four solutions had to intersect the bitmasks returned for a sequence of tile pairs and output the indices of the surviving bits. The two output-only arms returned the mask inside a list. On the first case they returned `[16]` where the verifier expected `[4]`. With the learned input row active, the model emitted the loop that turns set bits into indices. The ordinary helper with its 38-token summary generated the same conversion. Both solutions executed the helper 11 times and passed all six cases. The independent scorer replayed both successes on a second machine.

The joint and copied-output branches had identical output rows, prefix tokens and pre-call logits on all nine problems. Their post-call logits differed on all nine. Each joint fit completed 45 capped optimizer steps. The final input-update norms and their caps agreed to six decimals, at 1.109229, 1.088876 and 1.029568 for the three families in table order. The exclusive GPU watchdog recorded 823 polls and zero intrusions. [Per-problem scores and paired comparisons](score.json)

One of nine distinct problems was solved by any arm. This run establishes one causal change to a verified continuation on this checkpoint. The development data provide little resolution for general solve-rate differences. Keep all nine problems on the spent ledger.

## Offline replay

From the paired-switch-v1 directory, run the independent checker and compare its output to the scored receipt. This uses the frozen fixtures and archived candidate text and requires no model or GPU.

```sh
python3 -B fresh_capped_score.py --freeze fresh_capped_freeze.json \
  --receipt runs/fresh_capped_dev_20261128/raw.json --output /tmp/bits-capped-replay.json
diff -u runs/fresh_capped_dev_20261128/score.json /tmp/bits-capped-replay.json
```

The freeze manifest SHA-256 was `4146912f074e59aeb3aae1183eed87c76df2de43b8bc92ef54ff86d082dad8b5`. The paired-switch suite passed 46 tests on the frozen source. Gamma's algorithm-solver requirement and lane suite passed 15 tests.
