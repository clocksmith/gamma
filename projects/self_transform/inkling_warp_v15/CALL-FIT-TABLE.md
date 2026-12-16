# Choosing among output corrections using the 64 validation requests

| Program | Bytes | Epoch | Loss | Correct decisions /422 | Copied tokens /143 | Fit s |
|---|---:|---:|---:|---:|---:|---:|
| base | 0 | 0 | 0.80825 | 340 | 138 | 0.00 |
| plain | 14,825 | 2 | 0.49301 | 359 | 135 | 1.51 |
| values | 14,825 | 2 | 0.50942 | 352 | 135 | 1.06 |
| context | 16,139 | 1 | 0.58539 | 344 | 130 | 1.13 |
| focused | 16,139 | 2 | 0.53646 | 354 | 135 | 1.04 |

Shared capture 692.23 s, 16,148,995 bytes retained for fitting.
Total 775.75 s, peak 20,825,304 KiB.
These are individual decisions given correct earlier tokens. Complete calls use free generation.
