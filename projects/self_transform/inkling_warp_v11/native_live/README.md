# Inkling returned the complete adapter after serving it

One resident Inkling 2 Mini ran all 48 block applications through 120 modified attention matrices. During each of two deployments the installed binary16 weights were the only numerical source for recovering both the starting weights and the published [rank-32 AntiLoop adapter](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/tree/a530cd43104fd80b6759d48cd582a4430c3810ee). A separately started reader recovered all **34,996,224 adapter bytes** and restored all **1,245,708,288 starting matrix bytes**. Every expected site digest matched. The final replay recovered both starting logit digests. The precision of the starting arrays was already reduced by conversion from BF16.

[Complete tables and timing](TABLES.doc.jsonl) · [Decision before deployment](PLAN.doc.jsonl) · [Verification](REPLAY.doc.jsonl) · [Machine verdict](observed/verdict.json)

## What the two encoders preserved

On 24 action histories and 16 factual questions, the 16-state quarter turns and a 64-state binary code matched the ordinary merge on all first choices, exact-action outcomes, unrestricted factual winners and binary factual decisions. The matched adapter missed every required immediate action. On the factual questions every method, including the base, got 15/16. The [separate Q16 run](../loop_decision/README.md) gave a similar result and identified the thinking token. The starting binary16 model got two action histories right, versus three on the earlier Q16 representation. The test measures agreement on these decisions, with no evidence of useful specialization.

The numerical answers did differ. The phase code changed 82,993,750 words from the half-precision merge. Its largest absolute difference in capped factual logits was 1.3936. Nine winning tokens differed later in the supplied command paths after a prior greedy mismatch. Binary changed 80,546,232 words, had maximum logit drift 0.9371 and seven later differences. Such later choices were evaluated on supplied prefixes. They were never generated. No actions were executed.

## What it cost

| Representation | Extra resident recovery bytes | Install, seconds | Undo and verification, seconds |
|---|---:|---:|---:|
| Ordinary merge with external adapter and correction | 34,996,654 | 65.502 | 101.073 |
| Binary, 64 states | 0 | 225.519 | 133.325 |
| Quarter turns, 16 states | 0 | 200.983 | 135.776 |

Both self-contained methods need a common format, shapes, implementation and 32 shared coefficient bytes per trellis. The three trial coefficient tables total 96 bytes. The extra resident count excludes this shared machinery. Temporary inputs include float views of a projection up to 28,311,552 bytes and the returned adapter on export. The sum of the parent and reader peaks reached 37.59 GiB, including the shared storage twice. The unmerged path used 69,992,448 factor bytes after expansion. The ordinary merge keeps the exact 430-byte correction in addition to the published adapter.

The switch cost is material. In the phase undo the reader spent 77.81 seconds checking the return before writing, 56.28 seconds writing and 0.08 seconds transferring the requested data between processes. The full run took 31 minutes on one six-thread CPU allocation. The methods ran once each in a fixed order. No throughput or speed superiority can be inferred. Binary also passed every fidelity requirement. The conditional claim that phase alone would enable this deployment failed.
