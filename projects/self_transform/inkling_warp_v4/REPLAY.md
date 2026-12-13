# Verification

From this directory run `bash verify.sh` with Node 22 and Python 3.10+
in a Gamma checkout containing the adjacent v3 folder. It checks receipt
hashes, reconstructs the packets from fitting inputs, runs corruption
controls, regenerates the independently authored cases in a temporary
folder and checks every scored decision. Rebuild generated runners in a
disposable copy using build.py, gen.py and decision.py. The first derives
the profiler from the pinned v3 runner. The second emits the encoder kernels
and development and blind harnesses. The last emits the classifier test.
The support factors in profile1.jsonl.22 and .23 are for offline compilation
only. Neither file is an input to the blind runner. Their hashes match
the completed second profile. The first attempt was interrupted by service
activity before undo.

## Device reproduction

Use the [isolated v3 runtime](../inkling_warp_v3/REPLAY.md) with existing
local assets, a reserved idle GPU, MODEL and WATCH_GPU_PID. Keep model
weights, server files and all dependencies outside the result set. Use
a clean working directory for each hardware run. Stage only files named
in each SHA-256 manifest plus that manifest and any launcher it needs.
The pinned software reads only local data. No API calls or downloads.
Run the appropriate command from the runtime root, without the answer keys.

```sh
bash run.sh profile profile.jsonl
bash smoke.sh smoke smoke.jsonl
bash run.sh dev dev.jsonl
bash run.sh blind blind1.jsonl
bash run-decision.sh decision decision1.jsonl
```

The smoke command writes JSON to stdout. The model runners log to their
last argument. The live guard stops on provider activity. For the blind
and decision runners only, retain any interrupted prefix, set PREV to
the concatenated earlier attempts, and give each attempt a fresh filename.
Compare the replayed hashes and responses to the receipts. Timing and RSS
are observations. The hardware logs do not instrument peak GPU allocation,
separate decode from prefill, or measure the off-model CPU formatter.
Peak RSS covers the whole Node process. Do not add RSS to unified GPU
memory counters.

## Isolation and accounting

The independently authored generator and answers and the independently
written scorer were committed by digest in SEAL.md before the method
received fresh prompts. The test used a single frozen program and
predictions were locked before the scorer received the key. The original
generator was run by a separate agent. Shared-account isolation is
procedural. All synthetic records and their answer keys are now public
to this study. Never reuse these records as a new confirmation.

The fitting direction uses four archived strict examples at the first
answer token. It inherits the choice of sites and contrast from the earlier
exploration. Execution uses 448 bytes for two sets of 112 signed indices
with magnitudes, 36 header bytes including sites, gains, token IDs and
a model fingerprint, and a 16-byte checksum. The decoder reads two existing
readout rows, final gain, convolutions and the pinned runtime. It uses no
learned external dictionary. The active-state digest is audit metadata.
Each move allocates 43,008 device bytes of temporary factors across both
sites, the mutable codes cost 28,311,552 bytes above the serving views,
scales 18,432 bytes, capture scratch 73,728 bytes and command/status
buffers 24 bytes. Readback stages up to 14,155,776 bytes at a time plus
host copies. The development movement diagnostic retains edited codes
temporarily to compare distances across operators. No such comparison
or saved matrix is used for blind reversal. The blind runner records the
input packets' active SHA-256 in addition to the embedded packet digest.

The shared implementation sources compact.mjs, compact.wgsl, gpu.mjs and
device.js occupy 7,401 bytes before compression. That is a source count,
not a complete runtime size. The generated blind.mjs also includes model
access, controls and scoring-session helpers. The runtime, decoder code,
checkpoint and driver must already be available. Packet-only timings
exclude historical development, example collection, inference for fitting
and model load.

For the decision diagnostic also copy run-decision.sh, run.sh and the
files listed in decision.sha256. Recreate the prompts using make_cases.py
and the runner using decision.py. The first generated candidate at
947aa4a12 had a duplicate JS binding and failed static parsing. The
pre-dispatch fix and new manifest are pinned at 52cfd2a5f. There was one
complete decision run. The decision runner reads no blind inputs.
Its stage-specific compile time includes all four support evaluations.

The recorded blind start and finish span one uninterrupted run. The
complete profile is profile2.jsonl and the only interrupted record is
profile1.jsonl. Cloud spend was zero. Hardware timings and RAM were
measured inside a separate scratch process with an idle-provider guard.
