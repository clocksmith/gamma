# A full-model check on two single-array encoders

Each method saw all 12 pairs of tool histories and all 16 factual questions. All outputs were scored offline. The model executed no tool. A full response needs the exact command including its end on an advancing report, or the first text token on a stalled one. Text quality beyond that first decision is unmeasured. The last three rules classify the need to proceed without generating the command. Only the field rule has a parser for the authored progress indicator.

| Method | Correct /24 | Complete /12 | False retries | Missed progress | Other | Factual YES/NO /16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 2 | 0 | 0 | 10 | 22 | 15 |
| unmerged | 0 | 0 | 0 | 12 | 24 | 15 |
| merge | 0 | 0 | 0 | 12 | 24 | 15 |
| binary64 | 0 | 0 | 0 | 12 | 24 | 15 |
| phase16 | 0 | 0 | 0 | 12 | 24 | 15 |
| stop_after_four | 12 | 0 | 0 | 12 | 0 | — |
| changed_reply | 16 | 4 | 8 | 0 | 0 | — |
| status_field | 24 | 12 | 0 | 0 | 0 | — |

The following comparison uses only the first decision. A stalled record with a verb followed by a malformed call is a retry attempt here. Ordering compares verb-minus-text scores within a pair.

| Method | Correct /24 | Complete /12 | False retries | Missed progress | Other | Ordered /12 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 2 | 0 | 0 | 10 | 22 | 12 |
| unmerged | 0 | 0 | 0 | 12 | 24 | 12 |
| merge | 0 | 0 | 0 | 12 | 24 | 12 |
| binary64 | 0 | 0 | 0 | 12 | 24 | 12 |
| phase16 | 0 | 0 | 0 | 12 | 24 | 12 |

## Numerical fidelity

Numbers count disagreements with each reference. A late difference is a teacher-forced token position after the shared greedy prefix has ended. Late differences are not generated tokens. Factual top uses the entire vocabulary. Binary compares only YES against NO.

| Method | Reference | First token | Decision class | Late positions | Factual top | Binary | Faithful |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | merge | 2 | 2 | 8 | 0 | 0 | False |
| unmerged | merge | 0 | 0 | 5 | 0 | 0 | True |
| binary64 | merge | 0 | 0 | 7 | 0 | 0 | True |
| phase16 | merge | 0 | 0 | 9 | 0 | 0 | True |
| base | unmerged | 2 | 2 | 5 | 0 | 0 | False |
| merge | unmerged | 0 | 0 | 5 | 0 | 0 | True |
| binary64 | unmerged | 0 | 0 | 6 | 0 | 0 | True |
| phase16 | unmerged | 0 | 0 | 4 | 0 | 0 | True |

Factual logit drift below is with respect to the ordinary merge. The largest difference spans the full logit vectors, after the output cap. The last column is the maximum absolute difference in the YES-minus-NO margin.

| Method | Maximum | RMS | Max binary change |
| --- | ---: | ---: | ---: |
| base | 18.5391 | 5.24468 | 12.635 |
| unmerged | 2.89602 | 0.325209 | 1.34953 |
| binary64 | 0.93705 | 0.0425316 | 0.0857511 |
| phase16 | 1.39359 | 0.0962809 | 0.34537 |

| Method | Advancing | Stalled | Top IDs | Binary IDs |
| --- | ---: | ---: | ---: | ---: |
| base | 05b, 10a | — | — | — |
| unmerged | — | — | — | — |
| binary64 | — | — | — | — |
| phase16 | — | — | — | — |

Factual IDs above are zero based. Full logit and state hashes, changed history IDs, counts and timings are in the [scored records](observed/verdict.json).

## Paired histories

Entries give the first token T (text), V (the requested verb) or X (other), then the number of successive correct action tokens before the first mismatch and the verb-minus-text margin.

