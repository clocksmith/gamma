North-star link: Make the same single resident Inkling cheaper for each request and each feedback turn while preserving the 20 jobs, their corrections, the conversation and the strongest ordinary cache path.
Headroom check: The earlier 160 requests with history took 200.26 s on Inkling and 155.46 s with a larger peer. Matching the peer would require an Inkling saving of 44.80 s or 22.37%. Judge the measurable gap without changing answers. There is no new accuracy target.

# Use the packed expert inputs once

**This test asks how much time expert decoding costs after removing repeated uploads.** It is available to every Inkling method. The [prior worker](../resident/RESULT.md) performs a switch on the magnitude of each four-bit input and extracts each byte from a storage word. The GPU compiler may already have removed some or all of this overhead.

## One change, checked against the original

The [builder](kernel.py) replaces only two WGSL files. It assembles each packed block from aligned 32-bit loads in the same input order. It extracts each code by a fixed shift and mask. Four-bit magnitudes zero and one stand for zero and one half. Codes 2 to 7 become the consecutive float32 bit patterns 254 to 259 shifted left by 22. The sign is copied separately. For each eight-bit value it constructs the normal magnitude by adding 960 to the unsigned magnitude and shifting by 20, treats subnormals separately, and preserves the signed NaN encoding. The model, stored data, outer scales, 64-lane order, individual fused operations, reductions and router stay fixed. No reduced expert set, added precision or new model copy.

* Check the exact unsigned representations including signed zeros for every code. Check adjacent packed bytes and the indexing and read order of both generated layers of arithmetic. Ask Dawn's null backend to validate the original and changed shaders. These tests run on the host. They cannot predict numerical identity or speed on a physical device.
* Run the original two-job practice on the AMD peer. Stop at any numerical difference, unrestored history, invalid guard or unintended weight change. Proceed only after the trace checker has accepted it. Keep the live provider up. The source closure must contain exactly the two shader differences.
* Use the complete original 20-job order without extra training or prompt changes. Compare the 320 feedback turns, 160 decisions and 20 repeats against the previous full run with all experts directly accessible. Require every transcript, answer score, logit and observation hash, route order, feedback state, task file, bank and original fact probe to agree wherever recorded. Record provider activity during the measurement and all original resource costs. Preserve failures. No tuning on these times.
* Stop this implementation if a mismatch occurs or the total worker and later request times fail to improve together. One separate execution per method can show a recorded cost difference. It cannot establish a controlled speed ratio. Before a deployment decision, interleave implementations on representative production hardware and repeat complete service and recovery checks. No software release or Rung 3 claim follows from this study.

## Reconstruction

Start in the parent study directory with `$DIRECT` from the [full resident build](../resident/BUILD.md), and `$DAWN` pointing to the Node entry file of webgpu 0.4.0. Use new directories.

```sh
python3 -B nibble/kernel.py "$DIRECT" fresh-small smoke
python3 -B nibble/kernel.py "$DIRECT" fresh-full cache
cmp fresh-small/transfer.sha256 nibble/smoke.sha256
cmp fresh-full/transfer.sha256 nibble/cache.sha256
node nibble/test-kernel.mjs "$DIRECT" fresh-small fresh-full "$DAWN"
python3 -B nibble/test_audit.py
```

The [physical checks](audit.py) retain the full previous verifier and change its source digest explicitly. Run with `--smoke` for practice or `--truth "$TRUTH"` for the full public development stream. Add `--original` on the original local trace to recompute the observation hashes. A comparison uses `--compare` with a verified full receipt.
