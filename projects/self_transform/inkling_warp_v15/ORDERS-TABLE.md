# Replicating the pre-sigmoid offsets

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| logit2 | 15 | 15 | 14 | 1 | 1 | 9 |
| logit3 | 14 | 14 | 15 | 1 | 2 | 7 |

| Arm | Step | Order gain | Mixture gain | Selected loss | Fit + select + evaluate s |
|---|---:|---:|---:|---:|---:|
| logit2 | 16 | 1.5 | 1.5 | 0.174477 | 699.70 |
| logit3 | 16 | 1.5 | 1.5 | 0.176220 | 695.41 |

Across the three orders, native [15, 15, 14] and facts [15, 14, 15]. Robustness screen failed.

Two additional orders took 1425.37 s, peak 29,661,416 KiB.
