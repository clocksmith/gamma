# Combine an ordinary declaration with a specialist that starts after the prompt

**The base model supplied with the function declaration solved 14/16. Can it avoid replaying the prompt and recover the two missing answers by applying a learned correction only to the answer?** This is a development follow-up on the [activation comparison](ONSET.md). It was motivated by the observed declaration failures, including the reversed choice on star. Keep the same requests and thresholds.

## One interaction

Leave the entire prompt unchanged, including the final reply marker. Every original KV row and surviving causal convolution row must agree with the ordinary run. Issue either the single literal fn or the declaration through the opening brace, using the same parser as the activation study. Start the correction on the **first answer token as an input**. Process all forced tokens in the original order. Never supply arithmetic or logic. Pair each start with both existing programs.

* **Small.** The [3,440-byte value correction](VALUE-RESULT.md) at its original strength on all visits. It got the comparison on star right with full prefill.
* **Full.** The [15,944-byte Q/K/V correction](VISITS-RESULT.md) using the preselected visit schedule. It solved all 16 with full prefill.

The fixed schedule and declaration procedure are shared code. Changing either at run time needs a mode identifier and corresponding cache key. Charge the forced tokens under the same 96-token total limit as the comparison. For this control the program is rebound for each incremental step. This includes overhead irrelevant to a tuned implementation. Do not estimate a speedup.

## Decision

For each start use the original unedited response as reference. Require 16/16 native functions, full agreement with unmodified prefill and all factual and model recovery hashes. Within a start prefer the smaller passing packet. If neither passes, retire this composition at the full-quality threshold. An improvement over the declaration needs two more functions on the original unformatted outputs. A correction available after the first reply token spends no extra prompt positions, but the code to supply a declaration is task-specific and the first factual prediction occurs before any intervention. Unrelated continuations, live context reuse, conventional prompting, delayed adapters given the same cue, and grammar-constrained decoding still have to be tested before a service claim.

Use REPLY.sha256 and the pinned six-thread environment. Run python3 -Bu reply_start.py NEW_DIRECTORY on Jupiter with one checkpoint, 24 minutes and 52 GiB RSS maximum, 4 MiB new disk. Grade only open development on Mars with the unchanged scorer. Recount with python3 -B reply_report.py reply01. No training and no reserve data.
