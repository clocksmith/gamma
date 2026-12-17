# Reconstruct the observation worker

Use the original [stream source](../PLAN.md), with its [corrected practice build](../PRACTICE.md). Keep the original public development queues in the original worker directories. Build separate private directories. No existing cache worker or checkpoint file is changed.

```sh
python3 -B down/assemble.py "$PRACTICE" smoke new-test
python3 -B down/assemble.py "$PLAIN" plain new-plain
python3 -B down/assemble.py "$CACHE" cache new-cache
cmp down/smoke.sha256 new-test/transfer.sha256
cmp down/plain.sha256 new-plain/transfer.sha256
cmp down/cache.sha256 new-cache/transfer.sha256
node down/test-state.mjs
node down/test-forks.mjs new-test
```

The original service and device guard remains in force. Sequence 0, 1 and 2 select these three inputs. The operating limits in the [primary contract](../PLAN.md) apply. A single copy of the model runs all jobs for a given method. All traces here use the independent, open 20-job development data. The calibration and job hashes are the same across workers.

The last expert layer issues its selected rows in groups that reuse physical staging buffers. Copy each selected activation to its canonical token and expert-choice offset **before** another group gets the buffer. The gate weights are already in canonical order. Keep the last four positions even when a prefill chunk ends inside a window. The tests exercise split windows, shuffled groups, a missing activation, both possible next prefixes and corrected history restoration. One native trace record is 202,880 bytes per branch. Three branches and 500 requests would make 304,320,000 bytes of instrumentation per full worker. Do not conceal this research overhead or present these traces as compact skills.

With the original weights and local BLAKE3 dependency available, `node down/extract.mjs "$MODEL" down.raw` recovers the two additional tensors used for audits. The output has 27,648 bytes and SHA-256 `545cd50c22de09c81558735c9ec6fd2051f8a5b3dc6b08b0cbf49e46785e36d1`. Use the [output-row extraction](../portable/extract.mjs) for the two answer rows and final norm. Never distribute raw weights or observation arrays. Reproducing a trace on another device requires a private run under the GPU lease and service guard.
