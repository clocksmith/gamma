# Reproduce the Inkling projection and trajectory checks

## No model required

In this directory with Python 3 and Node 22, use the saved raw generations.
The scorer checks uniqueness, coverage, source hashes, upload identity, GPU
readback hashes versus final restoration, the strict consumer, retention,
individual fixes and breaks, geometry summaries and packet digests.

```sh
shasum -a 256 -c RECEIPT.sha256
shasum -a 256 -c TAIL.sha256
python3 -B audit.py first | cmp first/score.json -
python3 -B walk_audit.py first | cmp first/walk-score.json -
python3 -B seed_replay.py
python3 -B -m unittest -q test_audit
```

## Full replay on a scratch copy

Use a private empty directory, a reserved idle Jupiter and the existing
local artifacts. Stop on contention. No online model access, retraining
or writes to live runtime files. Do not run the instrumentation on shared
installations. Use separate processes for projection, generation and
regeneration. Match the GPU, dtype, math libraries and kernel versions.
The checksum and byte equality tests are runtime specific.

* MODEL points to the 282-shard BF16 text conversion of Inkling 2 Mini
  revision c9d028302cd0f035fdf8e7e91f089a4ce94d2195. Its manifest and
  BLAKE3 check are in [verified.json](first/verified.json). The verifier
  imports src/storage/blake3.js from Doppler checkout
  7dffc424bd9f5bf8fdf866667edcee8a3845c8d2.
* REPLOID is a local checkout at 7610a9b1e49e51b92cb42f03a8578fade03e5533.
  Use its server directory and its pinned study definitions. Export
  shared/config/chat-models.json from c80676fb7be2d66d88091897387205f87bbd498f
  to chat-models.json at the root of the scratch directory.
* Use Node 22.22.1, webgpu 0.4.0 and a fresh unpacked copy of dopplerx
  0.2.10 in node_modules/dopplerx with its dependencies. Tarball SHA-256
  a7bb0ec8672d46c27a6f398043327c2374c1fad6f5fc9ccafdfad83d48701847.
  Runtime file digests are from after instrument.py and before trajectory.py.
  Use PyTorch 2.11.0+rocm7.13.0a20260426 with NumPy and safetensors.
* Put the two original Reploid task-named .safetensors files in sibling
  directory reversible-runtime-specialization-20261211. project.py
  verifies their identities. They can also be reconstructed by writing the
  returned bytes from reference.mjs decode using the two saved seed packets.
* WATCH_GPU_PID is the local Reploid process on this device. The generation
  guard sums DRM gfx time once per client and checks it at each request.
  Set it to the actual PID only. Wait for a free window if the host is busy.
  Copy the study source files into the scratch root, with check.mjs from
  [the earlier CPU study](../inkling_cpu_v1/check.mjs). Leave outputs absent.

```sh
set -e
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
node check.mjs "$MODEL" "$RUNTIME/src/storage/blake3.js" > verified.json
python3 instrument.py
for t in strict-range-string tensor-byte-range
do
  node "$REPLOID/scripts/inkling-adapter-study.js" prepare "$t" --out "$PWD/$t"
done
python3 project.py
node reference.mjs encode > targets.json
node reference.mjs decode > decoded.json
python3 materialize.py
sha256sum -c PROJECTED.sha256
python3 lut.py
sha256sum -c TABLE.sha256
node table.mjs answers.jsonl
python3 decode.py > rebuilt.jsonl
sha256sum -c TRAJECTORY.sha256
python3 trajectory.py
sha256sum -c WALK.sha256
node walk.mjs walks.jsonl
python3 audit.py . > score.json
python3 walk_audit.py . > walk-score.json
```

