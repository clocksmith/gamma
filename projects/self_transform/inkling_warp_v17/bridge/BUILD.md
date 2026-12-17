# Receive the two decisions on another GPU

**The source-device replay matched both practice decisions. The receiving scheduler also preserved all four surviving decisions when removing one project.** Those checks used recorded observations on a Mac. No receiving GPU is implied by this rehearsal.

Start from the [plain source](../BUILD.md) and the [training and application steps](../readout/RUN.md). Keep the authorized SHA-256 of the source learning record outside the destination package. The practice record here has digest `017afd4a0f5d1124546488216e586409db2958045f1d6175d0f128b026e241ee`. On reproduction this digest will change with clock and memory readings. Compare the actual payload pins, which do not contain timings.

```sh
shasum -a 256 -sc bridge/FREEZE.sha256
python3 -B bridge/build.py "$PLAIN" "$FIT" "$FIT_HASH" "$NEW"
cmp "$NEW/transfer.sha256" bridge/toy.sha256
node bridge/on_source.mjs "$NEW" "$RUN" "$REOPENED" "$OUT"
node bridge/simulation.mjs "$NEW" "$RUN" "$OUT"
```

The source preflight checks stored decisions against the [JavaScript receiver](reader.mjs), tests a damaged file and withholds one authorization at a time. It also rejects the wrong role, job, public question and checkpoint. Test both with the [receiving scheduler](receive.mjs). The [build](build.py) restricts the device to a single copy of the complete expert store, verifies tensor and input checksums and raises the Jetson memory requirements. Use only the private guarded worker, an exclusive device claim, healthy live services, matching native dependencies and a new directory. The [startup helper](orin_start.py) reads the local model shards and issues discard advice for their clean pages. Include this staging time as well as the worker's own timer. It changes page residency. Do not run it on a busy production path. No system configuration changes.

Check the signed-off manifest separately before loading the input. No portable receiver can establish authorization from an untrusted program's own checksum. The [verifier](check.py) needs the unpacked run, its original input and the manifest, then a fresh output path. Pass `--private` to verify the original observation bytes as well. Data derived from weights, including raw activations and the tiny files, stay on the owner's private peers. The transfer hashes and replay records can be inspected separately.
