# Moving the words that the original grid skipped

A is the 4,092-byte GQA sibling program. Q is the 4,092-byte two-bit LoRA merged into the same three projections. Each has its own target. The model runs only with single-precision projections. The isolated errors use a separate double-precision target.

| Program and site | Skipped words | Disabled pairs | Previously skipped words changed | Previously eligible words changed |
|---|---:|---:|---:|---:|
| A at 11 | 4,596 | 2,298 | 4,596 | 0 |
| A at 17 | 4,494 | 2,247 | 4,493 | 0 |
| A at 23 | 4,762 | 2,381 | 4,762 | 0 |
| Q at 11 | 3,397 | — | 3,397 | 0 |
| Q at 17 | 3,418 | — | 3,418 | 0 |
| Q at 23 | 3,629 | — | 3,629 | 0 |

## Isolated products

RMS values over the original three recurrent calls at layer 11, three at layer 17 and one at layer 23. Each method sees identical gated inputs. Weight is RMS entry error. Old and skipped are separate contributions to projection error from the old eligible and excluded addresses. They need not add in quadrature. Matrix evaluates the deployed weights with double-precision arithmetic. Live product additionally includes the actual single-precision multiplication. The final column normalizes live RMS by the intended movement RMS.

| Program | Method | Weight | Old | Skipped | Matrix | Live product | Max product | Relative |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| A | target | 6.51e-15 | 0 | 7.951e-15 | 7.951e-15 | 3.068e-08 | 1.081e-06 | 0.00021% |
| A | s16 | 3.597e-06 | 2.632e-05 | 8.515e-07 | 2.633e-05 | 2.633e-05 | 0.0002421 | 0.18425% |
| A | s9 | 0.0003919 | 0.006415 | 7.862e-05 | 0.006425 | 0.006425 | 0.04893 | 44.96371% |
| A | s23 | 1.183e-05 | 0 | 0.0001002 | 0.0001002 | 0.0001002 | 0.003674 | 0.70124% |
| A | fine | 9.226e-07 | 0 | 7.877e-06 | 7.877e-06 | 7.877e-06 | 0.001331 | 0.05513% |
| A | ordered | 2.325e-08 | 0 | 1.667e-07 | 1.667e-07 | 1.695e-07 | 1.701e-05 | 0.00119% |
| A | reverse | 1.314e-08 | 0 | 8.516e-08 | 8.516e-08 | 9.052e-08 | 1.39e-05 | 0.00063% |
| Q | target | 5.215e-10 | 4.11e-08 | 0 | 4.11e-08 | 5.14e-08 | 9.224e-07 | 0.00014% |
| Q | s16 | 4.749e-06 | 0.0006789 | 7.951e-07 | 0.0006793 | 0.0006793 | 0.002392 | 1.82549% |
| Q | s9 | 0.0002217 | 0.03719 | 4.339e-05 | 0.03721 | 0.03721 | 0.1614 | 100.00000% |
| Q | s23 | 4.953e-06 | 7.192e-06 | 4.339e-05 | 4.564e-05 | 4.564e-05 | 0.001209 | 0.12265% |
| Q | fine | 4.191e-07 | 7.192e-06 | 2.974e-06 | 7.864e-06 | 7.864e-06 | 0.0004562 | 0.02114% |
| Q | ordered | 4.629e-08 | 7.192e-06 | 1.668e-07 | 7.197e-06 | 7.197e-06 | 3.819e-05 | 0.01934% |
| Q | reverse | 3.942e-08 | 7.192e-06 | 9.419e-09 | 7.196e-06 | 7.196e-06 | 2.934e-05 | 0.01934% |

## Predictions

Full 200,058-way score vectors against each program’s FP32 target at eight request ends, one fixed comma-versus-colon cue and sixteen independent factual probes. Facts gives YES/NO accuracy. Lost counts previously correct probes that became wrong. The target row can itself lose a fact versus the original model.

| Program | Method | Requests RMS | Requests max | Changed top /8 | Cue RMS | Comma minus colon | Factual RMS | Facts /16 | Lost |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | target | 0 | 0 | 0 | 0 | 0.079412 | 0 | 15 | 0 |
| A | s16 | 0.148661 | 1.18493 | 0 | 0.073175 | 0.088217 | 0.00238895 | 15 | 0 |
| A | s9 | 0.897535 | 7.98131 | 0 | 0.39997 | -0.664803 | 0.611777 | 15 | 0 |
| A | s23 | 0.112362 | 1.47558 | 0 | 0.00230695 | 0.076309 | 0.0281142 | 15 | 0 |
| A | fine | 0.000254241 | 0.00146246 | 0 | 0.000249101 | 0.079250 | 0.0023274 | 15 | 0 |
| A | ordered | 5.38841e-06 | 2.86102e-05 | 0 | 4.30175e-06 | 0.079412 | 7.38264e-06 | 15 | 0 |
| A | reverse | 4.75334e-06 | 2.99215e-05 | 0 | 3.62369e-06 | 0.079412 | 0.00229923 | 15 | 0 |
| Q | target | 0 | 0 | 0 | 0 | 18.208364 | 0 | 15 | 0 |
| Q | s16 | 0.441799 | 2.70125 | 0 | 0.0929245 | 18.138180 | 0.441365 | 15 | 0 |
| Q | s9 | 5.79834 | 30.7761 | 8 | 3.92907 | -3.176830 | 2.37288 | 15 | 0 |
| Q | s23 | 0.341783 | 3.21586 | 0 | 0.0691424 | 18.272666 | 0.281774 | 15 | 0 |
| Q | fine | 0.244403 | 3.20331 | 0 | 0.000322897 | 18.205922 | 0.000163243 | 15 | 0 |
| Q | ordered | 0.244478 | 3.2033 | 0 | 0.000308576 | 18.206135 | 0.000142138 | 15 | 0 |
| Q | reverse | 0.244478 | 3.20332 | 0 | 0.000307668 | 18.206130 | 0.000141391 | 15 | 0 |

## Complete functions

Every successful body must terminate and satisfy 324 integer input pairs. Position counts include termination when present. Unequal lengths count unmatched positions in the denominator.

| Program | Method | Same IDs at position | Same entire answers /8 | Correct /8 | Different |
|---|---|---:|---:|---:|---|
| A | target | 281/281 | 8 | 8 | — |
| A | s23 | 281/281 | 8 | 8 | — |
| A | reverse | 281/281 | 8 | 8 | — |
| Q | target | 281/281 | 8 | 8 | — |
| Q | s23 | 281/281 | 8 | 8 | — |
| Q | reverse | 281/281 | 8 | 8 | — |

## Decision

A passed. Original skip RMS divided by reverse RMS was 1106.922 for actual products and 23638.594 for request logits. Failed checks were none.

Q passed. Original skip RMS divided by reverse RMS was 6.343 for actual products and 1.398 for request logits. Failed checks were none.

The joint numerical test passed. The process took 889.80 seconds. Peak RSS was 21,708,920 KiB. The captured inputs occupy 37,588,992 bytes. The diagnostic virtual projections occupied 254,803,968 bytes in addition to the 84,934,656 live bytes. All three temporary variants were released before each arm’s first physical change. The process also used double-precision, logit, interpreter and model workspace.