The archived run has a documented restart history. The first load stopped
on live provider activity. The next attempt recorded 64 base answers and
stopped when the runtime required resetting generation state before LoRA
activation. The next version reset at the adapter boundaries and recorded
64 LoRA answers. A check for zero materializations then stopped the first
projected upload. Doppler's createWeightBuffer always records the primary
buffer as a materialization. The final loader check requires one FP16 entry
aliasing that same buffer and layout, reads back every write and checks
that the last upload restores startup hashes. The first three sources are
[before-reset.mjs](before-reset.mjs), [generate.mjs](generate.mjs) and
[projected.mjs](projected.mjs) built by materialize.py. The live host
interrupted the next upload after plane and spectral generation. After a
fresh idle check, [table.mjs](table.mjs) finished the remaining rotations.
It tabulates the same converter for all 65,536 BF16 bit patterns to reduce
time spent converting each tensor on the host. Prior rows survive
each restart. The original generation.freeze references the first source
under its initial name. before.freeze adjusts only that filename.
No completed prediction is replaced. The archived per-request times include
host effects. No speed ranking is inferred.

## Layer 23 CPU timing

After generation exits, use a CPU-only environment with at least 60 GiB
free memory. Copy cpu.py and expert.c from the adjacent inkling_cpu_v1
directory into the scratch root. The diagnostic verifies their hashes.
Use the same model directory, train split and verified.json. The reference
requires PyTorch, tokenizers, OpenMP and GCC.

```sh
bash tail.sh > tail.jsonl
python3 -B tail_audit.py tail.jsonl > tail-summary.json
```

The probe takes the actual CPU hidden-state path through the last gated
attention input and caches the tensors for a shortened suffix calculation.
It extends the length guard for these four prompts only, checks the 1,024
position window, and reruns the CPU final layer from each intervention.
The six warmup positions cover both convolutions. The first three leave the
sequence after the attention convolution. Only the final target positions
reach the readout. CPU precision and packed expert kernels differ from
Doppler GPU, so compare slopes to the same CPU implementation.

## Independent comparison

The GPU trajectory screen used [the frozen method](TRAJECTORY.md).
The live provider guard discarded one overlapping request after 45
completed generations. The resumed process verified the original runner
and matrix fingerprints, reconstructed both selected programs from their
packets and skipped all previously recorded responses. No loss or
parameter was reselected.

The conditional confirmation uses the precommitted [decision rule](confirm_gate.md).
Cases and scorer came from separate authors. Only prompts go to Jupiter.
A fresh process loads each packet at the chosen scale from the deployment
file, regenerates support directions, and checks the resulting matrix hashes.
The LoRA role activates the original resident reference for the same task.
No test answer is used in construction.

```sh
shasum -a 256 -c CONFIRM.sha256
shasum -a 256 -c DEPLOY.sha256
python3 -B tail_audit.py first/tail.jsonl | cmp first/tail-summary.json -
(cd fresh && shasum -a 256 -c CASES.sha256 && python3 -B -m unittest -q test_score)
(cd fresh && python3 -B check.py | cmp predictions.jsonl -)
(cd fresh && python3 -B score.py cases.json predictions.jsonl | cmp score.json -)
```

For a new inference replay in the same scratch environment, after
trajectory.py, run confirmation.py. Put the two deployed choices and
prompts.jsonl in a fresh subdirectory named fresh. Use launch_fresh.sh
with DEPLOY.sha256 and WALK.sha256 present and no previous responses.
If the guard stops on provider use, wait for it to be idle and resume
the identical script. After completion, export the saved rows with
fresh/check.py and score separately. The independent scorer exits 0 for
a pass, 1 for a valid failed gate and 2 for malformed inputs.

The confirmation was interrupted by live provider activity after 130
completed responses. After a fresh idle check the same hashed runner
completed the remaining 62. The incomplete request was excluded. No
answers were inspected between attempts. Trajectory reconstruction used
the original support packets. All deployment assertions passed. The
answer key was copied into the receipt only after the completed raw log
verified and exported 192 unique rows.

The fresh score is a valid failed gate, exit code 1. To check this
without relying on a pipeline exit status, use the following from fresh.

```sh
tmp=$(mktemp)
scorer_status=0
python3 -B score.py cases.json predictions.jsonl > "$tmp" || scorer_status=$?
test "$scorer_status" -eq 1 && cmp "$tmp" score.json
```
