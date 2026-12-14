# Counts and sensitivity by source domain

Each column after N is a correct count. Best 8 is the best result of the eight original primary controls within the given domain, with knowledge of all its answers. Ranks 8 and 64 refer to the FP32 adapters trained from the regression solution. Rank 15 uses four bits. See the [method names](../bithead/METHOD.md) and the [complete comparison](../route/TABLES.md).

| Domain | N | BF01 | FQ01 | Best 8 | Rank 8 | Rank 15 | Rank 64 | External E8 | Binary | Ridge |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| auto and commute | 112 | 110 | 111 | 100 | 100 | 100 | 108 | 111 | 111 | 111 |
| banking | 144 | 136 | 137 | 102 | 101 | 107 | 139 | 139 | 137 | 140 |
| credit cards | 144 | 133 | 139 | 104 | 104 | 119 | 132 | 139 | 138 | 138 |
| home | 32 | 32 | 32 | 23 | 23 | 29 | 32 | 32 | 32 | 32 |
| kitchen and dining | 96 | 94 | 91 | 73 | 73 | 79 | 91 | 92 | 95 | 94 |
| meta | 80 | 78 | 77 | 61 | 61 | 60 | 76 | 76 | 77 | 76 |
| small talk | 96 | 95 | 95 | 93 | 93 | 92 | 95 | 95 | 95 | 95 |
| travel | 112 | 102 | 108 | 94 | 94 | 102 | 104 | 106 | 103 | 107 |
| utility | 128 | 128 | 128 | 118 | 118 | 120 | 128 | 128 | 128 | 128 |
| work | 80 | 75 | 76 | 62 | 61 | 65 | 76 | 76 | 75 | 77 |
| Total | 1024 | 983 | 994 | 830 | 828 | 873 | 981 | 994 | 991 | 998 |

## One sign per domain

Rates are percentage-point differences. Requests keeps the original mix. Equal weights gives each domain a tenth of the total. The next column gives domains won / tied / lost. The probability uses one Holm family of 16 for the primary comparisons only. Min to max is the range over all mixtures holding the empirical mix within each domain fixed. Omit one is the range obtained by dropping a single domain at a time with equal weights per remaining request.

### BF01 minus comparator

| Other arm | Requests | Equal weights | W / T / L | Adjusted p | Min to max | Omit one |
|---|---:|---:|---:|---:|---:|---:|
| adam4 | +85.74 | +87.27 | 10 / 0 / 0 | 0.015625 | +60.71 to +100.00 | +84.32 to +88.82 |
| adam8 | +64.45 | +66.43 | 10 / 0 / 0 | 0.015625 | +37.50 to +81.25 | +62.27 to +67.76 |
| warm4 | +38.09 | +37.44 | 10 / 0 / 0 | 0.015625 | +21.88 to +49.31 | +36.25 to +39.76 |
| warm8 | +15.14 | +15.92 | 10 / 0 / 0 | 0.015625 | +2.08 to +28.12 | +13.64 to +16.49 |
| rr4 | +92.97 | +93.48 | 10 / 0 / 0 | 0.015625 | +88.39 to +100.00 | +92.63 to +93.53 |
| rr8 | +85.35 | +84.47 | 10 / 0 / 0 | 0.015625 | +71.88 to +97.50 | +84.32 to +86.29 |
| half4 | +38.09 | +37.44 | 10 / 0 / 0 | 0.015625 | +21.88 to +49.31 | +36.25 to +39.76 |
| byte8 | +15.23 | +15.97 | 10 / 0 / 0 | 0.015625 | +2.08 to +28.12 | +13.86 to +16.59 |
| E8 | -1.07 | -0.74 | 2 / 3 / 5 | — | -4.17 to +2.50 | -1.40 to -0.57 |
| FQ01 | -1.07 | -0.80 | 2 / 3 / 5 | — | -5.36 to +3.12 | -1.51 to -0.55 |
| FQ_raw | -0.78 | -0.48 | 2 / 3 / 5 | — | -4.17 to +3.12 | -1.19 to -0.23 |
| adam16 | +30.57 | +30.12 | 10 / 0 / 0 | — | +12.50 to +52.08 | +27.05 to +33.15 |
| adam64 | +8.50 | +7.50 | 8 / 1 / 1 | — | -0.89 to +18.75 | +6.82 to +9.65 |
| base | +94.92 | +95.49 | 10 / 0 / 0 | — | +91.07 to +100.00 | +94.50 to +95.39 |
| binary | -0.78 | -0.57 | 1 / 4 / 5 | — | -3.47 to +1.25 | -0.95 to -0.34 |
| four15 | +10.74 | +10.82 | 9 / 1 / 0 | — | +0.00 to +22.50 | +9.20 to +12.06 |
| nearest | +8.30 | +7.58 | 9 / 1 / 0 | — | +0.00 to +14.58 | +7.27 to +9.16 |
| ridge | -1.46 | -1.16 | 1 / 4 / 5 | — | -4.46 to +2.50 | -1.80 to -1.10 |
| rr16 | +62.01 | +60.94 | 10 / 0 / 0 | — | +43.75 to +81.25 | +58.86 to +63.79 |
| rr64 | +3.32 | +3.00 | 7 / 3 / 0 | — | +0.00 to +9.38 | +2.69 to +3.66 |
| tfidf | +22.17 | +23.65 | 10 / 0 / 0 | — | +14.29 to +36.46 | +20.69 to +23.18 |
| tied2048 | +6.64 | +5.87 | 8 / 1 / 1 | — | -1.04 to +13.19 | +5.57 to +7.44 |
| tied512 | +29.30 | +27.21 | 10 / 0 / 0 | — | +9.38 to +44.44 | +26.82 to +31.36 |
| uncentered_sign | +2.54 | +2.18 | 6 / 3 / 1 | — | -1.79 to +9.03 | +1.48 to +3.07 |
| warm16 | +7.13 | +7.31 | 9 / 0 / 1 | — | -0.89 to +15.62 | +6.25 to +8.11 |
| warm64 | +0.20 | +0.30 | 4 / 3 / 3 | — | -2.08 to +3.12 | -0.11 to +0.57 |

