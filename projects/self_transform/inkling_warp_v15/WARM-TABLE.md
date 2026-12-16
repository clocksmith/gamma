# Restored example and specialist histories

| Method | Prefix tokens | KV B | KV plus loop B | Metadata B | Preparation ms | Save ms | Facts kept |
|---|---:|---:|---:|---:|---:|---:|---:|
| timed | 18 | 3,538,944 | 7,372,800 | 104 | 1257.00 | 2.40 | 15/15 |
| fresh | 18 | 3,538,944 | 7,372,800 | 104 | 1166.66 | 1.95 | 15/15 |
| shots | 448 | 88,080,384 | 91,914,240 | 1824 | 16362.26 | 6.19 | 15/15 |

Model load 63.933 s. Peak tracked GPU buffers 13,514,575,184 B. Maximum sampled RSS 9,697,673,216 B. Base, active and restored fact logits match their respective full-input runs.

| Method | Native | Same texts as cold | Same complete logit traces as cold | Mean first ms | Attach ms | Restore ms | Tail ms | Cleanup ms | 16 requests s | Worst ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| timed | 16/16 | 16/16 | 0/16 | 2437.31 | 0.70 | 1.55 | 9172.00 | 0.85 | 185.762 | 14669.62 |
| fresh | 16/16 | 15/16 | 0/16 | 2416.36 | 0.50 | 1.76 | 9416.51 | 0.85 | 189.340 | 14597.84 |
| shots | 16/16 | 16/16 | 16/16 | 2531.63 | 0.00 | 2.60 | 9082.33 | 0.38 | 185.829 | 14533.08 |

| Method | Forward s | Reverse s | Median absolute repeat change % | Upload GB per 16 | Peer engine ms, both rounds |
|---|---:|---:|---:|---:|---:|
| timed | 187.664 | 183.861 | 2.09 | 354.015 | 0.00 |
| fresh | 191.455 | 187.224 | 3.00 | 359.743 | 0.00 |
| shots | 188.123 | 183.536 | 2.75 | 360.790 | 0.00 |

Paired per-request savings, percentile intervals over these 16 cases. Positive favors the scheduled edit.

- Against shots +0.036% [-1.453, +1.464].
- Against fresh +1.889% [+0.247, +3.816].

Fresh update and validation time 357.354 s. Earlier scheduled edit training excluded. Sums include reassignment and cleanup per request. No cold preparation in warm totals.

No clean five percent lead over both controls on this screen.
