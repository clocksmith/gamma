# Changing the output alone solves at most 43 of 128 calls here

**All four output corrections miss the quality threshold.** The best passed 43 requests. The ordinary [catalog and grammar](USUAL-RESULT.md) got 36 with no examples, the shared attention edit 63, retrieved examples 68 and [retrieval with a literal check](LOOKUP-RESULT.md) 74. On these open cases the best terminal correction fixed six errors of that last method but lost 37 successes. Even an answer-aware choice between those two would reach only 80. Keep the reserve sealed.

[Complete outcomes and costs](TERMINAL-TABLE.md) · [First disagreements](TERMINAL-FIRST.md) · [Predeclared procedure](DECISIONS.md) · [Fitted programs](CALL-FIT-RESULT.md)

## What the four comparisons settle

The stage-dependent correction with fivefold weight on value tokens reached 33. The static correction with the same weighting reached 37. Switching by stage fixed five calls and broke nine. It also lost one of the original 15 factual answers in the media setting. Restoring every original probe logit afterward does not undo this active failure.

The two static corrections both chose 108 actions correctly. Giving the actual value words five times as much weight reduced complete calls from 43 to 37. It exchanged seven gains for thirteen losses. The number whose first observable field mismatch was an omission rose from 23 to 36. In the stage-dependent comparison the same loss change exchanged ten gains for ten losses. These are four fixed programs on one set of known answers. They cannot exclude every alternative weighting strategy.

## Cost and integrity

The programs act after the network has written its history. Their packet sizes are 14,825 or 16,139 bytes and the expanded parameters occupy 55,332 or 57,960 bytes. All 512 generations produced legal, terminated calls. Every removal reproduced the old probe logits. Six complete model checks also matched. The CPU run took 2,091.04 seconds with a process peak of 21,360,904 KiB. The earlier fits, transfer, scoring and checks on the grading host are separate. Emitting fewer tokens when omitting a necessary argument is no efficiency win.

Check TERMINAL-RESULT.sha256. Use python3 -B trials_report.py terminal01 and python3 -B earliest_table.py both.first.json. On the grading host call_check.py replays the grammar and batch charges and compares against the open labels twice. The supplementary comparison uses the domain dictionary with insert and rename together from receipts/lookup.json. The [whole-call reward test](GROUP.md) reuses two checkpoints for a separate validation screen. No further full service run is justified by these four scores.
