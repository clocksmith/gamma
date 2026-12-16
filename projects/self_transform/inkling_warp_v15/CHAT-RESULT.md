# The late switch saved setup time but lost three of the full adapter's successes

**The late edit and full replay each solved 26 of 36 searches. They disagreed seven times. Four prompt examples solved 33 and all 18 examples solved 35.** Neither adapter qualified. The test used the same 3,147-token history on one physical Jupiter GPU, two Reploid Grep implementations and simulated reads only. All requests were known.

[Full scorecard](CHAT-TABLE.md) · [Paired checks and expert transfers](CHAT-PAIRS.md) · [Rehearsal](CHAT-SMALL-TABLE.md) · [Frozen test](CHAT.md) · [CPU fit](GREP-RESULT.md)

| At the contract change | Additional tokens processed | Correct new /36 | Requests with excess reads | Setup s | Median warm request s |
|---|---:|---:|---:|---:|---:|
| Existing application parser | 0 | 33 | 1 | 0 | <0.001 |
| Full adapter | 3,242 | 26 | 0 | 112.64 | 1.376 |
| Late adapter and new rule | 95 | 26 | 0 | 7.32 | 1.357 |
| New rule alone | 95 | 25 | 1 | 7.65 | 1.384 |
| New rule and four examples | 203 | 33 | 0 | 10.96 | 1.423 |
| New rule and 18 examples | 541 | 35 | 0 | 22.51 | 1.441 |
| New action mask alone | 0 | 16 | 0 | 0 | 1.399 |
| New mask and adapter at question | 0 | 13 | 0 | 0 | 1.430 |

Zero added tokens still gives the new action mask. Each model answer is one constrained decision. The application extracts the directory and literal. A requested call with an absent literal counts as wrong, even though the simulator blocks it. Four examples made three such requests. Eighteen made one. The parser read past the allowed folder once. None of these implementations is cleared to ship.

## What a score conceals

Moving the same 12,360-byte correction from the start to the new instruction saved 105.32 seconds of setup. The expert bank wrote 394.42 GB and 12.21 GB respectively during prefix processing. These are repeated WebGPU writes. The brief instruction alone cost 12.11 GB. Most of the transfer reduction came from keeping the initial history. Among the seven differing actions, three gained a success, three lost one and one changed between wrong choices. The two approaches shared only 23 correct answers. Their input tokens matched but their cache digests differed, as did all 36 output logit hashes.

All methods faced the same original rule. The old model was correct on 25 of 36 requests and returned exactly the same choices, simulated results and full logit hashes after restoration. All 15 originally correct factual answers survived on GPU and on CPU. Both early and recent conversation facts were recovered on every measured branch. The 18-example policy succeeded on all 25 requests the old model had right. The late edit did so on 20. These are paired independent continuations. Only the first question ran as a continuing conversation.

## What it takes to give the conversation back

The continuing request correctly declined an unsupported shallow search, made the shallow search after the update, then declined again. Cancelling an unfinished update spent 3.393 seconds plus 0.190 seconds to restore and check the saved state. Detaching the adapter took 0.05 ms at the median. It left different history bytes after the completed exchange. Rebuilding and checking just the 130 affected tokens took 5.388 seconds. Repeating that repair produced identical state, old action, output hash and simulated result.

The three concurrent host images occupied 841,711,616 bytes. Tracked GPU allocation peaked at 13,512,629,600 bytes. Adapter binding changed no checkpoint word. CPU checks verified the model at the original weight digest. GPU checks covered the two expert banks, packet identities, saved states and logits. The timings include the work named in each column. They are descriptive, from fixed blocks without a noise study. There was one 69.269-second service guard pause outside request clocks. No monitored peer used the GPU during a scored request. Both services passed the final check.

The original grader ran twice on Mars. The supplemental comparison groups identical requests, counts cache and logit matches and sums expert writes from the same events. Recount with python3 -B gpu/chat_report.py partchat01 greptrain02 and python3 -B gpu/chat_pairs.py partchat01 greptrain02. The worker completed 324 decisions, then released the GPU. This result closes the tested adapter on this fixture. No claim about a production chat, independent quality improvement or in-place weight advantage follows. Every reserve stayed sealed.