The retrospective criterion passed for BF01.

### FQ01 minus comparator

| Other arm | Requests | Equal weights | W / T / L | Adjusted p | Min to max | Omit one |
|---|---:|---:|---:|---:|---:|---:|
| adam4 | +86.82 | +88.07 | 10 / 0 / 0 | 0.015625 | +66.07 to +100.00 | +85.23 to +89.36 |
| adam8 | +65.53 | +67.23 | 10 / 0 / 0 | 0.015625 | +42.86 to +81.25 | +63.41 to +68.31 |
| warm4 | +39.16 | +38.23 | 10 / 0 / 0 | 0.015625 | +21.88 to +53.47 | +36.82 to +40.95 |
| warm8 | +16.21 | +16.71 | 10 / 0 / 0 | 0.015625 | +2.08 to +28.12 | +14.77 to +17.67 |
| rr4 | +94.04 | +94.28 | 10 / 0 / 0 | 0.015625 | +89.29 to +100.00 | +93.64 to +94.63 |
| rr8 | +86.43 | +85.27 | 10 / 0 / 0 | 0.015625 | +71.88 to +96.25 | +85.45 to +87.39 |
| half4 | +39.16 | +38.23 | 10 / 0 / 0 | 0.015625 | +21.88 to +53.47 | +36.82 to +40.95 |
| byte8 | +16.31 | +16.77 | 10 / 0 / 0 | 0.015625 | +2.08 to +28.12 | +14.89 to +17.78 |
| BF01 | +1.07 | +0.80 | 5 / 3 / 2 | — | -3.12 to +5.36 | +0.55 to +1.51 |
| E8 | +0.00 | +0.06 | 2 / 6 / 2 | — | -1.39 to +1.79 | -0.22 to +0.23 |
| FQ_raw | +0.29 | +0.32 | 2 / 7 / 1 | — | -0.69 to +2.68 | +0.00 to +0.45 |
| adam16 | +31.64 | +30.92 | 10 / 0 / 0 | — | +12.50 to +56.25 | +27.61 to +34.38 |
| adam64 | +9.57 | +8.30 | 9 / 1 / 0 | — | +0.00 to +19.44 | +7.95 to +10.45 |
| base | +96.00 | +96.29 | 10 / 0 / 0 | — | +93.75 to +100.00 | +95.69 to +96.23 |
| binary | +0.29 | +0.22 | 3 / 6 / 1 | — | -4.17 to +4.46 | -0.22 to +0.75 |
| four15 | +11.82 | +11.62 | 10 / 0 / 0 | — | +3.12 to +21.25 | +10.34 to +12.72 |
| nearest | +9.38 | +8.38 | 9 / 1 / 0 | — | +0.00 to +18.75 | +7.84 to +10.34 |
| ridge | -0.39 | -0.36 | 3 / 4 / 3 | — | -3.12 to +1.25 | -0.57 to -0.11 |
| rr16 | +63.09 | +61.74 | 10 / 0 / 0 | — | +44.79 to +81.94 | +60.00 to +64.98 |
| rr64 | +4.39 | +3.80 | 8 / 2 / 0 | — | +0.00 to +7.14 | +4.02 to +4.85 |
| tfidf | +23.24 | +24.45 | 10 / 0 / 0 | — | +15.62 to +34.38 | +21.82 to +24.33 |
| tied2048 | +7.71 | +6.66 | 8 / 1 / 1 | — | -1.04 to +17.36 | +6.14 to +8.62 |
| tied512 | +30.37 | +28.01 | 10 / 0 / 0 | — | +9.38 to +48.61 | +27.39 to +32.00 |
| uncentered_sign | +3.61 | +2.98 | 8 / 1 / 1 | — | -3.12 to +13.19 | +2.05 to +4.31 |
| warm16 | +8.20 | +8.11 | 10 / 0 / 0 | — | +1.04 to +13.19 | +7.39 to +8.94 |
| warm64 | +1.27 | +1.10 | 4 / 5 / 1 | — | -1.39 to +4.86 | +0.68 to +1.70 |

The retrospective criterion passed for FQ01.

## Choosing comparators after seeing the answers

* 830 of 1,024 with a separate choice per domain among adam4, adam8, warm4, warm8, rr4, rr8, half4, byte8.
* 981 of 1,024 with a separate choice per domain among adam4, adam8, warm4, warm8, rr4, rr8, half4, byte8, rr16, rr64, warm16, warm64, adam16, adam64, four15.
* 1001 of 1,024 with a separate choice per domain among ridge, binary, E8, nearest, tfidf.

All equal maxima are listed in verdict.json. The pairs and breaks arrays there record corrected and newly incorrect requests in class order from panel.json. No classifier was retrained. A difference from this upper envelope does not represent a routing implementation.
