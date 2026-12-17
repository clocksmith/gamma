# Inkling with personal examples got 128 right. Qwen 35B got 116 with the same examples.

**On this 20-job development stream, saving the corrected examples let Inkling 2 Mini answer 12 more requests correctly than the larger local peer given the same information. Qwen answered faster.** Without examples, Qwen led by two requests. This is one comparison with a specific model and runtime on one machine. It cannot establish a general ranking, a novel adapter advantage or Rung 3.

[Plan](PLAN.md) · [Exact inputs](inputs.json) · [Practice record](larger-practice.zip) · [Full record](larger-160.zip) · [Per-job comparison](pairs.json) · [Inkling history](../CACHE.md)

## Same work and same feedback

Each request asks two questions. Both must match the independently authored answer. A user moved among 20 jobs, with 16 confirmed examples per job and eight subsequent requests scored per job. The original conversation is 3,000 Inkling tokens. We recovered the same text, requests, job descriptions and supplied answers for Qwen and rendered it in that model's chat syntax. Both use greedy decoding with the same two options and condition the second choice on the first. Each model gets the same 16 examples for its full-history comparison. No peer sees labels from the last eight requests.

| Method | First /160 | Second /160 | Both /160 | Median later request | All 160 later requests |
| --- | ---: | ---: | ---: | ---: | ---: |
| Inkling 2 Mini, plain | 124 | 130 | 101 | 2.753 s | 445.25 s |
| Qwen3.6 35B A3B Q4_0, plain | 125 | 135 | 103 | 0.479 s | 78.98 s |
| Qwen, all examples | 129 | 144 | 116 | 0.961 s | 155.46 s |
| Inkling, four retrieved examples | 133 | 144 | 120 | 8.347 s | 1,332.91 s |
| Inkling, saved examples | 136 | 151 | 128 | 2.200 s | 360.38 s |

Compared with Qwen given examples, Inkling with examples solved 23 that Qwen missed and missed 11 that Qwen solved. Both solved 105 and both missed 21. Inkling led on ten jobs, tied on four and trailed on six. Against plain Qwen, the same Inkling setup gained 40 and lost 15. [Per-job counts](pairs.json) keep every reversal visible. A different first answer can affect the second. Requests within a job share examples.

## What the clocks measure

The two runtimes ran separately on the same physical AMD GPU, alongside the unchanged Reploid service. The private Qwen process used llama.cpp b13000 on Vulkan, one slot, automatic context reuse, an 8,192-token limit, no sampling and the empty thought prefix. Each request included its own job header. Both Qwen methods shared the slot and alternated order. Both completed 160 of 160 requests with two valid answers. Neither showed a change of the service's GPU counters during a measured response.

* The Qwen file occupied 20,836,243,072 bytes. Peak observed resident graphics allocations for the process were 20,424,474,624 bytes. The combined two-arm trial took 261.63 seconds. Initial and final file verification took 9.56 and 10.57 seconds, setup 5.27 seconds, service of the two streams 236.03 seconds and shutdown 0.11 seconds. The model file hash matched after shutdown. The test did not verify conversation recovery for the Qwen process.
* Inkling ran on Doppler WebGPU with a 7,835,222,016-byte bank on the device, the same amount staged in host memory, and repeated transfers. The saved-example run peaked at 13,512,684,896 tracked device bytes, on top of separate host history and runtime costs. Its 20 final histories occupied 6,416,138,240 bytes. A peak counter from one runtime is not directly interchangeable with a driver counter from the other. Adding overlapping counters on this shared-memory device can double-count.
* Qwen got the same completed feedback, without repeating the first 320 user interactions. Inkling answered before seeing each correction, retained the confirmed example and verified recovery. Collecting those answers took 1,075.44 seconds on the saved path. The table compares later calls only. Full setup, service, verification and recovery costs differ. Do not claim a matched lifecycle win or infer a latency cause from model size.

The simpler technology behind the best physical Inkling score is ordinary saved examples. A product decision still needs the trained adapter controls, useful gains on fresh tasks and independent verification. No external deployment or existing blind evaluation was involved.

## Recount

Run from the parent directory with a fresh path for each extraction. The compact receipts contain the exact generated strings and monitor. [The independent tally](paired_jobs.py) parses all Qwen strings, reselects every Inkling answer from the two recorded scores, checks each demonstration identity and compares the two methods request by request.

```sh
python3 -B records.py open giant/larger-practice.zip check-practice
python3 -B giant/audit.py check-practice giant/inputs.json --practice --save practice-new.json
cmp practice-new.json check-practice/audit.json
python3 -B records.py open giant/larger-160.zip check-larger
python3 -B giant/audit.py check-larger giant/inputs.json --key "$TRUTH" --save larger-new.json
cmp larger-new.json check-larger/audit.json
python3 -B giant/paired_jobs.py "$TRUTH" larger-pairs.json
cmp larger-pairs.json giant/pairs.json
```

Use the [open key reconstruction](../rebuild_open.py). Hardware repetition additionally requires the pinned checkpoint, binary and dependencies in the private worker. Regrading an archive cannot substitute for an independent physical run.
