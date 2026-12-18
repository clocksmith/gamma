# Removing an earlier example preserved the conversation

**Inkling restored every tested job and left its partner unchanged in all 20 trials. A fresh process reproduced all 20 shortened prompts and all 11 conversation states exactly.** Removing one example moved every score gap, but none of the 20 Yes or No answers changed. This demonstrates recovery of internal state on these requests. To show that undo reverses an observed change in behavior, the [separate test](../lesson_toggle/PLAN.md) selects cases where a lesson changed the vote.

[Protocol](PLAN.md) · [Outcomes](evidence/report.json) · [Per-job changes and times](evidence/timings.json) · [Replay](REPLAY.md)

## What the second process received

One resident CPU Inkling answered ten turns, each involving two different specialties. Each job had six verified demonstrations. We removed one of the first five examples in each job, kept the later ones in order, checked the other job, then restored the original bytes and recomputed the answer. Each position was tested four times. Seven removals were corrections and 13 were confirmations. Only the full pair of answers entered the visible conversation.

The [plan and sources](FREEZE.sha256) were fixed at `d8f052a20`. We committed the [visible replies](evidence/live/out/visible.json) and [second input set](evidence/cold/INPUTS.sha256) at `f08753394` before the second model load. This process received the same questions, five examples per job and the ten visible replies. It rebuilt the conversation from text, without the removed examples, saved tensors or expected state digests.

| Comparison | Exact matches |
| --- | ---: |
| Five examples after deletion vs. fresh rebuild | 20/20 |
| Other active job vs. its original computation | 20/20 |
| Reinstated six examples vs. original computation | 20/20 |
| Conversation replay, including the opening | 11/11 |
| Fixed probes across processes | 8/8 |

We compared input bytes, token IDs, normalized hidden states at every position and final-position vocabulary logits by SHA-256, and compared token counts and Yes minus No scores exactly. The [live events](evidence/live/out/events.jsonl) also record the active and restored files, and the conversation before, during and after each intervention. The [replay events](evidence/cold/out/events.jsonl) came from a fresh instance of the same implementation. All 822 parameter tensors, totaling 20,250,193,056 bytes, gave the same combined digest before and after both runs. Both workers cleared the files and refused a subsequent call to a missing job.

All four probes were correct at both ends of the conversation. Two asked about the code word and folder color. Two asked about numbers and a triangle. The conversation grew from 31 to 493 tokens, ending at 2,604 bytes. We tested these specific checks of memory and unrelated knowledge.

## What changed

The median absolute movement in the answer gap was 1.205, ranging from 0.047 to 3.458. Every removal changed the hidden and vocabulary digests. Correctness stayed at 18/20 for both the six-example and five-example variants. Each got both answers right on eight of ten pairs. On these same teaching requests, plain Inkling got 16/20 and six complete pairs. Each example variant repaired three plain answers and spoiled one. These counts are descriptive. The [independent grader](independent.py) separately reconstructed the lesson positions and checked both processes.

## The cost of checking undo

**The median file restoration took 0.322 ms. The measured components of a complete intervention took a median 26.00 seconds.** That includes the file changes and three computations for the shortened prompt, its partner and the restored prompt. The component sum includes rendering, encoding, model work and state hashing. File audits, logging and other overhead remain in the worker totals. Recomputing the restored prompt alone took a median 8.89 seconds.

| Cost | [Live worker](evidence/live/out/receipt.json) | [Fresh worker](evidence/cold/out/receipt.json) |
| --- | ---: | ---: |
| Model calls | 99 | 39 |
| Input tokens | 21,756 | 8,946 |
| Model forward time, s | 938.25 | 386.45 |
| Of which conversation, s | 125.55 | 125.21 |
| Of which probes, s | 98.49 | 97.36 |
| Both parameter digest passes, s | 16.10 | 16.08 |
| Checkpoint verification, s | 50.02 | 50.29 |
| Total elapsed, s | 1,009.65 | 457.80 |
| Peak process memory, GB | 21.28 | 21.30 |

Across 20 files the full revision used 12,080 bytes and the rebuilt set used 10,091. A single rollback copy required at most 697 bytes. The full set took 1.34 ms to build and 0.79 ms to clear. Deletions took 4.81 ms in total and restorations 6.43 ms. The [live](evidence/live/out/ledger.json) and [fresh](evidence/cold/out/ledger.json) workers together took 1,467.46 seconds, including their builds and startup. Run `python3 -B timings.py` here to recompute the cost breakdown.

[Original feedback collection](../lesson_choice/TEACHING.md#what-it-cost) used 120 local decisions, 9,043 tokens and 390.87 seconds, shared with earlier studies. [Case writing and judging](../readouts/PRACTICE.md) were separate. No helper calls, paid credits or GPU work were used for this session test.

The jobs were explicitly selected. The two answers were computed on separate branches, with the visible transcript recomputed after each pair. No KV cache was restored. Removing a lesson from service leaves earlier visible replies and archived records intact. These checks do not establish a competitive advantage, general preservation of unrelated abilities or the ability to apply two rules inside one judgment. Rung 2 stands.
