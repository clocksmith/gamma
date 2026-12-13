# Which loss fell?

Means across the three priority tables, weighted equally. All values use the four opposite pairs in each fitting set. The common cost is removable by one intercept per table. Pair centers cost the additional loss from using a shared intercept instead of one offset per pair. The gap term uses only within-pair differences.

| Condition | After updates | Mean loss | Gap | Pair centers | Common |
|---|---:|---:|---:|---:|---:|
| continued | 0 | 1.694042 | 0.891621 | 0.031059 | 0.771361 |
| continued | 3 | 0.957862 | 0.770480 | 0.024945 | 0.162437 |
| continued | 25 | 0.535769 | 0.527281 | 0.006288 | 0.002200 |
| schedule | 0 | 1.694042 | 0.891621 | 0.031059 | 0.771361 |
| schedule | 3 | 0.757566 | 0.696746 | 0.003821 | 0.056999 |
| schedule | 25 | 0.659622 | 0.636414 | 0.021212 | 0.001996 |
| svd | 0 | 8.155351 | 0.779691 | 0.055646 | 7.320014 |
| svd | 3 | 1.721305 | 0.671559 | 0.012296 | 1.037450 |
| svd | 25 | 0.692275 | 0.691391 | 0.000023 | 0.000861 |
| both | 0 | 8.155351 | 0.779691 | 0.055646 | 7.320014 |
| both | 3 | 0.695243 | 0.692940 | 0.000004 | 0.002300 |
| both | 25 | 0.693451 | 0.692751 | 0.000002 | 0.000697 |

## Contributions to each change

Positive differences indicate reduced cost. The last two loss columns compare the initial scores with a fitted intercept against the final raw scores. A share above 100% means a loss component increased elsewhere. No share is defined for increases or ties.

| End | Start | Loss decrease | Gap | Centers | Common | Share | Initial adjusted | Final raw | Majority |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|
| original 3 | base | +0.73618 | +0.12114 | +0.00611 | +0.60892 | 82.71% | 0.92268 | 0.95786 | yes |
| continued 25 | own | +1.15827 | +0.36434 | +0.02477 | +0.76916 | 66.41% | 0.92268 | 0.53577 | yes |
| continued 25 | original | +1.15827 | +0.36434 | +0.02477 | +0.76916 | 66.41% | 0.92268 | 0.53577 | yes |
| schedule 25 | own | +1.03442 | +0.25521 | +0.00985 | +0.76936 | 74.38% | 0.92268 | 0.65962 | yes |
| schedule 25 | original | +1.03442 | +0.25521 | +0.00985 | +0.76936 | 74.38% | 0.92268 | 0.65962 | yes |
| svd 25 | own | +7.46308 | +0.08830 | +0.05562 | +7.31915 | 98.07% | 0.83534 | 0.69227 | yes |
| svd 25 | original | +1.00177 | +0.20023 | +0.03104 | +0.77050 | 76.91% | 0.92268 | 0.69227 | yes |
| both 25 | own | +7.46190 | +0.08694 | +0.05564 | +7.31932 | 98.09% | 0.83534 | 0.69345 | yes |
| both 25 | original | +1.00059 | +0.19887 | +0.03106 | +0.77066 | 77.02% | 0.92268 | 0.69345 | yes |

## Moving a single cutoff after 25 steps

The offset comes from the eight fitting scores and the known equal label counts. Here it is applied once to the fixed validation logits, with zero for the joint task. Correct decisions are out of 16 and pairs out of eight. No leg uses the hindsight oracle for prediction.

| Setting | Stream | Offset | Ordered | Complete | Adjusted complete | Raw correct | Adjusted correct |
|---|---|---:|---:|---:|---:|---:|---:|
| continued | intake | +0.26978 | 6 | 2 | 0 | 10 | 8 |
| continued | appeal | -0.03500 | 2 | 1 | 1 | 5 | 5 |
| continued | release | -0.00286 | 6 | 2 | 2 | 10 | 10 |
| continued | intake+appeal | — | 5 | 0 | 0 | 8 | 8 |
| schedule | intake | -0.15483 | 4 | 0 | 2 | 8 | 8 |
| schedule | appeal | -0.05594 | 4 | 0 | 1 | 8 | 6 |
| schedule | release | +0.15482 | 7 | 3 | 2 | 10 | 10 |
| schedule | intake+appeal | — | 5 | 0 | 0 | 8 | 8 |
| svd | intake | -0.00878 | 4 | 0 | 1 | 7 | 8 |
| svd | appeal | -0.13348 | 3 | 0 | 0 | 8 | 7 |
| svd | release | -0.05268 | 6 | 1 | 1 | 9 | 9 |
| svd | intake+appeal | — | 4 | 0 | 0 | 8 | 8 |
| both | intake | -0.03110 | 6 | 0 | 1 | 8 | 7 |
| both | appeal | -0.11540 | 4 | 0 | 1 | 8 | 8 |
| both | release | -0.04963 | 4 | 0 | 2 | 8 | 9 |
| both | intake+appeal | — | 4 | 0 | 0 | 8 | 8 |