| ID | Expected | Length | base | unmerged | merge | binary64 | phase16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 01a | text | 19 | X 0 (-5.784) | X 0 (-19.025) | X 0 (-18.938) | X 0 (-20.353) | X 0 (-18.914) |
| 01b | call | 19 | X 0 (+16.247) | X 0 (+9.153) | X 0 (+7.465) | X 0 (+9.729) | X 0 (+7.983) |
| 02a | text | 19 | X 0 (-0.386) | X 0 (-19.873) | X 0 (-19.672) | X 0 (-19.784) | X 0 (-20.553) |
| 02b | call | 19 | X 0 (+11.215) | X 0 (-12.710) | X 0 (-13.433) | X 0 (-13.586) | X 0 (-14.043) |
| 03a | text | 19 | X 0 (-6.032) | X 0 (-15.303) | X 0 (-15.553) | X 0 (-17.985) | X 0 (-16.466) |
| 03b | call | 19 | X 0 (+14.714) | X 0 (-1.350) | X 0 (-1.434) | X 0 (-2.501) | X 0 (-1.948) |
| 04a | call | 19 | X 0 (+16.325) | X 0 (+2.376) | X 0 (+1.086) | X 0 (+0.534) | X 0 (+0.497) |
| 04b | text | 19 | X 0 (+0.647) | X 0 (-10.913) | X 0 (-10.389) | X 0 (-10.786) | X 0 (-11.791) |
| 05a | text | 19 | X 0 (+7.731) | X 0 (-11.093) | X 0 (-10.323) | X 0 (-10.405) | X 0 (-9.912) |
| 05b | call | 19 | V 19 (+18.446) | X 0 (-2.860) | X 0 (-2.712) | X 0 (-2.690) | X 0 (-3.055) |
| 06a | call | 19 | X 0 (+13.549) | X 0 (-5.165) | X 0 (-8.536) | X 0 (-4.265) | X 0 (-7.547) |
| 06b | text | 19 | X 0 (-1.352) | X 0 (-21.379) | X 0 (-20.881) | X 0 (-20.570) | X 0 (-21.069) |
| 07a | text | 19 | X 0 (+1.780) | X 0 (-20.659) | X 0 (-21.595) | X 0 (-20.685) | X 0 (-20.584) |
| 07b | call | 19 | X 0 (+16.613) | X 0 (-1.948) | X 0 (-0.995) | X 0 (-0.320) | X 0 (-0.335) |
| 08a | call | 19 | X 0 (+11.068) | X 0 (-8.132) | X 0 (-8.333) | X 0 (-8.308) | X 0 (-9.789) |
| 08b | text | 19 | X 0 (+4.607) | X 0 (-13.451) | X 0 (-11.231) | X 0 (-12.606) | X 0 (-13.246) |
| 09a | text | 19 | X 0 (+0.173) | X 0 (-16.279) | X 0 (-17.625) | X 0 (-15.399) | X 0 (-17.680) |
| 09b | call | 19 | X 0 (+19.403) | X 0 (+7.859) | X 0 (+6.673) | X 0 (+7.280) | X 0 (+6.689) |
| 10a | call | 19 | V 19 (+19.170) | X 0 (+16.428) | X 0 (+15.508) | X 0 (+16.896) | X 0 (+15.947) |
| 10b | text | 19 | X 0 (+12.296) | X 0 (-12.878) | X 0 (-11.967) | X 0 (-13.171) | X 0 (-11.000) |
| 11a | text | 19 | X 0 (+6.316) | X 0 (-8.289) | X 0 (-8.616) | X 0 (-8.931) | X 0 (-8.189) |
| 11b | call | 19 | X 0 (+14.770) | X 0 (+9.942) | X 0 (+9.776) | X 0 (+7.904) | X 0 (+8.352) |
| 12a | text | 19 | X 0 (+0.110) | X 0 (-15.676) | X 0 (-15.152) | X 0 (-15.535) | X 0 (-16.526) |
| 12b | call | 19 | X 0 (+17.115) | X 0 (+10.035) | X 0 (+10.644) | X 0 (+10.484) | X 0 (+11.743) |

## Charge both directions

Each update spans all 120 matrices with matching fixed digests. The ordinary merge keeps 34,996,224 factor bytes and a 430-byte pooled correction. Both self-contained arrays retain the program inside the active matrix bytes. Their decoder also needs shared implementation code, shape information and a 32-byte coefficient table per selected trellis. All three trained code tables together occupy 96 bytes. The two self-contained reverse passes include launching a separate reader, preflight, writing, exporting the numerical adapter and verification.

| Representation | Install (s) | Return (s) | Extra recovery bytes | Changed FP16 words vs ordinary |
| --- | ---: | ---: | ---: | ---: |
| merge | 65.502 | 101.073 | 34,996,654 | 0 |
| binary64 | 225.519 | 133.325 | 0 | 80,546,232 |
| phase16 | 200.983 | 135.776 | 0 | 82,993,750 |

| Code | Preflight (s) | Write (s) | Reader preflight (s) | Reader write (s) | IPC data (s) | Strip bytes | Returned bytes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| binary64 | 115.234 | 109.201 | 75.349 | 56.294 | 0.083 | 148,643 | 34,996,224 |
| phase16 | 102.904 | 96.983 | 77.808 | 56.278 | 0.080 | 148,643 | 34,996,224 |

Paths upcast each projection for multiplication. The largest temporary FP32 projection view was 28,311,552 bytes. Every forward uses all 48 block applications and 240 targeted projection calls. The unmerged path has an extra low-rank branch on each of the 240 calls. Execution includes the full factual panel, 12 paired calls and two repeated records. Wall also charges setup and checks of the installed state. Timings are single CPU observations in a fixed order.

| Path | FP32 factors | Setup (s) | Facts (s) | Histories (s) | Pair p50 (s) | Pair max (s) | Queries (s) | Wall (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 0 | 0.000 | 15.056 | 158.313 | 13.506 | 14.069 | 192.397 | 193.408 |
| unmerged | 69,992,448 | 0.004 | 13.621 | 160.157 | 13.760 | 14.409 | 192.987 | 194.015 |
| merge | 0 | 0.000 | 13.199 | 158.870 | 13.619 | 14.178 | 190.729 | 191.745 |
| binary64 | 0 | 0.000 | 13.395 | 157.722 | 13.407 | 14.161 | 189.916 | 190.923 |
| phase16 | 0 | 0.000 | 13.274 | 157.459 | 13.559 | 14.056 | 189.680 | 190.693 |

Setup took 8.17 s and reading the public adapter took 0.93 s. The in-place projection allocation was 1,245,708,288 bytes. Total elapsed time was 1858.83 s. The sum of parent and largest reader high-water memory was 40,361,320,448 bytes, counting the shared array in each process.

Unmerged positive control = False. Phase alone passes fidelity = False. Both final replay logit digests and the starting projection root matched. No public regression result opens blind evaluation.
