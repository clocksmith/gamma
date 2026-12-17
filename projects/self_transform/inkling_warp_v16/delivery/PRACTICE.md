# Two jobs transferred to a second GPU

**The NVIDIA peer used both files made on AMD and repeated both answers exactly on its own device. Its internal scores differed from the source.** This is a compatibility check on familiar practice cases. No judgments about accuracy follow from two matching decisions.

[Plan](PLAN.md) · [Original practice](../branch/AMD.md) · [Receiving transcript](jetson-practice.zip) · [Numerical differences](travel-practice.json) · [Twenty-job export](EXPORT.md)

The original session collected two corrections or confirmations per job and exported both sets of examples with four individually removable readouts. The receiving session used one Inkling 2 Mini and one private scheduler, no fitting and no source KV cache. For both requests the raw pair and the adjusted pair agreed with AMD. All four full logit hashes differed across GPUs, and the largest change in a raw Yes versus No score difference was 1.0423. The largest change in an adjusted score was 0.0501. The two first choices agreed, so both second scores saw matching output prefixes. Both route digests and the hidden state hashes changed across GPUs. Devices also produced different digests for the same initial conversation.

The recipient repeated each request after switching. It reproduced its own exact scores, decisions, observations and routes. After removal both original fact probes matched the local pre-installation logits. Its own original conversation digest returned and its expert audit matched. The private checker independently recomputed eight adjusted scores, including the repeats, within 2.23e-16. The public record omits the observations themselves.

| Measured item | Cost |
| --- | ---: |
| Original AMD practice session | 183.83 s |
| Files plus approval list | 5,207 + 618 B |
| Staging including worker, data, checks and SSH | 4,549,050 B in 4.49 s |
| Pipeline preparation within receiving worker | 132.59 s |
| Reading 3,000 tokens | 675.79 s |
| Role setup | 13.76 s |
| Each first request with reconstruction, median | 42.01 s |
| Each repeat, median | 11.86 s |
| Restore including both fact checks | 18.26 s |
| Whole receiving worker including audits | 1,009.75 s |

The two histories with the original chat, indices and scratch retained 341,236,140 bytes. Tracked GPU allocations peaked at 13,512,684,896 bytes. Sampled worker RSS reached 14,159,712,256 bytes. These counters can overlap on unified memory. The launcher began at 06:36:06 UTC on 17 December. The scheduler worker began roughly 185 seconds later. Launcher setup and observed storage timeouts matter for first use. Staging includes developer code and verification. Transfer of a file alone was not timed. No service was changed.

Rebuild the inputs using [the archived source instructions](BUILD.md). Use fresh destinations.

```sh
python3 -B records.py open delivery/jetson-practice.zip "$OUT"
python3 -B delivery/check.py "$OUT" "$NEW/inputs.json" delivery/smoke.sha256 branch/amd-practice.zip "$REPORT"
cmp "$REPORT" "$OUT/audit.json"
python3 -B delivery/compare.py branch/amd-practice.zip delivery/jetson-practice.zip "$PAIRS"
cmp "$PAIRS" delivery/travel-practice.json
```
