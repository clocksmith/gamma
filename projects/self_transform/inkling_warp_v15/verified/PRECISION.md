# Keep the real cache precision at each internal boundary

**The [first technical trial](receipts/technical/score.json) stopped on one draft.** All four binary decisions matched. Both speculative schedules used the linear fallback on this draft and failed to reproduce the third and fourth full logit hashes. The first prompt's stored history and both earlier fact probes matched. No serving or speed comparison qualifies. The [original plan](PLAN.md) and [receipts](receipts/technical/events.jsonl) remain pinned.

The host recount also initially expected 195,456 visits while recording the cached role. The resident thread had already consumed 144,000. Only 1,072 new tokens at 48 visits each are processed here. [The corrected recount](role_count.py) checks exactly 51,456 role visits and still hashes all 4,072 tokens into the cache key. It uses the original scorer apart from that count. This correction preserves the numerical failure.

## Isolate the arithmetic before another attempt

Start with the original verified worker. Use the AMD peer, its pinned WebGPU library and the same device guard. [The first microbenchmark](receipts/rounding/amdcuts.mjs) uses deterministic synthetic attention inputs only. It compares one combined dispatch against separate calls that really write the earlier keys and values through Doppler's binary16 store. Each cell in the [log](receipts/rounding/amdcuts.jsonl) is a difference count, first differing row and maximum absolute error. A first row of -1 means no differences.

* On the six inputs, the inline float32 to float16 and back conversion had the same three error statistics as skipping the cast. The first difference appeared at the start of the next segment. Packing two halves also missed. This observation concerns this device and shader compilation.
* Explicit quantization worked in five cases and missed 4,235 values when input scale was 0.001. The [second microbenchmark](receipts/rounding/amdcutsx.mjs) tests the small numbers separately. Rounding to multiples of 2⁻²⁴ below magnitude 2⁻¹⁴ and using explicit quantization otherwise gave [zero differences](receipts/rounding/amdcutsx.jsonl) in all eight tests. Integer encoding also agreed. These are sampled finite inputs, without any model quality evidence.
* To replay either microbenchmark, copy that script into the derived worker beside study.mjs and run it with Node under an equivalent GPU guard from that directory. Pass a fresh output directory as the first argument. It reads the worker's two WGSL kernels and writes events.jsonl. No checkpoint loading or test labels are involved.

## One scoped repair

[Change only](precision.py) how attention reads a prior speculative segment, keeping the current one in float32. Use the same serial and ordinary speculative controls. Require the original three-request check on the same inputs before allowing any full run. Use the exact original rejection rule on any mismatch. Preserve failed and repaired receipts. Keep the original 5% hurdle against both rivals including setup and undo. Charge the same code and its CPU time. The new source manifest SHA-256 is `2881d14c7e5ed06de27f09f5a13e4947f4889183d3d0f2610ecbba9d00c9a105`.

~~~sh
shasum -a 256 -c -s PRECISION.sha256
python3 -B role_count.py receipts/technical d040d28769b44b2b82ce11fbd271ebc95565e00a48167958fb7470683ae74d6c | cmp - receipts/technical/score.json
python3 -B precision.py "$TRIAL/worker/doppler" "$NEXT/worker/doppler"
cp "$TRIAL/guard.mjs" "$TRIAL/inputs.json" "$NEXT/"
shasum -a 256 "$NEXT/worker/doppler/closure.sha256"
python3 -B role_count.py "$RETURNED_RUN" 2881d14c7e5ed06de27f09f5a13e4947f4889183d3d0f2610ecbba9d00c9a105
~~~
