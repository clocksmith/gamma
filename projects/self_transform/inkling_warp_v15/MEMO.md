# Can the model reuse an expert computation within a request?

**Before trying to approximate an expert's response, measure how many bytes there are to save even if the approximation is good enough.** The [physical traces](DEVICE.md) show expensive transfers of outer experts. A cold expert invoked for a second time has a previous output, even if its weights no longer occupy an address. Which outputs could be reused without borrowing any other user's state? This is a proposed change to model arithmetic. It must never be introduced as a transparent placement choice in Reploid.

## Remeasure on unchanged physical decisions

Use [the placement control](PROFILE.md) with the best aggregate transfer count on both compact arms. Use the first eight requests for a profile of frequencies on width-one calls, and measure the last eight. The weight arena, 85 addresses per format, 1,536-byte priority vector and 28,160-byte mapping remain unchanged. Each simulated alternative starts cold and exercises all four field layouts on every request. Include all original remap bytes. Retain all prefill calls. Count a possible saving only when evaluating the next position **after** the prefill, from its known input token. Recompute placement under the resulting demands. Do not charge the loading of rows that the candidate avoids requesting.

For each of the 12 outer layers use its actual eight selected expert IDs. An expert can look up its own old response. It can record a response only if that expert executed for that input. Never refresh a stale response on a hit. Erase all recorded outputs between requests. Histories include the prompt. All tests preserve the actual later token and routing streams by assumption. Quality, future changes in demand and runtime cost remain unknown.

| Rule | What makes an earlier response eligible? |
|---|---|
| exact | Always compute all requested responses |
| first6 | Discard the final two experts during decode, an ordinary alternative |
| last | Most recent computation of this expert, with no similarity requirement |
| word | Last computation used the same input token |
| pair | Last computation used the same two consecutive tokens |
| same4 | Last computation used the same input token and shared at least four of eight selected IDs |
| word16, pair16, same416 | Corresponding condition at any computed appearance within the preceding 16 positions |
| unbounded | Same token at any previous computation of this expert |

The word shorthand means a token ID, which can be punctuation or a subword. The maximum number of stored vectors under either bounded layout is 1,536. At 2,304 elements each, this would require 7,077,888 B in FP16 or 14,155,776 B in FP32, plus metadata. Keeping both input and response doubles that. Unbounded storage is a sensitivity check only. Grant all such storage, similarity decisions and additional work for free in this screen. A repeated token and routing overlap cannot establish equal inputs or an exact shortcut. A change in the request stream could save more or less.

## Decision

A saving of ten percent in **all** submitted bytes on both compact programs, including prefill, is the floor for an output-error experiment. The goal is to leave room for a five percent elapsed saving after nonpaging work and lookups. Among passing candidates prioritize pair, same4, word, pair16, same416, word16. No ten percent threshold applies to the unconstrained last response, unlimited memory or truncated six-expert controls. None can advance this candidate. Later testing would have to beat reduced width and ordinary caches at matched quality. Hemlock and traced traffic cannot qualify for a rung.

Use the private [DEVICE run](DEVICE-RESULT.md) on Mars. Build a fresh counts directory as in PROFILE.md. Run python3 -B gpu/memo_build.py COUNTS and compare to gpu/MEMO.sha256. Run node COUNTS/memo-screen.mjs DEVICE twice with identical input digests. Check equality with the original profile charges, all 24 trace identities and byte arithmetic, and compare outputs byte for byte. Cap five minutes, one local process, 1 MiB output. Recount with python3 -B gpu/memo_report.py device01. No model, network service, reserve or personal conversation enters the simulator.
