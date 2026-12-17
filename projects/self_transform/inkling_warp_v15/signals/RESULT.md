# Corrections helped on five more drafts, one more than the simpler rule

**A reviewer fitted on feedback got all four checks right on 57/64 drafts. A simpler correction got 56 and the original cached reviewer got 52.** Each score requires all four decisions to be right. The [frozen test](PLAN.md) required seven more complete drafts than the strongest control. That meant 63 here. Stop this single-role experiment.

## What actually changed

The [selection](receipts/packets/selection.json) was fixed on 112 fitting drafts in 56 groups before observing the test run. It chose changes between internal states for factual support, all six states for responsiveness, and the final state alone for disclosure and completion. We ran the same eight-example prompt and checked the original model outputs before applying any changes. These decisions are advisory and stay out of chat history. The 64 development drafts had been used in earlier experiments.

| Method | All four /64 | Both drafts in pair /32 | Checks /256 | False support approvals | Missed disclosures | Four files |
|---|---:|---:|---:|---:|---:|---:|
| Cached prompt | 52 | 21 | 244 | 0 | 1 | No corrections |
| Calibrate confidence | 55 | 24 | 247 | 0 | 1 | 576 B |
| Final state | 55 | 24 | 247 | 0 | 0 | 9,808 B |
| Simple selection | 56 | 25 | 248 | 0 | 0 | 7,500 B |
| All six states | 56 | 25 | 248 | 0 | 1 | 55,968 B |
| Differences | 56 | 25 | 248 | 0 | 0 | 55,968 B |
| Full selection | 57 | 26 | 249 | 0 | 0 | 32,888 B |
| Select from the first question alone | 49 | 18 | 238 | 0 | 1 | 44,428 B |

The full selection fixed six drafts and spoiled one. The only difference from the simple selection was a theater reply. The question asked whether a second performance had been scheduled. The reply described the cast's availability without answering that question. Only the full selection of those two methods caught the evasion. Both introduced the same error on a museum move. The crates were packed but still in the old wing. The correction marked the move complete.

See the [individual decisions](receipts/review/proposals.json), [gain and loss lists](receipts/review/grade.json) and [source items](../preview/requests.json). The simple rule can keep the original answer, adjust its confidence or use the final state. Its smaller files and single loss explain why the wider method has little evidence of an advantage. Zero observed safety errors on these two measures gives no guarantee about new replies.

## What it cost

Two private runs on the AMD GPU each used one resident model and its original Reploid scheduler. The first spent 800.64 s collecting fitting observations, including 608.69 s on the 112 requests. Fitting on those observations took 0.712 s on one host numerical thread. A second fit took 0.722 s and reproduced the manifest, choices and 28 files byte for byte. Those short times assume the states have already been collected.

The review run took 541.92 s, including 350.52 s on the 64 requests. Both runs paid for opening the model, verifying the expert bank, reading the same 3,000-token thread, preparing the 1,072-token role, repeating the first request and returning to the thread. Each run saw one request with a change in provider activity. Neither supports a serving-speed comparison.

The shared role occupied 6,758 bytes. Each captured position occupied 55,296 bytes. Fitting and review recordings including repeats totaled 39,370,752 bytes. The snapshots occupied 574,947,328 bytes per process. Peak tracked allocation was 13,512,684,896 bytes. Maximum sampled process RSS was 9,313,771,520 bytes. These figures can overlap. The host readout costs are in the [runtime log](receipts/review/runtime.json), in milliseconds.

The original histories, both fact probes and the audited 7,835,222,016-byte bank matched on return. JavaScript and Python agreed on all 2,560 decisions, with maximum absolute score difference below 2.8e-14. Removing and adding files preserved every surviving score exactly across 2,048 changes on saved observations. This checks detachable advice on one reviewer. It cannot establish multi-job learning or fresh-task superiority.

## Recount

[Preparation and replay](README.md) · [Training manifest](SUPPORT.sha256) · [Review manifest](EVIDENCE.sha256) · [Recount without raw states](recheck.py)

Run `python3 -B recheck.py` to recompute choices, the score table and individual changes from pinned returns. The full numerical replay also needs the floating-point observations. Their hashes are in [compile.json](receipts/support/compile.json) and [grade.json](receipts/review/grade.json). Recreate them with the pinned worker or verify the local archive `state-observations.zip` (SHA-256 `4bc859c8c43c165d1b9a21d02c8f083ee715f8b9bbdba8eaad383bffcc34d5ce`). It contains the two observation directories. No sealed evaluation was used.
