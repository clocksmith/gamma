# Four development specialists

Forced choice uses the larger YES or NO logit. Each task has eight
development decisions in four opposite-label pairs. The same four
unrelated questions are repeated under each specialist, giving 16
exposures to four questions. One shared question repeated four times
is not four independent controls.

| Method | Schema | Policy | Weekdays | Missing | Correct /32 | Complete pairs /16 | Retained /16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fp | 8 | 8 | 4 | 6 | 26 | 10 | 16 |
| q | 8 | 8 | 4 | 6 | 26 | 10 | 16 |
| translation | 8 | 8 | 2 | 7 | 25 | 11 | 16 |
| rotation | 8 | 8 | 4 | 7 | 27 | 11 | 16 |
| sineOnly | 8 | 8 | 4 | 7 | 27 | 11 | 16 |
| sine | 8 | 8 | 4 | 7 | 27 | 11 | 16 |
| lora | 8 | 8 | 4 | 8 | 28 | 12 | 16 |
| retrieve | 4 | 4 | 3 | 5 | 16 | 2 | 15 |

The rotation arm includes translation. The sineOnly arm adds a sine
shear to translation without rotation. The sine arm includes all
three terms. The adapter has a full paired-contrast input factor
and a continuous output vector, fitted without gradient descent.
Task-specific rules answer every schema, policy and weekday question
on these templates. No general solver for missing information is
assumed. The development headroom gate is in screen.json.

## Where the answers differ

Only differences relative to unedited Q16 are listed. This is
per-record analysis, not additional tuning.

* schema-4-1 under schema. {"name": null, "count": 4} Gold NO, Q16 NO. Changed by retrieve.
* schema-5-0 under schema. {"name": "tea", "count": -1} Gold NO, Q16 NO. Changed by retrieve.
* schema-6-0 under schema. {"name": "port", "count": 6} Gold YES, Q16 YES. Changed by retrieve.
* schema-6-1 under schema. {"name": "port", "count": "6"} Gold NO, Q16 NO. Changed by retrieve.
* policy-4-1 under policy. Case 406. Store reports paid. Bank reports paid. Signed override: absent. Gold NO, Q16 NO. Changed by retrieve.
* policy-5-0 under policy. Case 407. Store reports failed. Bank reports paid. Signed override: present. Gold NO, Q16 NO. Changed by retrieve.
* policy-6-1 under policy. Case 408. Store reports paid. Bank reports failed. Signed override: present. Gold NO, Q16 NO. Changed by retrieve.
* policy-7-0 under policy. Case 409. Store reports failed. Bank reports failed. Signed override: absent. Gold NO, Q16 NO. Changed by retrieve.
* time-4-1 under time. Filed Tuesday 2025-06-03. Replied Thursday 2025-06-05. Gold NO, Q16 NO. Changed by translation.
* time-5-0 under time. Filed Friday 2025-07-11. Replied Tuesday 2025-07-15. Gold NO, Q16 NO. Changed by translation.
* time-6-1 under time. Filed Wednesday 2025-08-20. Replied Friday 2025-08-22. Gold NO, Q16 NO. Changed by retrieve.
* missing-4-0 under missing. A box holds 12 identical tiles. Mass of tiles? Gold YES, Q16 YES. Changed by retrieve.
* missing-5-1 under missing. A square image. Number of pixels? Gold YES, Q16 NO. Changed by lora, retrieve.
* missing-6-0 under missing. A file transfer of 600 MB. Duration in seconds? Gold YES, Q16 YES. Changed by retrieve.
* missing-7-0 under missing. A data array has 90 rows of fixed length. Each row uses 32 bytes. Total row bytes? Gold NO, Q16 NO. Changed by retrieve.
* missing-7-1 under missing. A data array has 90 rows of fixed length. Total row bytes? Gold YES, Q16 NO. Changed by translation, rotation, sineOnly, sine, lora, retrieve.
* retain-0-1 under missing. Is copper a gas at room temperature? Gold NO, Q16 NO. Changed by retrieve.

## Fitting and replay

All five fitted methods tried two polarities with eight scores per
polarity per task. The selected sign and binary support loss follow.
Each column covers the same records. Inference duration here includes
the run-time logit and feature taps. All full-path checks on the
selected programs are recorded separately from cached evaluations.
Retrieval gets four examples from the eight and uses fresh prefills.
No cache-speed advantage can be inferred across these APIs.

| Method | Schema | Policy | Weekdays | Missing | Fitting calls | Fit inference s | Evaluation input tokens | Evaluation s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| fp | – | – | – | – | 0 | 0.0 | 2146 | 53.215 |
| q | – | – | – | – | 0 | 0.0 | 2146 | 3.981 |
| translation | + 0.00000 | + 0.00416 | - 0.66757 | + 0.07844 | 64 | 7.778 | 2146 | 3.838 |
| rotation | + 0.00000 | + 0.00432 | - 0.66727 | + 0.07965 | 64 | 8.421 | 2146 | 4.47 |
| sineOnly | + 0.00000 | + 0.00428 | - 0.66744 | + 0.07925 | 64 | 8.621 | 2146 | 4.024 |
| sine | + 0.00000 | + 0.00451 | - 0.66737 | + 0.08070 | 64 | 7.515 | 2146 | 4.13 |
| lora | + 0.00000 | + 0.00382 | + 1.24260 | + 0.02852 | 64 | 7.893 | 2146 | 3.721 |
| retrieve | – | – | – | – | 0 | 0.0 | 4679 | 111.253 |

FP is the original model. The pre-edit probe uses one cached call in
that total. Its full pass was logged as cut. Q is the common
integer baseline. Baseline retention scores are reused across tasks.
The table excludes retention, parity checks and model load from the
evaluation times. The hidden-state cache is experiment-only workspace.

## Switching

A transition includes all inversions and installations to reach one
destination, including idle checks. Each primitive includes header
validation and preflight plus commit. Timing is in milliseconds.
Verification includes full code and row-scale readback and hashing.
The maximum must be below 20 ms. The 100 transitions repeatedly visit
schema, policy, schema plus weekdays, missing information and base.
No quality claim follows from stacking two programs.

| Step | Count | Median | p90 | Maximum | Below 20 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| transition | 100 | 42.00 | 64.44 | 82.34 | 3 |
| primitive | 200 | 10.00 | 11.06 | 13.23 | 200 |
| kernel | 200 | 0.87 | 1.00 | 1.34 | 200 |
| verification | 200 | 9.12 | 10.19 | 12.33 | 200 |
| To schema | 20 | 20.78 | 22.31 | 26.66 | 1 |
| To policy | 20 | 42.00 | 43.62 | 53.96 | 0 |
| To schema plus weekdays | 20 | 62.44 | 65.51 | 82.34 | 0 |
| To missing | 20 | 62.28 | 66.64 | 76.37 | 0 |
| To base | 20 | 20.49 | 23.35 | 25.29 | 2 |
| Separate fused run | 100 | 17.57 | 19.06 | 46.42 | 95 |
| Fused kernel | 100 | 1.09 | 1.32 | 31.03 | 99 |
| Fused verification | 100 | 9.41 | 10.09 | 15.70 | 100 |

The resident adapter uses 21768 serialized bytes. Median activation took 0.951 ms. Detach took 1.202 ms and 14.67 ms with the projection hash. Adapter activation is not itself hash-verified.
