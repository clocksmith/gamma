# Development decisions

Methods using both signs pick the lower binary logistic loss on the eight fitting messages. Test columns below concern a development split. A pair counts only if both predictions are right. Fit loss and time are descriptive. Retention counts the four unrelated probes with that method active.

| Method | Sign | Fit loss | Correct /16 | Pairs /8 | Fixed | Lost | Retained /4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base | – | 1.8214 | 8 | 0 | 0 | 0 | 4 |
| linear | + | 1.8034 | 8 | 0 | 0 | 0 | 4 |
| nonlinear | − | 1.8368 | 8 | 0 | 0 | 0 | 4 |
| rotation | + | 1.7896 | 8 | 0 | 0 | 0 | 4 |
| translation | + | 0.5795 | 9 | 2 | 2 | 1 | 4 |
| rank | + | 0.7359 | 11 | 4 | 4 | 1 | 4 |
| nonlinear-act | + | 1.6812 | 8 | 0 | 0 | 0 | 4 |
| linear-act | − | 1.7105 | 8 | 0 | 0 | 0 | 4 |
| random | + | 1.3711 | 8 | 0 | 0 | 0 | 4 |
| retrieve | – | – | 8 | 1 | 3 | 3 | 4 |
| threshold | – | – | 11 | 3 | 6 | 3 | 4 |
| hidden | – | – | 14 | 6 | 8 | 2 | 2 |
| gated | – | – | 9 | 4 | 4 | 3 | 2 |
| calendar | – | – | 16 | 8 | 8 | 0 | – |
| 304-byte readout | – | – | 14 | 6 | – | – | 2 |

The unedited model answered NO on every deadline question. The direct calendar calculation has access to dates and needs no model. Hidden and gated are external linear classifiers. They use final or pre-projection activations respectively. Rank is a native rank-one adapter to the output projection of layer 23.

## All primary programs

Measured displacement is relative to the norm of the selected weights. Preparation includes calibration and generating the expected digest on the CPU. Install and undo include GPU synchronization and hashing the projection, excluding replay. Timings are single observations.

| Curve | Sign | Changed values | Relative move | Prepare ms | Install ms | Undo ms | Largest absolute margin change |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| nonlinear | + | 146194 | 0.499602 | 267.54 | 18.22 | 23.82 | 4.569 |
| nonlinear | − | 146191 | 0.499891 | 249.45 | 19.31 | 17.80 | 3.563 |
| linear | + | 147454 | 0.500102 | 240.41 | 17.07 | 17.34 | 0.175 |
| linear | − | 147454 | 0.499950 | 269.87 | 16.50 | 20.12 | 0.368 |
| rotation | + | 147452 | 0.500269 | 289.19 | 18.67 | 17.55 | 0.152 |
| rotation | − | 147454 | 0.499821 | 255.76 | 17.67 | 19.47 | 0.413 |
| translation | + | 147456 | 0.500288 | 228.15 | 16.75 | 18.22 | 4.753 |
| translation | − | 147456 | 0.500057 | 241.07 | 19.32 | 17.94 | 6.109 |

## Supplemental timing

Setup for the selected sign excludes shared model startup and support extraction. The rank-one adapter reports the time to prepare and activate once. Activation hooks require shader compilation. Retrieval assembles each prompt separately and includes its demonstrations in inference. The final digest check runs even on methods writing no weights. No prefix cache reuse or production latency claim follows.

| Method | Setup ms | Input tokens for 16 | Inference s | Detach ms | Including hash ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| rank | 20.31 | 1296 | 31.16 | 1.243 | 14.96 |
| nonlinear-act | 15.15 | 1296 | 32.27 | 0.062 | 10.70 |
| linear-act | 6.35 | 1296 | 31.95 | 0.014 | 10.01 |
| random | 277.72 | 1296 | 31.63 | 1.348 | 11.01 |
| retrieve | 0.08 | 2960 | 69.02 | 0.000 | 10.42 |
