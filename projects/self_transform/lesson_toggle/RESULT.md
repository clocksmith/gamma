# Undo reversed all 17 selected answer changes

**Removing one saved demonstration brought back the plain answer in all 17 jobs selected for a known change. Reinstating it reproduced every changed answer, including nine wrong ones.** The other three jobs kept the same vote. A fresh process reproduced all 20 plain computations, the entire visible conversation at 11 boundaries and eight fixed probes.

[Selection and plan](PLAN.md) · [Interventions](evidence/report.json) · [Paired gaps and timing](evidence/timings.json) · [Reproduction](REPLAY.md)

## Why these requests

The [previous conversation](../lesson_rewind/RESULT.md) tested removing one of six examples. Every deletion moved the scores. None changed the answer. We wanted to see whether undo worked even when it mattered to the user.

In the [one-lesson comparison](../lesson_choice/RESULT.md#complete-answers-and-what-changed), the learned strategy changed 36 of 120 later votes relative to plain Inkling. The changes occurred in 17 jobs. We chose the earliest change in each job in the original request order. For the remaining three jobs we took the first request. The selection compared recorded model votes without using the correct answers. It was [fixed](FREEZE.sha256) at `5a165ecfb` before this run.

**This is a selected stress test.** It cannot estimate the frequency or average benefit of removing a lesson. The 17 affected jobs here each contribute one case. The original 120 requests remain the evidence for how well the strategy worked overall.

## When restoring a lesson restores a mistake

One CPU Inkling kept 20 active job files. At each turn we computed two job answers, replaced one job's list with an empty one, checked the affected job and its partner, then restored the exact revision and checked it again. We repeated this for the other member of the pair. Only the original replies entered the visible conversation. Explicit job selection and separate computations produced the two decisions.

| Effect of removing the lesson | Requests | What happened on restoration |
| --- | ---: | --- |
| A wrong answer became right | 9 | All nine mistakes returned |
| A right answer became wrong | 8 | All eight correct answers returned |
| The answer stayed the same | 3 | All three stayed the same |

Ten removals changed No to Yes and seven changed Yes to No. On `j35-02`, removing `j35-01` moved the Yes minus No score from -2.272 to +2.992, recovering Yes. On `j23-12`, removing `j23-07` moved it from +3.566 to -1.453 and lost the correct Yes. In both cases reinstating the example restored the original score exactly.

The [independent grader](independent.py) reconstructed the sample and counted ten correct answers with the lesson and eleven without. The corresponding pairs with both answers correct were zero and two out of ten. The plain pairs are assembled from individual removal trials. The visible reply always used both original job files.

## What matched

The [live trace](evidence/live/out/events.jsonl) includes 20 removals, 20 partner checks and 20 restorations. The original one-lesson and plain prompt hashes, token counts and answer gaps matched both earlier measurements. Each removal changed the normalized hidden states and vocabulary logits. The partner and reinstated computations matched their full initial records. Every intervention preserved the visible state and all 19 other files.

We locked the [ten visible replies](evidence/cold/answers.json), requests and [empty lists](evidence/cold/jobs.json) at `2aca81289` before starting a second copy of the same worker. It received no examples, reference key, stored tensors or expected states. Its [reconstruction](evidence/cold/out/events.jsonl) matched the input bytes, token IDs, normalized hidden states at all positions, final vocabulary logits and answer gaps. Array and input equality were checked by digest. The conversation grew from 31 to 545 tokens and ended at 2,691 bytes. The two memory checks and two unrelated questions were correct at both the beginning and end. Both processes cleared all active files and refused an unavailable job.

The 822 model tensors totaling 20,250,193,056 bytes matched before and after both processes and the [earlier run](../lesson_rewind/evidence/live/out/receipt.json). The changes were to demonstration files. The protocol rebuilds context from visible text. It makes no claim about undoing weight updates, restoring a KV cache, erasing archived information, preserving every ability or combining two specialties in one judgment.

## Costs

| Measurement | [Live worker](evidence/live/out/receipt.json) | [Fresh worker](evidence/cold/out/receipt.json) |
| --- | ---: | ---: |
| Calls | 99 | 39 |
| Input tokens | 13,188 | 7,152 |
| Model forward time, s | 574.18 | 313.64 |
| Of which visible conversation, s | 136.59 | 137.67 |
| Of which probes, s | 105.27 | 107.39 |
| Both model digest passes, s | 16.09 | 16.10 |
| Checkpoint verification, s | 50.36 | 50.25 |
| Total elapsed, s | 645.85 | 384.98 |
| Peak process memory, GB | 21.38 | 21.36 |

The 20 active files used 2,103 bytes with one example each and 60 bytes with empty lists. One temporary copy used at most 127 bytes. Building the full set took 1.15 ms and clearing it 0.69 ms. Deleting took a median 0.216 ms and restoring 0.300 ms, with the slowest restore at 7.59 ms. The complete set of 20 deletions took 4.30 ms and the restores took 13.39 ms.

The measured components of an intervention took a median **12.15 seconds** including both file changes and rendering, encoding, recomputing and hashing the affected, partner and restored prompts. Recomputing the restored prompt alone took a median 4.32 seconds. The [live](evidence/live/out/ledger.json) and [fresh](evidence/cold/out/ledger.json) workers together took 1,030.83 seconds including startup and overhead. Run `python3 -B ../lesson_rewind/timings.py` from this directory to check the totals.

This run reused the [original training](../lesson_choice/TEACHING.md#what-it-cost) and [transfer observations](../lesson_choice/RESULT.md#price-of-learning-and-serving). Collecting the 120 initial responses on the transfer jobs used 8,981 tokens and 386.22 seconds. The earlier comparison took 2,507.08 seconds across all transfer methods, with 418 distinct prompts. Those historical measurements enabled the selection. They are separate from the two workers above. No new helper, network inference, paid credit, GPU time or promotion reserve was used.
