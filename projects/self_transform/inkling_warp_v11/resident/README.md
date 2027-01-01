# Exact removal in a live Inkling stream

**One resident Inkling 2 Mini restored both quantized matrices after every cycle.** Against separately constructed references, the hashes of both sites matched on all 100 changes, including ten removals of A from ABC. A sentinel score after the final return matched its starting value. All three deployment methods gave the same answer on all 100 requests.

Their answers were often wrong. Each method got 40 of 80 development decisions right. Under the combined adapter, five of the ten questions the unedited model could answer were lost. Changing how we applied the adapter did nothing to repair those errors. These three adapters had already failed their [training criterion](../duel/TABLES.doc.jsonl). The result establishes deployment fidelity, with weak specialists.

## Did the merge pay for itself?

| Method | Factor bytes per specialist | Median switch | Worst switch | Charged total |
| --- | ---: | ---: | ---: | ---: |
| FP32 branch | 172,032 | 0.060 ms | 0.107 ms | 414.176 s |
| I801 branch | 43,104 | 0.317 ms | 2.222 ms | 414.198 s |
| I801 in place | 43,104 | 16.393 ms | 23.484 ms | 414.780 s |

All 300 calls traverse all 48 block applications. Each answers one question from two logits. Every method pays the same prefill workload. The merged path pays for full SHA-256 verification on each change. The branches do not write the base, so we measured their corresponding audits separately and excluded them from the charged totals. Fitting and loading the menu are separate costs. These are single-run measurements of the same interleaved CPU stream.

* **95/100** verified changes finished below 20 ms. None finished below 5 ms. The strict maximum failed. Median preflight was 3.96 ms, writing 0.70 ms and verification 11.69 ms. A faster checker could help meet a latency limit.
* Across the 100 requests the FP32 arm spent about 30 milliseconds in the extra factor multiplications, less than one hundredth of a percent of its total. Removing that work alone cannot produce a 5% end-to-end gain on this stream. The measured difference in total time was small, and the merged arm was faster on only four of ten blocks against either comparator.
* The two mutable arrays occupy 28,311,552 bytes, with 18,432 bytes of scales and a 1,179,648-byte shared multiplication tile. No duplicate weight buffer is kept for undo. The merged method still needs all three packets for switching. See the [full ledger](TABLES.doc.jsonl) for expansion costs and host memory.

## The starting representation matters

In a separate arithmetic replay, ordinary binary16 addition followed by subtraction left **2,615,064** different words after the first return. The count stayed the same on later returns. Rebuilding from a saved clean matrix matched all reference states at a cost of 28,311,552 backup bytes. This particular backup is avoidable in other algorithms, including [compressed inverse indices](../native/README.md).

Our integer return restores the starting Q16 row codes and scales only. It makes no assertion of recovering the original checkpoint bytes after quantization. This is a numerical and deployment comparison. There is no autonomy, blind accuracy gain or complex-function advantage in it.

[Prior design](PLAN.doc.jsonl) · [Schedule](schedule.json) · [Reproduction](REPLAY.doc.jsonl) · [Scorer](score_stream.py) · [Timings and hashes](receipts/trace.jsonl) · [Verdict](receipts/verdict.json)
