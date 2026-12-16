# Removing the third visit loses thirteen functions

**With the saved attention program, two visits kept 2 of 16 native functions and always answered YES on the factual prompts.** Amber and yacht were the only survivors. One visit solved none. Stop the plain exit and skip a refit under the 12-of-16 threshold. The [four predictors](SHORTCUT.md) have a separate test.

[Scorecard](EXIT-TABLE.md) from [worker events](receipts/exit01.jsonl) and the pinned Mars grades. Both shortened schedules chose token 146946 on every factual prompt. With the [pinned tokenizer](../inkling_warp_v14/SERVICE.sha256) from the model, SHA-256 `b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04`, token 146946 decodes to YES and 145914 to NO. The constant answer preserved eight of the fifteen originally correct responses. These are first-token probes and cannot establish general knowledge retention.

The first two corrections in the full graph [solved 15](VISITS-TABLE.md) with the third correction disabled. Removing **the computation of the third pass** is a much larger intervention. With the shorter graph the model emitted 864 tokens instead of 671. Its 139.18 s total generation clock exceeded 111.84 s for the all-on reference. These individual clocks include different output lengths. No paired speed conclusion is warranted.

## Order and duplicate accounting

During the wait for a CPU reservation a second session started the frozen plain-exit program before Arm V. It finished only that phase and supplied an [ungraded log](receipts/early-exit.txt) plus the packet and prediction hashes. The scheduled run used a fresh process and outputs after Arm V and its training-only ranking. All comparisons used the same frozen script, six threads, checkpoint and service file hashes. The recorded version, decisions, outputs, packet digests, batch keys, active logits and restoration checks agree exactly. The duplicated observation does not increase sample size. Counting both processes costs roughly 13 minutes of the 45-minute shortcut allowance.

Run `python3 -B exit_check.py` to compare the records allowing only timing and RSS differences, and `python3 -B paths_report.py exit01` to reproduce the scorecard. Only the ordinary development inputs were used.
