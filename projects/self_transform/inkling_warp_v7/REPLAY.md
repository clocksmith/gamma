# From device records to the development verdict

Use a full Gamma checkout. Run bash verify.sh with NumPy, Python 3.10+,
Node 22 and shasum for an offline recount. Set DOPPLER_ROOT to a matching
Doppler checkout to include the tiny CPU check. The latter reads the
24-layer, 48-slot reference fixture used by tests/helpers/inkling2-tiny-pipeline.js
in Doppler at e90cdf85a1e54bff4d1d245557596ceac2ff5b65. That helper
itself requires a physical WebGPU device. The CPU test imports Doppler's
float32ToFloat16 to round the fixture's original float32 values once.
It exercises the projected arrays at layers 17 and 23. It does not run
the whole tiny pipeline. It checks binary16 rank coverage, rejection
of nonfinite inputs, packet damage, and intermediate and final hashes
for the tested compositions. sanity.mjs tests transfer of CPU-calibrated
packets on a synthetic matrix at production dimensions.

Offline verification checks SHA pins, rebuilds inputs and packets from
their source, checks scores from recorded logits, and compares logged
hashes and timing data. Only device replay can remeasure the GPU.
Never open or tune on a held-out test to reproduce development.

## Native recreation

Use the private runtime described by [v6](../inkling_warp_v6/REPLAY.md).
The hooks read the gated projection inputs, final hidden feature and
two logits. No PyTorch execution is used. Match the instrumented module
digests exactly. Set MODEL to the approved local directory and WATCH_GPU_PID
to the live provider's PID on the device. Only run inside an authorized
idle window. Do not bypass the provider check. Work in disposable
runtime copies with unused output paths.

1. For each base pass stage the indicated script as run.mjs and its
   matching .sha256 file as run.sha256, plus run.sh and the named input.
   The three stems are base (cases.json), conflict (conflict.json)
   and deadline (deadline.json). Use bash run.sh base OUTPUT.jsonl.
   Files b2, c1 and d1 record the respective complete attempts. The
   earlier b1 stopped when the service became active. Recompute with
   python3 gate.py OUTPUT.jsonl TASK.json. The gate excludes b2 and c1.
2. Run bash bind.sh deadline.json d1.jsonl in a scratch copy of this
   folder with v6 adjacent. It refuses an ineligible task and extracts
   only fit keys and labels. Stage the files listed in run.sha256,
   including curve.mjs, select.mjs, sin.bin, lift.wgsl and gpu.mjs.
   Use bash run.sh check OUTPUT.jsonl. A different model hash, buffer
   layout or initial weight digest fails before editing.
3. For the additional comparisons use bash build-controls.sh, stage
   controls.sha256 and its dependencies, and run
   bash controls.sh prompt OUTPUT.jsonl. The adapter is constructed
   locally. Its URL is a placeholder consumed by the local byte reader.
   Outbound fetch is disabled.
4. On interruptions keep the partial record. Set SKIP only to the
   count of fully completed trials when resuming under identical hashes.
   A completion requires a verified reversal and smoke replay.
   Compare the resulting receipts in order with report.py and
   control_score.py as in verify.sh. Never mix predictions across
   partial trials. Only the prepared specialist is run. No selector
   chooses which specialist to use or revises itself here.

### Supplemental runner logging limitation

The shared header logs the SHA of run.mjs literally, including when
controls.mjs is the entry point. This was caught during loading. We
retained the original script and log. The controls.sh entry point ran
sha256sum --strict -c controls.sha256 before model open. For each such
run we also recorded the 19 validation lines, both script hashes and
the command of the running study process in a separate .pin file.
The supplemental scorer requires this file. The open record alone
cannot identify the supplemental entry point. Stage run.mjs alongside
controls.mjs on a device replay.

### Context reuse

The last diagnostic uses the same private generation-context hook
as v5, pinned in cache-run.sha256. Run bash cache-build.sh in a
scratch copy, check those hashes and stage the file and all listed
dependencies. Run bash cache-run.sh prompt OUTPUT.jsonl once on an
idle host with the guard active. Use python3 cache_score.py OUTPUT.jsonl
with the archived alt2.jsonl present. Each context is restricted to
a verified prompt prefix. The same single user message contains
examples and the question. Each new set of demonstrations opens a
fresh context. Do not equate the API's allocatedBytes with total GPU
memory. The comparison excludes loading, hook setup and request resets.
