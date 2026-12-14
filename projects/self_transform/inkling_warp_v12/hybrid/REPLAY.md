# Replaying the projection handoff

The [first attempt](attempt-1/error.txt) passed through the base matrix call but failed an output-shape assertion on the first residual. Our worker expected a two-dimensional result from both APIs. Doppler returned a flat vector for the residual. We corrected the check to require exactly M × 2,304 entries with the API-specific shape and retained the original [worker](attempt-1/worker.mjs), [lock](attempt-1/SHAPE.sha256) and [partial events](attempt-1/shape.jsonl). The dimensions, arithmetic, overflow checks, comparison precision and required error did not change.

Use **bash verify.sh** to check both freezes, re-evaluate the 108 matrix comparisons, and regrade saved statements and all score and weight comparisons. WITH_TENSORS=1 also re-creates the JavaScript session and the shape references on CPU. Python 3.11+, NumPy, Node 22 and a C11 compiler suffice for these local checks. Full logits and token traces remain on the scoring host. A new model run tests the logits and parser directly.

## Rerun in two clean directories

Use a Linux CPU with Mesa llvmpipe and the software driver path in [shape.sh](shape.sh), GCC, OpenSSL, WebGPU 0.4.0, Doppler 0.2.10 and Node.js 22.22.1. Set STUDY to the absolute projects/self_transform directory and DOPPLER_DIR and WEBGPU_DIR to the respective unpacked package roots. The [worker](worker.mjs) checks package versions and the nine imported source identities, and refuses to claim a hardware execution. Set SHAPE to an empty temporary directory and FIT to the private [CPU generation](../generation/REPLAY.md) run with its checkpoint paths and Python dependencies.

~~~sh
d="$STUDY/inkling_warp_v12/hybrid"
cd "$SHAPE"
bash "$d/shape_stage.sh"
bash shape.sh
cd "$FIT"
cp "$SHAPE"/shape.json "$SHAPE"/shape.jsonl .
bash "$d/stage.sh"
bash hybrid/start.sh
~~~

Use the recorded CPU packets and matching CPU result files for identity replay. If refitting changes a packet, report the new identity and use that fit's own CPU outcomes as the reference. Re-run the separate [shape verifier](judge_shape.py) on the events first. In the second directory run the following after model completion.

~~~sh
python3 -B judge_shape.py shape.jsonl
python3 -B judge_hybrid.py hybrid-run functions-run .
~~~

The per-site device tree hashes the FP32 stream followed by the site and dimensions. Leaves use chunks of 2,560 bytes, with odd final nodes duplicated. The three tree digests and status word occupy 100 bytes. The CPU tree used in the [switch-only study](../gqa_cpu/README.md) uses different leaf boundaries. Compare flat digests with flat digests, and each tree only with its identically framed reference.
