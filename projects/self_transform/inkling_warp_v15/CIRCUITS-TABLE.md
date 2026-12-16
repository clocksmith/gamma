# Which families survive their training orders?

| Intervention | B | Functions /16 | Facts /15 | Passed every order | Whole screen s | Qualified |
|---|---:|---|---|---:|---:|---|
| attention | 12,360 | 16, 16, 14 | 15, 15, 15 | 14 | 3258.79 | yes |
| feedback offset | 2,728 | 16 | 12 | — | 1471.70 | no |
| output offset | 1,576 | 0 | 15 | — | 1958.52 | no |

| Fit | Update and validation s | Bind ms | Serve s | Drop ms | Verify s | Other s | Total s |
|---|---:|---:|---:|---:|---:|---:|---:|
| attention1 | 357.354 | 0.429 | 111.028 | 0.010 | 21.962 | 28.358 | 518.703 |
| attention2 | 357.046 | 0.401 | 111.431 | 0.009 | 21.502 | 27.224 | 517.203 |
| attention3 | 355.858 | 0.442 | 110.195 | 0.012 | 21.605 | 26.962 | 514.620 |
| feedback offset1 | 315.024 | 0.268 | 111.919 | 0.008 | 21.858 | 27.314 | 476.117 |
| output offset1 | 315.350 | 0.670 | 116.280 | 0.018 | 21.637 | 27.249 | 480.517 |

Whole screens include other treatments and shared setup. Individual totals include probes in other time.
An entry shown once missed the first threshold. Only the first validation choice in each family can advance.
One qualified family in these screens. Stop before selection.
