# Seven shared functions trained before testing public adapters

Mean squared distortion at 1, 2 and 3 bits per real coefficient. Each cell uses 1,024 different 128-pair sequences. The same two sets of sequences are used for all rates and methods. The mean gives the six cells equal weight on a logarithmic scale. Bytes count the parameters for all three rates together.

| Function | B | Gaussian 1 | 2 | 3 | Laplace 1 | 2 | 3 | Mean | Training s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| fixed | 336 | 0.33291 | 0.09208 | 0.02450 | 0.33558 | 0.09561 | 0.02794 | 0.09362 | 1.40 |
| diagonal | 432 | 0.32885 | 0.09160 | 0.02455 | 0.32486 | 0.09329 | 0.02564 | 0.09118 | 0.93 |
| shared | 512 | 0.33550 | 0.09179 | 0.02449 | 0.32532 | 0.09359 | 0.02845 | 0.09315 | 0.90 |
| free | 5376 | 0.31153 | 0.08598 | 0.02268 | 0.31290 | 0.09053 | 0.02789 | 0.08848 | 0.87 |
| phase | 384 | 0.32179 | 0.09025 | 0.02373 | 0.32313 | 0.09521 | 0.02717 | 0.09122 | 0.96 |
| twist | 432 | 0.31778 | 0.08975 | 0.02367 | 0.32012 | 0.09394 | 0.02720 | 0.09058 | 1.02 |
| lift | 432 | 0.32241 | 0.09041 | 0.02427 | 0.32250 | 0.09208 | 0.02674 | 0.09083 | 0.99 |

Selected **twist**. Lower error than 3/3 compact controls, ratio to the independent centers 1.0237. Synthetic comparison passed = True. Training through scoring took 9.74 seconds. Peak process RSS 293,584,896 on darwin (bytes on macOS).
