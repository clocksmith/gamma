# Can a Reploid tool switch keep the existing conversation?

**Measure when an adapter can take over a conversation without losing a correct decision, then measure what it takes to give the conversation back.** Reusing an old prefix is different from treating new keys and values as if no edit had been active. A hidden state can change even when the next layer's weights stay fixed.

The [first 36-request test](SCOPE-TRANSFER-RESULT.md) already rules out a ten-point accuracy gain here. A post-boundary adapter is also an ordinary external control. Neither a win over reprocessing nor a label on that control can establish a unique advantage for in-place editing. This open development test can reject the particular candidate or justify a different study. It cannot earn a rung.

## Inputs and policies

Use the [Grep support and simulation](GREP.md), two exact source blobs in [scope.mjs](scope.mjs), 36 known English requests and one new scripted context. No real files are searched. The worker receives prompts without reference decisions. Verify the input-only payload SHA-256 b478d0b70d9edc07e6612dbc0d34f4fc93acc6d35546a485eec14c20278d443f. Use the one packet from grep_fit.py, or report a failed training gate. Keep all factual outcomes.

Start with the old 100-token system instruction and 3,047 tokens of conversation. Check the archive and shelf letters from the beginning and end on separate continuations. Compare both the best of six allowed letters and the unrestricted first token. Use the full 128 expert choices throughout. Keep the two complementary [storage banks](PARTITION.md) and charge all host transfers.

| Policy | At the switch | Additional tokens processed before a question |
|---|---|---:|
| Before, after | Repeat current old rule, unmodified | 100 |
| Bare | New action mask only | 0 |
| Activate | Same mask, turn on the ordinary adapter at the question | 0 |
| Brief | Append the new rule to the old history | 95 |
| Four | Also include four examples | 203 |
| Eighteen | Also include every support request | 541 |
| Hot | Same input as brief, turn on adapter before the new rule | 95 |
| Full | Exactly the hot input, adapter from the beginning | 3,242 |
| Parser | Revised English parser, no model | 0 |

The version mask is information, even for zero added tokens. In the two no-instruction arms the model still has an old contract in its history. Record an error for selecting a call without a search term, even when the simulator blocks it. Match both the exact call and the sequence of observed reads and results. Report any extra reads. One decision token is sufficient because the application supplies a literal directory and tag. General multi-token generation is outside this trial.

## Recovery and cost

1. Prepare one history per version policy. Charge full token processing, upload, cache copy and verification, including a direct first request and its restored replay. Keep one model and one active device cache. Preserve the root and working cache images on the host. Check exact prefix tokens, intervention identity, 48 key and value pairs, the four feedback buffers and sequence lengths. Include these snapshots in memory. The adapter never writes model weights. The worker reassembles and hashes all expert data before and after the session. Report this separately from full CPU checkpoint verification.
2. Serve each request as a separate continuation of the appropriate shared history. Use SHA-256 order with seed 151960 and alternating reversal. Include setup, any binding, cache restore, prediction, application checks, simulated reads, removal and reset. Report the cold service time from an already established old history, including one preparation and check, plus a warm question. Report warm time separately. A wrong first answer supplies no time to a correct answer. Keep it in failure counts and total spent time. No uncharged retries. The unmodified application can act without a GPU. Report its own costs.
3. Require identical old before and after actions, reads and full first-token logit hashes for every question. Then run a continuing transcript for request one. Append the actual answer token and terminator. Cancel after processing the new rule, then restore the prior history exactly. Activate again, process the rule and question, append the generated decision and remove the adapter. Reprocess only the changed suffix with identical tokens under the base model. Record the before and after cache digests. Switch back, answer the same question, independently replay the suffix and require the identical state, action and logits. Measure the replay and digest cost. Verify both conversation facts again and compare the original two probes on the returned root.
4. A useful result needs every old success and known fact, both conversation letters, no excess reads, at least 33 correct new requests and at least the best competitor's new score. Require no lost new successes relative to full activation before claiming equivalent work. An exploratory five percent total saving over every eligible alternative with matched quality would warrant an independently powered comparison. Fixed block order, one transcript, known examples and no noise floor preclude a positive timing claim here. Report misses. Do not open any reserve.

## Reproduction

On Mars run python3 -B chat_payload.py TOKENIZER RE P with RE pointing at Reploid and P a new folder. Transfer only the three generated files. Run python3 -B gpu/chat_build.py PARTCHAT/doppler in a new copy of the [verified partition worker](gpu/PARTITION.sha256) and match gpu/CHAT.sha256. Use the original facts file, base profile, model, services and monitored processes. Put the packet at grep.bin and its SHA-256 at grep.pin in each new run folder. Use the existing device admission check and node chat-guard.mjs LABEL code PID1 PID2 only with exclusive GPU access.

First run partchatcheck with three indices (0, 13, 26), before, activate, hot, after, the full cancellation and continuation, and one factual probe. Stop on any inconsistent replay or health failure. The full run partchat01 uses all requests and all 16 probes. No simultaneous CPU study. Guard the two live services, cap each run at 90 minutes, 13 GiB tracked GPU allocations, at least 12 GiB GTT and 32 GiB host free during work. Do not retain raw state images after exit. Grade on Mars twice against the published questions, check event sequences and include peak buffers, host RSS and timing distributions. Freeze the grader before the device run. No live traffic or production change.
