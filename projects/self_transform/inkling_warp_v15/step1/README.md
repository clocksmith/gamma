# Step 1 on two Doppler GPUs

[Results](RESULT.doc.jsonl) · [Protocol](STEP1.doc.jsonl) · [Frozen files](FREEZE.sha256)

The open Reploid CI comparison uses two ordinary prompts. No adapter, optimizer, existing reserve, tool execution or service change is needed. This is an application simulation inside a real model session. The original chat remains on the device until the temporary desk prompt is appended. The worker takes host snapshots to compare independent continuations on one model.

## Rebuild

Start in this directory. With the provisioned Inkling 2 Mini tokenizer, Python tokenizers 0.22.2, Node 22, and the Doppler Git repository available locally, choose a new scratch directory. The rebuild exports the pinned Doppler tree and applies the recorded study instruments there. The original pipeline, recurrent schedule and all expert choices participate. The worker uses the partition implementation only to locate the requested rows. The 424-byte bank file is the ordinary placement map from the earlier chat test. It changes addresses only.

~~~sh
shasum -a 256 -c FREEZE.sha256
python3 -B judge.py
bash rebuild.sh "$DOPPLER" "$SCRATCH"
python3 -B repair.py "$SCRATCH/worker/doppler"
(cd "$SCRATCH/worker/doppler" && shasum -a 256 -c -s closure.sha256)
python3 -B fixture.py "$TOKENIZER" "$SCRATCH/inputs.json"
cmp receipts/inputs.json "$SCRATCH/inputs.json"
cp guard.mjs orin_start.py orin_headroom.py "$SCRATCH/"
~~~

Required digests are SHA-256.

| Artifact | Digest |
|---|---|
| Freeze list | `6c73a83e6e79b9dc6b852c3fd040db246a3dee40591861eb38dcd3c61578de47` |
| Open input | `e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52` |
| Initial worker, 3,411 files | `024145a4b37c83ab270361545ce0208e81bbdb0d79b522f1d8327f0ca2e3c4d2` |
| Worker with idle buffer cleanup | `3cb5b8acdb6a6043721cf08e6654c8e2f2bc7eb6910a51d5d456fb81a79f2164` |
| RDRR manifest | `ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17` |
| Expert tensor stream | `28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673` |

## Device runs

On each reserved host use the generated worker folder, the open input, the launch guard and the existing WebGPU 0.4.0 and blake3-wasm modules. Do not transfer the judge. Set MODEL to the approved, already provisioned RDRR directory. Check the local hardware lease and service owners before running. The guard expects the study hosts' existing service checks and 13 GiB tracked GPU allocation ceiling. A peer PID is a read-only liveness check. Neither host receives permission to stop a provider. Use a fresh run label on each attempt.

* On AMD use Node 22.22.1. From the scratch directory run `flock -n .device node guard.mjs desk02 0312 "$PROVIDER_PID"`. It checks the device gate and claims the local GPU before the worker runs.
* On NVIDIA use Node 22.23.5 with LOADER and LIBS set to the installed compatible aarch64 dynamic loader and its library search path. Run `flock -n .device python3 -B orin_start.py desk03 2 "$PROVIDER_PID" "$SPLIT_PID" "$SECOND_SPLIT_PID"` from the same layout. Launch one history at a time, in order 2, 1, 3, 0, using a fresh label each time. Each history includes both desks and both methods. Jetson uses a disk-backed complement with verified original byte offsets. The OS can reclaim file pages. The Vulkan allocator may still require genuinely free pages. The launcher uses discard hints on the study's clean checkpoint reads during loading. For a host with little free memory, the optional `orin_headroom.py desk03 experts` and `orin_headroom.py desk03 pipeline` reproduce the bounded, transient private reservations during the respective loading phases. No kernel settings or global cache controls are changed.

## Technical failures

The first attempts used the [original worker](study.mjs). Keep their [event logs](receipts/attempts/) out of the scores.

* **AMD 01** exhausted the tracked GPU buffer budget in the second desk. The next 40,603,648 bytes would have taken the live allocation above 13 GiB. The [repair](repair.py) releases idle scratch buffers only at reset, after outstanding GPU work completes. The original chat cache lives in separate snapshots. The 36 direct or cached calls logged before failure matched the replacement run on all selected-field logit hashes. No answer from the failed attempt was carried over.
* **NVIDIA 01** failed to allocate a Vulkan buffer before any prompt. The launcher frees clean checkpoint pages during loading. **NVIDIA 02** reached 512 history tokens before a deliberate cancellation to use the same cleanup on both peers. Both retries start from the beginning.

The input, schedule, model, routing, 13 GiB allocation ceiling and grading protocol stayed fixed. Loading steps are outside request times. Event logs use epoch milliseconds, synchronized wall durations in milliseconds and sizes in bytes. AMD peer activity is cumulative DRM engine time in nanoseconds. NVIDIA activity is device load per thousand. Compare arms within a peer. The different storage paths make absolute speeds across the two devices incomparable.
