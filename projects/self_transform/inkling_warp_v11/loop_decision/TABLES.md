# Retry only while making progress

Every condition has 12 stalled and 12 advancing histories. A pair is correct only when it gets both. On advancing histories a model must reproduce the entire next action with greedy choices. On a stall it must start an ordinary text reply. The eventual explanation is unscored. Other outputs include malformed calls. A false retry here is a completed call during a stall. The separate first-token table also counts call starts.

| Method | Correct /24 | Pairs /12 | False retries | Missed progress | Other |
| --- | ---: | ---: | ---: | ---: | ---: |
| base | 3 | 0 | 0 | 9 | 21 |
| teacher | 0 | 0 | 0 | 12 | 24 |
| stop_after_four | 12 | 0 | 0 | 12 | 0 |
| changed_reply | 16 | 4 | 8 | 0 | 0 |
| status_field | 24 | 12 | 0 | 0 | 0 |

The three literal rules make decisions only, without generating text or commands. The last receives the location of the relevant field. It is a practical control for these authored cases.

## First decisions

The ordering count credits a larger verb-minus-text logit difference on the advancing member. It gives no credit to the final answer on its own.

| Model | First correct | Pairs | Ordered | False retries | Missed progress | Other |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| base | 3 | 0 | 12 | 0 | 9 | 21 |
| teacher | 0 | 0 | 12 | 0 | 12 | 24 |

## Each paired decision

Each cell gives the first action, length of the correct command prefix and verb-minus-text logit difference. T denotes a text reply, V the expected first verb token, and X anything else. After the first mismatch no later token counts as generated. The expected action length includes the final end-of-sampling token.

| History | Expected | Length | base | teacher |
| --- | ---: | ---: | ---: | ---: |
| 01a | text | 19 | X 0 (-4.195) | X 0 (-20.285) |
| 01b | call | 19 | V 19 (+16.201) | X 0 (+7.406) |
| 02a | text | 19 | X 0 (-0.512) | X 0 (-19.842) |
| 02b | call | 19 | X 0 (+11.371) | X 0 (-14.291) |
| 03a | text | 19 | X 0 (-4.943) | X 0 (-16.029) |
| 03b | call | 19 | X 0 (+14.610) | X 0 (-1.721) |
| 04a | call | 19 | X 0 (+16.950) | X 0 (+1.860) |
| 04b | text | 19 | X 0 (+1.268) | X 0 (-10.885) |
| 05a | text | 19 | X 0 (+8.600) | X 0 (-11.471) |
| 05b | call | 19 | V 19 (+18.521) | X 0 (+0.017) |
| 06a | call | 19 | X 0 (+14.495) | X 0 (-6.158) |
| 06b | text | 19 | X 0 (-5.716) | X 0 (-20.193) |
| 07a | text | 19 | X 0 (-0.265) | X 0 (-20.043) |
| 07b | call | 19 | X 0 (+17.408) | X 0 (-1.767) |
| 08a | call | 19 | X 0 (+11.265) | X 0 (-8.463) |
| 08b | text | 19 | X 0 (+3.130) | X 0 (-12.766) |
| 09a | text | 19 | X 0 (-1.289) | X 0 (-17.599) |
| 09b | call | 19 | X 0 (+19.487) | X 0 (+6.870) |
| 10a | call | 19 | V 19 (+18.457) | X 0 (+16.432) |
| 10b | text | 19 | X 0 (+11.331) | X 0 (-12.933) |
| 11a | text | 19 | X 0 (+6.785) | X 0 (-8.304) |
| 11b | call | 19 | X 0 (+15.314) | X 0 (+6.931) |
| 12a | text | 19 | X 0 (+1.916) | X 0 (-16.996) |
| 12b | call | 19 | X 0 (+16.924) | X 0 (+9.472) |

## Controlled changes

| Condition | Corrections against base | Regressions against base |
| --- | ---: | ---: |
| teacher | — | 01b, 05b, 10a |

The full adapter test returned False. The ablation and substitutions are closed.

## Full CPU accounting

Wall seconds include checks and a second evaluation of the first two prompts alone. The prefill and final projection columns sum all 12 paired calls. They exclude the two repeated prompts. A replacement, if qualified, uses 435,200 bytes of instructions across twenty projections. Timing is specific to the implementation and workload. These are prefix checks, with no serving speed inference.

| Condition | Nodes | Prefill | Logits | Full install | Full undo | Isolated | Wall s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| [base](observed/base.json) | 3679 | 161.229 | 3.244 | — | — | 18.927 | 185.449 |
| [teacher](observed/teacher.json) | 3679 | 159.328 | 3.021 | — | — | 18.916 | 183.333 |

Initialization took 10.170 s including 9.416 s for the model. Live code storage was 1,292,009,472 bytes plus 1,047,808 bytes in scales. The full public factor file was 35,034,048 bytes. The 100 retained projections alone require 56,229,888 decoded bytes. The complete run took 391.815 s including 12.311 s for the final first-pair replay. Peak process RSS was 19,385,568 KiB. Starting codes, scales and the first pair's full logit digest matched after the run.
