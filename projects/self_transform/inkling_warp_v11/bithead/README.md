# Reversible sign edits beat the tested low-rank readouts on 64-way routing

**983/1,024 correct** for a reversible 18,496-byte sign edit to Inkling 2 Mini's BF16 head. The best rank-eight LoRA got **828**, a 17,944-byte rank-15 adapter got **873**, and a 606,272-byte rank-64 adapter got **981**. An external one-bit classifier of the same size got **991**, and unrestricted ridge got **998**. This last comparison matters for any service with access to the final hidden state.

These are [public CLINC150 development requests](SOURCE.doc.jsonl). We taught the mapping from 64 named intents to arbitrary destination tokens with 512 fitting examples. Another 256 training-source examples selected among four options per family. We fixed the entire [procedure](PLAN.doc.jsonl) and [methods](METHOD.doc.jsonl) before running the model. Every deployment was [locked](runs/locked.json) before extracting assessment features. This is a supervised output-layer experiment. It does not test generation, changing the model's evidence extraction, or selecting a specialist autonomously.

## Which advantage held up?

| Method | Payload in bytes | Right /1,024 | BF01 corrected | BF01 lost |
|---|---:|---:|---:|---:|
| BF01 full signs | 18,496 | 983 | — | — |
| Rank 4 LoRA, FP16 | 19,008 | 593 | 396 | 6 |
| Rank 8 LoRA, FP32 | 75,840 | 828 | 160 | 5 |
| Rank 8 LoRA, int8 | 19,072 | 827 | 161 | 5 |
| Rank 15 LoRA, four bits | 17,944 | 873 | 127 | 17 |
| Rank 16 LoRA, FP32 | 151,616 | 910 | 90 | 17 |
| Rank 64 LoRA, FP32 | 606,272 | 981 | 18 | 16 |
| External binary | 18,496 | 991 | 5 | 13 |
| External ridge | 590,144 | 998 | 5 | 20 |

All adapter rows here used the regression start with 150 full-batch AdamW updates. The rank-eight and rank-64 winners fitted **all 512** training items. BF01 gained 15.14 percentage points on rank eight, improving 49 intents, tying 14 and losing one. It passed the predeclared five-point and class sign-test criteria against all eight rank-four and rank-eight controls. The largest Holm-adjusted one-sided probability was 9.06 × 10⁻¹⁴. The [joint comparison](../route/PLAN.doc.jsonl) uses a larger 16-test family. The other rows are descriptive. A difference of two requests establishes no general advantage over rank 64.

Tying signs to reach 512 and 2,048 bytes gave 683 and 915. Removing mean balancing gave 957. Directly classifying with unit magnitudes beat BF01 and took 8.73 µs per readout on cached features against 38.23 µs for BF01. These costs depend on whether the method caches decoded FP32 rows. The [full tables](TABLES.doc.jsonl) show the tradeoff. Evaluation outside the model reproduced BF01 scores exactly. No gain can be attributed solely to writing the sign bits.

## What actually reversed?

The active program flipped signs in 64 of 200,058 BF16 rows. Repeating the full assessment with it installed reproduced the cached prediction scores. The 16 unrelated unrestricted token winners stayed unchanged, including the one wrong base answer. Median, p90 and maximum times for 100 verified CPU changes of the selected rows were 0.812, 0.819 and 0.899 ms. The digest of the complete original 921,867,264-byte head matched after undo. These were parts of one sign mask and a separate overlap test. They do not establish the cost of modifying the recurrent projections or composing separate skills.

[Replay the checks](REPLAY.doc.jsonl) · [Predictions](runs/predictions.jsonl) · [Independent decision score](verdict.json) · [State and timing audit](audit.json)
