# Step 1 on two Doppler GPUs

[Protocol](STEP1.md) and [frozen files](FREEZE.sha256) for the open Reploid CI desk comparison. No adapter, optimizer, existing reserve, tool execution or service change is needed. This is an application simulation inside a real model session. The original chat remains on the device until the temporary desk prompt is appended. The worker takes host snapshots to compare independent continuations on one model.

## Rebuild

Start in this directory. With the provisioned Inkling 2 Mini tokenizer, Python tokenizers 0.22.2, Node 22, and the Doppler Git repository available locally, choose a new scratch directory. The rebuild exports the pinned Doppler tree and applies the recorded study instruments there. The original pipeline, recurrent schedule and all expert choices participate. The worker uses the partition implementation only to locate the requested rows. The 424-byte bank file is the ordinary placement map from the earlier chat test. It changes addresses only.

~~~sh
shasum -a 256 -c FREEZE.sha256
python3 -B judge.py
bash rebuild.sh "$DOPPLER" "$SCRATCH"
python3 -B fixture.py "$TOKENIZER" "$SCRATCH/inputs.json"
cp guard.mjs orin_start.py orin_headroom.py "$SCRATCH/"
~~~

Required digests are SHA-256.

| Artifact | Digest |
|---|---|
| Freeze list | `6c73a83e6e79b9dc6b852c3fd040db246a3dee40591861eb38dcd3c61578de47` |
| Open input | `e3e4d0d3692926fa70709617d5b6e0ed3759a81f1d7e54d49f06865c218e8e52` |
| Worker closure, 3,411 files | `024145a4b37c83ab270361545ce0208e81bbdb0d79b522f1d8327f0ca2e3c4d2` |
| RDRR manifest | `ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17` |
| Expert tensor stream | `28a1a13c77b11535812f1cc952ece5912b21858bc8d218121d6a86bd3b9a2673` |

## Device runs

On each reserved host use the generated worker folder, the open input, the launch guard and the existing WebGPU 0.4.0 and blake3-wasm modules. Do not transfer the judge. Set MODEL to the approved, already provisioned RDRR directory. Check the local hardware lease and service owners before running. The guard expects the study hosts' existing service checks and 13 GiB tracked GPU allocation ceiling. A peer PID is a read-only liveness check. Neither host receives permission to stop a provider. Use a fresh run label on each attempt.

* On AMD use Node 22.22.1. From the scratch directory run `flock -n .device node guard.mjs desk01 0312 "$PROVIDER_PID"`. It checks the device gate and claims the local GPU before the worker runs.
* On NVIDIA use Node 22.23.5 with LOADER and LIBS set to the installed compatible aarch64 dynamic loader and its library search path. Run `flock -n .device python3 -B orin_start.py desk02 2130 "$PROVIDER_PID" "$SPLIT_PID" "$SECOND_SPLIT_PID"` from the same layout. Jetson uses a disk-backed complement with verified original byte offsets. The OS can reclaim file pages. The Vulkan allocator may still require genuinely free pages. The launcher uses discard hints on the study's clean checkpoint reads during loading. For a host with little free memory, the optional `orin_headroom.py desk02 experts` and `orin_headroom.py desk02 pipeline` reproduce the bounded, transient private reservations during the respective loading phases. No kernel settings or global cache controls are changed.

The first NVIDIA attempt failed during allocation before any prompt. Its replacement keeps the worker, inputs and order identical. The extra loading steps are outside per-request times. Include setup separately. The event logs use epoch milliseconds, synchronized wall durations in milliseconds and sizes in bytes. AMD peer activity is cumulative DRM engine time in nanoseconds. NVIDIA activity is device load sampled per thousand. Compare arms within each peer and report overlap and replication separately.
