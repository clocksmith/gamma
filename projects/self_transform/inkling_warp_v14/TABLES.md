# ST14 | Tables reconstructed from receipts

Four examples reached 16/16 on development. A comparison that must beat prompting cannot qualify on this set. The [direct fits](#direct-task-updates-across-96-sites) show which edits learned complete answers. The [fresh process](#fresh-process-with-saved-packets) checked reproducibility.

## Synthetic test on L11

Mean classification loss plus squared retention drift. A refused fit receives no score. Lower is better.

| Method | Key | Router |
|---|---:|---:|
| q2_post | 18.0927 | 62.4518 |
| q2 | 6.1598 | 6.5723 |
| rank1 | 4.1242 | 5.3973 |
| vera | 1.9969 | 3.9920 |
| wave_post23 | 4.1624 | 4.2559 |
| wave_post38 | 1.7310 | 2.5593 |
| wave | 1.7479 | 2.5385 |
| real | 2 refused | 3.4227 |

## Switching on 96 sites

The 290,193,408 words use 580,386,816 bytes at BF16 and 1,160,773,632 bytes in the active FP32 representation. Packet A skipped 117,654 pairs. The same 100 switches supply both sets of times. Full readback hashes the active FP32 buffer. The ten removals are a subset of those switches.

P90 uses the sample at rank ⌈0.90n⌉ with ranks starting at one. Times are milliseconds.

| Changes | Median | P90 | Max | With SHA median | With SHA P90 | With SHA max |
|---|---:|---:|---:|---:|---:|---:|
| All 100 | 927.85 | 2859.43 | 4090.99 | 1405.81 | 3333.67 | 4561.17 |
| 10 ABC to BC changes | 3995.14 | 4084.62 | 4090.99 | 4474.81 | 4560.48 | 4561.17 |

## Conditional responses to the teacher inputs

Squared error divided by teacher response energy, then averaged over sites. Zero update scores 1. Validation selected checkpoints, so these diagnostics are optimistic.

| Arm | Q | K | V | All | Per-site wins over wave |
|---|---:|---:|---:|---:|---:|
| wave | 0.959778 | 0.945837 | 0.952737 | 0.952784 | — |
| q2 | 1.001861 | 0.990198 | 1.006107 | 0.999389 | 6 |
| vera | 0.956811 | 0.937970 | 0.948026 | 0.947602 | 29 |
| real | 0.956638 | 0.946792 | 0.956128 | 0.953186 | 28 |
| rank1 | 0.973250 | 0.969932 | 0.980128 | 0.974437 | 15 |
| columns | 0.991483 | 0.976099 | 0.980124 | 0.982569 | 11 |
| fixed | 0.959845 | 0.945860 | 0.953146 | 0.952950 | 41 |
| canonical | 0.959259 | 0.949198 | 0.955726 | 0.954728 | 32 |
| structured | 0.957850 | 0.944136 | 0.960363 | 0.954117 | 33 |
| entries | 0.961754 | 0.945896 | 0.955660 | 0.954436 | 32 |
| gaussian | 0.958461 | 0.948076 | 0.957587 | 0.954708 | 34 |

## Full generation on the development prompts

Every native success terminated in 96 tokens or fewer and passed all 324 input pairs. The translator is tried only when the native parser rejects the answer. Changed counts compare text hashes against base. The unedited model is the reference for factual checks. Four examples changed only the task context. Elapsed times include prefill and decoding.

| Method | Native /16 | With translator /16 | Changed /16 | Kept /15 | Tokens | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| teacher | 15 | 15 | 16 | 15 | 691 | 132.7 |
| base | 0 | 9 | 0 | 15 | 624 | 112.8 |
| shots | 16 | 16 | 16 | — | 656 | 196.6 |
| wave | 0 | 8 | 5 | 15 | 606 | 116.1 |
| q2 | 0 | 9 | 1 | 15 | 623 | 122.0 |
| vera | 0 | 9 | 3 | 15 | 621 | 139.8 |
| real | 0 | 9 | 0 | 15 | 624 | 122.8 |
| rank1 | 0 | 8 | 1 | 15 | 620 | 116.1 |
| columns | 0 | 10 | 4 | 15 | 602 | 119.5 |
| fixed | 0 | 9 | 4 | 15 | 597 | 109.4 |
| canonical | 0 | 9 | 4 | 15 | 604 | 117.5 |
| qkv | 0 | 6 | 8 | 15 | 668 | 130.7 |
| rest | 15 | 15 | 16 | 15 | 691 | 123.9 |
| attention | 0 | 0 | 16 | 15 | 869 | 151.3 |

Removing all 72 Q/K/V updates changed 1 of 16 texts (star). Every pass and failure was preserved. All attention updates together exclude both the expert and vocabulary updates. This comparison cannot separate those last two contributions.

## Effects of reloading the packets

Error is measured after installation on the same validation inputs. The top-four column is the mean fraction of the response change in the first four singular directions on 64 common probe rows. This does not give the full rank of the weight change. Times exclude separate hash checks. VeRA regenerates its bases and removes the hook on exit.

| Arm | Error | Top four | Install ms | Undo ms | Active factual logit RMS change |
|---|---:|---:|---:|---:|---:|
| wave | 0.952787 | 13.27% | 661.5 | 715.3 | 0.3537 |
| q2 | 0.999367 | 99.55% | 321.5 | 326.2 | 0.4596 |
| vera | 0.947602 | 13.16% | 1792.8 | 0.3 | 0.4406 |
| real | 0.953232 | 13.94% | 917.3 | 929.5 | 0.3711 |
| rank1 | 0.974436 | 99.51% | 221.6 | 220.4 | 0.4043 |
| columns | 0.982588 | 11.42% | 680.8 | 735.3 | 0.5003 |
| fixed | 0.952957 | 13.30% | 676.3 | 714.0 | 0.4342 |
| canonical | 0.954756 | 13.52% | 677.4 | 715.0 | 0.5064 |

The raw wave has the following results by projection.

* Queries have 24 distinct probe hashes and a rank ceiling of 2,270 from zero factors.
* Keys have 24 distinct probe hashes and a rank ceiling of 1,012 from zero factors.
* Values have 24 distinct probe hashes and a rank ceiling of 1,017 from zero factors.

The validation probe panel occupied 111,083,520 bytes. VeRA used 2,662,440,960 bytes for expanded bases and coefficients. The peak resident size over the sequential run was 24,676,788 KiB. This last figure includes the model and diagnostics. It cannot isolate individual arms.

## How much could rescaling one response recover?

This is a post hoc calculation on four validation requests. For each of 72 matrices, flatten the installed response change R and teacher change T. The log gives p = ‖R‖²/‖T‖² and e = ‖R−T‖²/‖T‖². The cosine is (1+p−e)/(2√p). The best possible error reduction among real multiples of R is the squared cosine. This grants access to the target at every site. It holds response directions fixed, ignores rounding in a hypothetical multiplier and makes no prediction about generation. Entries are reconstructed from FP32 summaries and averaged equally across matrices.

| Arm | Mean cosine | Fitted reduction | Best rescaling | Additional points |
|---|---:|---:|---:|---:|
| wave | 0.1862 | 4.72% | 4.92% | 0.202 |
| q2 | 0.0584 | 0.06% | 1.09% | 1.028 |
| vera | 0.1835 | 5.24% | 5.44% | 0.198 |
| real | 0.1755 | 4.68% | 4.86% | 0.187 |
| rank1 | 0.0853 | 2.56% | 3.06% | 0.502 |
| columns | 0.0954 | 1.74% | 1.82% | 0.075 |
| fixed | 0.1861 | 4.70% | 4.90% | 0.199 |
| canonical | 0.1802 | 4.52% | 4.70% | 0.173 |

## Local repeatability

The same four validation cases select the checkpoint for each fit. Only initialization and minibatch order vary. Smaller errors are better.

| Method | 1407 | 1408 | 1409 | 1410 | 1411 | Mean | Wins over wave |
|---|---:|---:|---:|---:|---:|---:|---:|
| wave | 0.952787 | 0.953829 | 0.953669 | 0.952749 | 0.953047 | 0.953216 | — |
| real | 0.953232 | 0.952197 | 0.953139 | 0.953350 | 0.952000 | 0.952784 | 3 |
| structured | 0.954130 | 0.953348 | 0.954058 | 0.952900 | 0.954309 | 0.953749 | 1 |
| entries | 0.954449 | 0.954384 | 0.954032 | 0.952617 | 0.953306 | 0.953758 | 1 |
| gaussian | 0.954709 | 0.953484 | 0.952935 | 0.951718 | 0.953514 | 0.953272 | 3 |
| vera | 0.947602 | 0.946430 | 0.946590 | 0.947252 | 0.947991 | 0.947173 | 5 |

At seed 1407 the errors from the two rounded lifts agreed with their installed versions at all 72 sites. For VeRA the local run uses the contribution directly. The installed run adds it to the original output before subtracting that output. The largest observed error difference was 1.19e-07.


Mean validation energy in the leading four singular directions of the teacher response at each site.

* Queries average 98.77%.
* Keys average 92.59%.
* Values average 97.84%.

## Earlier four-task development run

On 128 requests the two ranks both succeeded on 23. Rank 4 alone succeeded on 4 and rank 32 alone on 15. Both missed 86. The union of the five archived sets of correct answers has 48 elements. This counts complete outputs and never combines fragments of different answers.


## Vocabulary intervention on the original 32 development calls

The 16 intents and 19 slots come from fitting answers. The slot list covers every needed name on 31 of the 32 requests. Original repeats the same prompt in new batches. Values must be in order. Suffix counts require the exact sequence of argument names and values. Whole calls include the intent as well. Ended counts outputs that emitted the stop token. The original call grader checks the stripped string.

| Model | List | Valid intent | Right intent | Values | Suffix | Whole | Ended |
|---|---|---:|---:|---:|---:|---:|---:|
| base | original | 0 | 0 | 5 | 0 | 0 | 32 |
| base | intents | 32 | 31 | 6 | 0 | 0 | 32 |
| base | slots | 0 | 0 | 10 | 10 | 0 | 32 |
| base | both | 32 | 30 | 14 | 9 | 9 | 32 |
| lora_r32_fp32 | original | 4 | 4 | 14 | 5 | 0 | 32 |
| lora_r32_fp32 | intents | 32 | 25 | 13 | 2 | 1 | 31 |
| lora_r32_fp32 | slots | 1 | 1 | 5 | 4 | 1 | 27 |
| lora_r32_fp32 | both | 32 | 23 | 11 | 5 | 5 | 32 |
| lora_r4_2b | original | 2 | 2 | 13 | 4 | 0 | 31 |
| lora_r4_2b | intents | 32 | 23 | 12 | 1 | 1 | 30 |
| lora_r4_2b | slots | 1 | 1 | 11 | 6 | 0 | 32 |
| lora_r4_2b | both | 32 | 24 | 13 | 8 | 6 | 32 |

Number of original-prompt token streams differing from the archived generation.

* base had 0 changed streams.
* lora_r32_fp32 had 0 changed streams.
* lora_r4_2b had 0 changed streams.

Paired outcomes with both lists on the same requests.

| Adapter | Both | Base only | Adapter only | Neither |
|---|---:|---:|---:|---:|
| lora_r4_2b | 4 | 5 | 2 | 21 |
| lora_r32_fp32 | 2 | 7 | 3 | 20 |

Of 32 requests, 19 failed under all 12 combinations of model and vocabulary.

Rank-32 factual losses by site. Only means that one update was present. Omit means that only that update was removed.

| Site | Only | Omit |
|---|---|---|
| L7 key | none | keep-00, keep-11 |
| L13 key | none | keep-06, keep-11 |
| L15 value | keep-00 | keep-11 |
| L23 value | keep-11 | keep-00, keep-11 |
| L14 router | none | keep-11 |

## Direct task updates across 96 sites

The two validation losses correspond to the first and second passes over training. The minimum selects the packet. No factual answer was used for selection.

| Arm | Loss 8 | Loss 16 | Selected | Nonzero gains | Native /16 | With translator /16 | Kept /15 |
|---|---:|---:|---:|---:|---:|---:|---:|
| wave | 0.4183 | 0.2672 | 16 | 96 | 1 | 3 | 15 |
| q2 | 0.4645 | 0.3897 | 16 | 96 | 0 | 10 | 15 |
| real | 0.4123 | 0.2735 | 16 | 96 | 1 | 3 | 15 |
| rank1 | 0.3115 | 0.1549 | 16 | 96 | 15 | 15 | 15 |
| vera | 0.4277 | 0.2776 | 16 | 96 | 0 | 1 | 15 |

The sine and clipped linear edits differed on 8 output texts. Native success differed on 0 requests. Success with translation differed on 0.

Paired against the unedited model with the translator. Names refer to development IDs. New native solutions must also have defeated this outside control. Gained and lost count solutions with translation available on both sides.

| Arm | Native passes | New native passes | Gained | Lost |
|---|---|---|---:|---:|
| wave | levels | none | 0 | 6 |
| q2 | none | none | 1 | 0 |
| real | levels | none | 0 | 6 |
| rank1 | amber, boulder, brush, cliff, cloud, cotton, field, levels, meter, park, scale, signal, studio, wagon, yacht | boulder, cliff, cloud, field, park, scale | 6 | 0 |
| vera | none | none | 0 | 8 |

The rank-one edit and public specialist passed 14 native requests in common. Only rank one passed studio in this pair. Only the specialist passed star. Their texts were identical on 13 requests.

Direct run costs on six CPU threads. Update times cover the 16 recorded training steps. Decode includes prefill. Install and removal exclude separate checks. None is a matched lifecycle measurement. All five methods shared one process.

| Arm | Training steps (s) | Install (ms) | Generation (s) | Remove (ms) |
|---|---:|---:|---:|---:|
| wave | 358.1 | 690.8 | 120.5 | 714.6 |
| q2 | 338.4 | 329.4 | 106.5 | 308.2 |
| real | 363.1 | 910.7 | 120.2 | 901.8 |
| rank1 | 335.6 | 231.2 | 110.3 | 201.9 |
| vera | 355.9 | 70.4 | 149.4 | 0.0 |

The highest recorded resident size across training steps was 36,399,608 KiB. During evaluation the VeRA arm used 3,228,905,472 extra bytes in expanded factors and gates.

## Fresh process with saved packets

The same 16 development inputs were replayed without the teacher or training state. Compare complete prediction-file hashes and the hashes of generated token IDs in each batch. Include the active probe logits, base logits after removal and whole-model checks.

| Arm | Identical predictions | Identical token batches | Factual logits | Baseline restored |
|---|---|---:|---|---|
| base | 16 | 2 | exact | yes |
| wave | 16 | 2 | exact | yes |
| rank1 | 16 | 2 | exact | yes |
