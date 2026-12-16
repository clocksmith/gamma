# Does the choice of calibration program matter?

Allocation uniform, phase tail. Unadapted calibration 1676 inputs in 73.98 s.
Equal expert data 7,835,222,016 B. Intersection 7,404,493,824 B (94.50%).

| Bank | Program | Retained /15 | Overlap % | Entered generation |
|---|---|---:|---:|---|
| fresh | fresh | 15 | 92.576 | yes |
| fresh | timed | 15 | 92.322 | yes |
| fresh | shots | 15 | 87.190 | yes |
| base | fresh | 15 | 91.968 | yes |
| base | timed | 15 | 92.059 | yes |
| base | shots | 15 | 87.120 | yes |

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| tailuniform | 16 | 16 | 15 | 0 | 0 | 8 |
| freshtimed | 16 | 16 | 15 | 0 | 0 | 1 |
| freshshots | 16 | 16 | 15 | 0 | 0 | 1 |
| basefresh | 16 | 16 | 15 | 0 | 0 | 4 |
| basetimed | 16 | 16 | 15 | 0 | 0 | 1 |
| baseshots | 16 | 16 | 15 | 0 | 0 | 0 |

The prior tailuniform observation is reused. Other names start with the bank, then the program.

Eligible at 16/16 and 15/15: tailuniform, freshtimed, freshshots, basefresh, basetimed, baseshots. Additional CPU run 1055.58 s.
