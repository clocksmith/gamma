# The three fixed strengths missed the same function

**Timing still explains a difference on the development panel after controlling separately for peak, mean and squared strength.** On every one of the 16 requests, the chosen schedule reproduced the previous run's output. It also reproduced the active factual logit digest. All 48 block visits remained enabled.

| Correction on the three visits | Matched quantity | Functions /16 | Facts /15 | Factual logit RMS |
|---|---|---:|---:|---:|
| √1.5, 0, √1.5 | Chosen in [Arm V](VISITS-RESULT.md) | 16 | 15 | 3.3213 |
| √1.5 at every visit | Peak | 13 | 15 | 4.6624 |
| √(2/3) at every visit | Mean | 15 | 15 | 3.6423 |
| 1 at every visit | Sum of squares | 15 | 15 | 4.0620 |

All three constant settings got 22 of 324 checks right on `star`. The scheduled correction got all 324. At the higher constant gain, `field` and `signal` also failed to parse. At the lower gain all 16 generated texts matched those at the original strength. The unchanged factual answers still had different logit scores.

Only the programmed coefficients are matched. The inputs arriving at later visits depend on what happened earlier. These results do not exclude another scalar or a different fit. The result rests on one example compared with the original, selected after seeing this panel. Four demonstrations also solve all 16. Nothing here qualifies a new skill or establishes a serving improvement.

[Fixed comparison](AMPLITUDE.md) · [Recount](AMPLITUDE-TABLE.md) · [Events](receipts/amplitude01.jsonl) · [Original reference](receipts/visits01.jsonl)

Check AMPLITUDE-RESULT.sha256 and run `python3 -B amplitude_report.py`. The 475.52 seconds include three arms in one CPU process with digest recovery after each. No reserve was used.
