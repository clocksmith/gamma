# What survived the change of prompts?

**The radius-dependent turn missed the test.** It approximated the public adapter responses more closely than a same-size four-bit rank-eight approximation on all nine releases. The simpler calibrated code without a head transform had less error on seven of nine. Allowing each release its strongest control, only one of seven publisher groups favored the proposed turn. No independent evidence of better answers follows.

[All errors, costs and passes](TABLES.doc.jsonl) · [Test fixed before acquisition](PLAN.doc.jsonl) · [Selection](measured/selection.json) · [Independent calculation](score_response.py) · [Reproduction](REPLAY.doc.jsonl)

## What we fitted

A LoRA changes an internal projection by a matrix T. When the projection receives inputs X the change it contributes is TXᵀ. We recorded those actual inputs during full unmerged execution on one Inkling 2 Mini CPU model. Every recurrent visit counts. All twelve prior distributions checked by digest reproduced. We fitted each approximation D on sixteen neutral questions. The comparison uses the error in DXᵀ versus TXᵀ on sixteen different parcel prompts, keeping the adapter's own X fixed. The modified response is never fed back into the next layer in this study.

Ten programs fit each of 63 matrices. The choice among the three paired functions used calibration response error on the three previously studied layers only. The turn depending on squared radius won with 5.138%, followed by alternating sine shears at 5.147% and ordinary phase rotation at 5.151%. The program fixed the selection and all 630 packets before reading the other inputs. The [public commitment](https://github.com/clocksmith/gamma/tree/102cfb73695dc848a7f3148eaad0a07162a1eb29/projects/self_transform/inkling_warp_v11/phase_response/measured) was pushed while transfer replay was underway. These are known prompts and known public adapters, with four additional projection sites.

| Approximation | Parcel response error | Weight error |
|---|---:|---:|
| Rank eight, four bits | 13.769% | 38.216% |
| Rank four, signed bytes | 6.626% | 45.600% |
| Earlier weight-only phase code | 6.990% | 31.655% |
| Full-rate response fit without a head transform | **6.053%** | 32.186% |
| Ordinary phase turn | 6.107% | 32.392% |
| Turn by radius | 6.100% | 32.436% |
| Alternating sine shears | 6.110% | 32.490% |
| Full uncompressed LoRA merged on the grid | 0.314% | 2.358% |

The first seven entries each use 21,760 bytes per projection. Geometric means summarize nine releases, pooling squared errors and target energies over layers 5, 12, 15 and 21 within each release. The unmerged teacher is the zero-error reference. The last row is a higher-storage control. Even a weight error above 30% need not produce the same percentage of response error. The two metrics can reverse a comparison.

## Where the method lost

For Hermes, the signed-byte rank-four approximation achieved 1.754% response error while the selected turn gave 2.973%. AntiLoop had an even larger ratio. Only the URL adapter beat its own strongest eligible comparator (9.319% versus 9.376%). Geometric means of the seven publisher ratios were **1.2382** for response and **0.8461** for weight. The response target was at most 0.95 with all groups improving. Weight had to be at most 1.05. The rotation was active in 16,843 of 19,608 blocks. Its failure cannot be explained by every angle staying zero.

Every adaptive method had access to the same finite scalar, vector and phase alphabets. Spending a byte per block on rotations or other shape choices displaced a unit of coefficient precision. The full-rate control used that storage directly. Both the full-rate solver and the selected turn improved on the earlier weight-only phase method on all nine releases. Response calibration, rate allocation and the fitting algorithm changed together. The separate nonlinear benefit was not established.

All 1,260 application and inverse checks restored the starting row codes and scales, including repeat deployments for the shifted prompts. All 81 overlapping deployed hashes agreed with the earlier study. Each candidate transforms the **factors** before a single rounded addition to the actual integer weights. The inverse uses the same coefficients and no saved original matrix. The checks recover the Q16 representation only. The [cost table](TABLES.doc.jsonl) includes setup, shared data, temporary arrays and verification. It is a numerical comparison one projection at a time. Neither training the full specialist nor beating the original LoRA at its job was tested here.
