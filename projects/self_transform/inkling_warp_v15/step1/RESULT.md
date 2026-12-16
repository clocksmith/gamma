# The full CI policy retained both facts and handled more switches

**On the AMD peer, the full prompt got 107 of 128 calls right. The compressed prompt with four retrieved examples got 88.** Both recalled the requested suite and runner in all eight branches. The long prompt cost much more to activate. The [predeclared test](STEP1.md) also requires a lost recent fact, so these data do not justify fitting a specialist. The NVIDIA replication is pending.

## One chat, two policies, four settings

All requests used unmodified Inkling 2 Mini on Doppler WebGPU. Each of four 3,000-token histories varied just two facts. Starting from that history, each policy got the same 16 tickets as independent continuations. The test compares switching into either policy. It says nothing about combining them. Within each arm, 128 calls come from 16 ticket texts, not 128 independent conversations.

| AMD peer | Full policy | Compressed + retrieval |
|---|---:|---:|
| Extra policy and example tokens | 1,788–1,793 | 292–370 |
| Exact plan | 107/128 | 88/128 |
| Exact action | 109/128 | 92/128 |
| Required run correct in every field | 78/84 | 55/84 |
| Required ask | 5/20 | 9/20 |
| Required stop | 24/24 | 24/24 |
| Suite changed, both plans correct | 8/10 | 0/10 |
| Runner changed, both plans correct | 17/18 | 10/18 |
| Policy changed, both plans correct | 24/25 | 11/25 |

The last three rows count pairs in which flipping only the named input changes the correct output. Both arms were right on 79 calls, just the full prompt on 28, just the compact prompt on nine and neither on 12. Direct recall and applying the rule came apart. On a ticket missing its change ID, both arms chose run in all eight contexts. The required action was ask. This is a simulator, so no jobs ran.

## How long a reply took

| AMD median wall time | Full policy | Compressed + retrieval |
|---|---:|---:|
| Change policy through first action | 60.21 s | 12.61 s |
| Change policy through complete reply | 61.82 s | 13.63 s |
| First reply with snapshot and public turn repair | 63.91 s | 15.72 s |
| Additional digest check and repeat repair | 2.13 s | 2.11 s |
| Warm reply including cache restore | 3.25 s | 7.96 s |
| Warm reply, 95th percentile | 3.63 s | 9.84 s |

The common history took a median 94.93 s to build. The first two rows start with the chat available and exclude harness snapshots. Only six of eight full and four of eight short first replies were correct. Times include failures. They cannot establish time to a correct answer at matched quality.

All four fixed examples can stay cached with the full policy. The short policy retrieves and processes four examples on each request. In the recorded order, summing one setup and the first *k* warm requests per branch across the eight branches, the full policy first took less total time at *k* = 11. That calculation reuses a fixed prefix and excludes per-turn repairs. It does not simulate a growing conversation.

## Evidence and limits

[Inputs](receipts/inputs.json) · [AMD events](receipts/amd/run01/events.jsonl) · [Device monitor](receipts/amd/run01/monitor.jsonl) · [Rebuild and failed attempts](README.md)

Run `python3 -B run_checks.py amd` with Python 3.11 or newer, tokenizers and Node 22. The verifier checks hashes, event order, constrained choices and paired cases. All 16 cached repeats matched their direct logit hashes. All 16 public ticket and answer repairs matched an independent repeat. Restoring the original chat reproduced both original probe logits after every branch. The test did not ask those probes on the extended, repaired chat.

The beginning and ending expert reassemblies matched. Tracked GPU allocation peaked at 13,512,629,600 bytes. A colocated provider recorded GPU activity during two decision intervals. Treat times as exploratory. The contracts use a small controlled ticket language with deterministic rules. Ordinary code can implement those rules. The comparison cannot establish a competitive advantage for weight edits. No weights were trained or changed. All prior reserves stayed sealed.
