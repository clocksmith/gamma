# A Q/K/V correction cost 0.64% of the GPU block time

**Stop pursuing a 5% GPU block-time saving from merging this sidecar on this trace.** Keeping the rank-one shader in its usual compute pass and reversing which history ran first produced a median paired overhead of +0.635%. The upper endpoint of the frozen sensitivity interval plus the largest observed control swing was 1.0278% (0.73448% plus 0.29336%). This clears the [predeclared stop condition](TWIN.md).

| Question | Observed result |
|---|---|
| How repeatable was unchanged versus unchanged? | Maximum absolute difference 0.293% in six reciprocal units. |
| How consistent was the correction cost? | All twelve reciprocal observations positive, from 0.434% to 0.987%. Third through tenth 0.491% to 0.734%. |
| What changes if the order is fixed? | Running the correction first gave +3.368%, second −2.037%. Even the two unchanged copies differed by up to about 3% by position. |
| Was this the same computation? | Equal boundary bytes for both histories in verification. Every primary replay reproduced the earlier logits. All 32 final greedy choices matched. |
| Were both public engines quiet? | Every measured unit passed the engine counter check. All three processes exited successfully. The GPU was released. |
| What did the extra instrumentation cost? | The second history held 440,041,472 bytes. Peak tracked buffers reached 12,435,730,144 bytes. |

The [first study](GPU-RESULT.md) remains inconclusive. It compared separate trajectories under concurrent CPU load. This one used two histories in a common submission, reciprocal order and no concurrent CPU study of ours. Several conditions changed, so these two tests cannot identify which source of variation dominated the first one.

## Scope of the decision

B used nonzero factors and a zero runtime gain. It issued all 1,536 Q/K/V corrections while holding model behavior fixed. Active specialization can change predictions and which experts run. The real active packet changed a preferred token on the earlier fixed trace. A serving comparison would require matching task behavior, timing active installed versus active external versions, and measuring switches, full residency, prompt caching, verification and restoration.

The extra host time inside the recording wrapper was 28.302 ms per trace. Host recording and GPU execution may overlap. Adding those clocks would not recover request latency. Memory limits required three stages, all on physical AMD WebGPU. A two-copy trace with shared setup cannot measure the throughput of a normal resident request. There is no Rung 3 result here.

## Evidence

[Protocol and hardware instructions](TWIN.md) · [All paired contrasts](TWIN-TABLE.md) · [Two-token check](receipts/twincheck1) · [Timing records](receipts/twin01). The protocol and harness were committed in 499a8cc40. The generated twin.mjs had SHA-256 d4a1e7e1440c36063dca7e97ad8e487e37698c39d72520cd7a9fc9db29af812a. The recount checks every coalesced dispatch count, arm order, provider counter, previous boundary, measured logit digest and completion record.

~~~sh
shasum -a 256 -c --quiet GPU.sha256 GPU-RESULT.sha256 TWIN.sha256 TWIN-RESULT.sha256
python3 -B gpu/report.py receipts/gpum01 | cmp - GPU-TABLE.md
python3 -B gpu/twin_report.py receipts/twin01 | cmp - TWIN-TABLE.md
~~~
