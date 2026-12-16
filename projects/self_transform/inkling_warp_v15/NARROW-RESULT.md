# Six experts in the outer layers preserve every complete solution here

**Counting the real transfers with the smaller mixtures gave 20.49% to 20.91% fewer bytes uploaded to Jupiter's GPU.** Both attention programs and ordinary cached examples still passed all 16 functions. This is a useful control for reducing expert traffic on a resident model. The examples get nearly the same benefit, so the result supplies no reason to prefer an edit.

[Recount by method](NARROW-TABLE.md) · [Frozen comparison](NARROW.md) · [Eight-expert control](WARM-RESULT.md) · [Events](receipts/narrow01/events.jsonl)

## What changed

For each request the model processed the prompt at full width. After choosing the first output token, it used six experts in each of the twelve outer layers and all eight in the 36 recurrent visits. That eliminates 24 of 384 expert evaluations per subsequent position. All 48 block visits still ran. The twelve affected layers contain the entire host-backed expert bank on this device.

Over the 16 requests, the scheduled edit went from 354.02 to 280.00 GB uploaded, the fresh fit from 359.74 to 285.27, and examples from 360.79 to 286.88. The number of output tokens across the panel stayed fixed for each method. Every method used the same 1,015 varying input tokens after restoring its program-specific prefix. The reductions survive charging for those suffixes and dividing by the number of processed generation positions.

All 96 starting logit vectors matched their full-width counterparts. The scheduled edit preserved all 16 complete texts. The fresh fit changed amber, cliff, cloud and meter. Examples changed star. Each arm still passed all 5,184 native input checks. Identical success does not imply identical output or future state. A service promising exact continuation cannot quietly substitute this computation for the original.

## Limits and decision

Every narrow repeat matched its first execution, all 64 factual traces reproduced, and the two observed peers used zero measured GPU engine time during the comparison requests. The factual questions stop on the **first** score vector, before the width change. They check the full-width path and restoration. They say nothing about longer factual generations at width six. There was one checkpoint with a host-backed expert bank. Tracked GPU buffers peaked at 13,514,575,184 bytes. Model inputs were unchanged and the host bank and both packet digests survived.

The six-expert runs took 169.86 to 172.24 seconds per set of sixteen versus 185.76 to 189.34 in the earlier session. The sessions were separate. Do not treat the clock difference as a measured speedup. The byte totals count host-to-device expert submissions, excluding peer network traffic and prebuilt prefix creation. No real Reploid session changed.

All three arms clear the development criterion. Use the simple reduced-width rule as a competitor. A stronger claim needs fresh work, longer retention checks and interleaving against tuned ordinary width and placement at matched quality. Keep this variant distinct from transparent expert placement.

## Replay

The [preliminary check](NARROW-CHECK.md) took about 410 seconds under its [guard](receipts/narrowcheck/guard). The [full run](receipts/narrow01/guard) took about 1,373 seconds including setup, audits and both orders. Subsequent tokenizer and scoring work is outside those times. The three open development [scheduled](receipts/narrow01_timed.score.json), [fresh](receipts/narrow01_fresh.score.json) and [example](receipts/narrow01_shots.score.json) grades each reproduced byte for byte in a second scoring process on Mars. Verify NARROW-RESULT.sha256 with its nested inputs and run [the public recount](verify.sh). All reserve inputs stayed closed.
