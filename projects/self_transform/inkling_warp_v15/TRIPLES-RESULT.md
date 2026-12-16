# The smaller expert set loses correct answers after the first token

**Limiting the available experts to 64 per layer lost five complete answers for the ordinary model, six for the freshly fitted specialist and nine for the scheduled specialist.** The old 15 factual checks passed in every condition. They all ended before the change. Keep the [GPU transfer result](PARTITION-RESULT.md) specific to that workload. Do not make the restriction the general serving policy.

[Paired results](TRIPLES-TABLE.md) · [Questions](triples.inputs) · [Event record](receipts/triple01.jsonl) · [Frozen decision](TRIPLES.md)

## A concrete failure

Question known15 asks about the last letter of the English alphabet, seeing through a solid brick and borrowing a book. Every full program returned NO, NO, YES. With only half the bank available during the continuation, every program changed the second answer to YES. The initial score vectors and first emitted token were identical within each three-way comparison.

| Program | Full /48 | Half /48 | Won | Lost | Six outer experts /48 | Won | Lost |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ordinary | 33 | 31 | 3 | 5 | 30 | 0 | 3 |
| Fresh | 29 | 27 | 4 | 6 | 33 | 4 | 0 |
| Scheduled | 34 | 26 | 1 | 9 | 33 | 0 | 1 |

The six-expert option for the fresh program alone preserved every correct answer of its own full run and gained four. It still lost five of the ordinary model's successes and added five. Its tie at 33 hides that exchange. Even **without** expert restrictions, the fresh and scheduled programs lost six and two ordinary successes, respectively. A 15/15 retention result therefore supports only the specific 15 probes tested.

## Limits

The first 16 triples reuse the same 16 public questions. Another 32 ask new generated questions with evenly distributed answer patterns. No claim of independent population estimates. Each comparison uses the same prompt, requires exactly three answers in order and counts malformed responses as failures. The half-bank policy selects eight of 64 after the prompt. The six-expert policy retains the full bank, takes six in the outer layers and eight in the core. CPU code still computed eight expert outputs. This was a quality check only.

All nine conditions restored the original whole-model and factual logit hashes. Jupiter ran one checkpoint for 1,620.81 seconds on six CPU threads, peaking at 21,227,836 KiB. Recount with python3 -B triple_report.py triple01 and verify TRIPLES-RESULT.sha256. No reserved data were used.
