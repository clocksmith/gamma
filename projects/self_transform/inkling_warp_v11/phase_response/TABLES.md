# Errors on changes inside Inkling

Smaller is better. An entry of 100% is the error of deleting the original adapter change entirely. An uncompressed unmerged adapter scores zero by definition here. Direct is its nearest rounding in the same integer weight grid. Other rows use 21,760 bytes per projection. Weight and response are relative Frobenius errors, computed from the realized integer displacement. This study tests compression with a fixed input to each projection. It does not measure response quality of the whole model.

## Choice on the calibration questions

Geometric means over the 27 earlier targets, using only the neutral questions. Only the three named paired families can win. The entire bank of 630 packets was fixed before reading the other inputs.

| Map | Calibration error | Selected |
|---|---:|---:|
| phase | 5.151% |  |
| twist | 5.138% | yes |
| sine | 5.147% |  |

## Results on the four additional sites

Each release pools squared errors and target energies over layers 5, 12, 15 and 21. Layer 12 and 15 contribute all three passes. The table averages the resulting errors geometrically over nine releases. Fit precedes the change of questions. Historical measures the parcel inputs on the three older layers. The last column is the count of releases on which this option reduces parcel response error over the weight-only geometric fit on the four new sites.

| Method | Fit response | Parcel response | Weight | Historical response | Improved of 9 |
|---|---:|---:|---:|---:|---:|
| four8 | 13.425% | 13.769% | 38.216% | 14.460% | 0 |
| byte4 | 6.001% | 6.626% | 45.600% | 8.025% | 4 |
| geometric | 6.770% | 6.990% | 31.655% | 8.180% | 0 |
| response | 4.734% | 6.053% | 32.186% | 7.000% | 9 |
| diagonal | 4.791% | 6.111% | 32.541% | 7.083% | 9 |
| permute | 4.788% | 6.078% | 32.352% | 7.055% | 9 |
| hadamard | 4.795% | 6.102% | 32.321% | 7.080% | 9 |
| phase | 4.794% | 6.107% | 32.392% | 7.069% | 9 |
| twist | 4.786% | 6.100% | 32.436% | 7.044% | 9 |
| sine | 4.791% | 6.110% | 32.490% | 7.070% | 9 |
| direct | 0.298% | 0.314% | 2.358% | 0.425% | 9 |

For each public adapter the strongest eligible comparator gets the lowest parcel response error among all seven controls. The same comparator supplies the weight error. These ratios are the chosen program divided by its competitor. A ratio of 1 is a tie.

| Release | Best control | Response control | twist | Response ratio | Weight ratio |
|---|---:|---:|---:|---:|---:|
| sergiogmn/Inkling-2-Mini-Cyber-LoRA | byte4 | 2.841% | 3.997% | 1.4069 | 0.6290 |
| AtomicChat/Inkling-2-Mini-Hermes-Agent-LoRA | byte4 | 1.754% | 2.973% | 1.6951 | 0.6219 |
| harness-hub/Inkling-2-Mini-pi-adapted | response | 5.859% | 5.917% | 1.0099 | 1.0064 |
| harness-hub/Inkling-2-Mini-codex-adapted | response | 7.972% | 8.174% | 1.0254 | 1.0078 |
| harness-hub/Inkling-2-Mini-opencode-adapted | permute | 7.683% | 7.768% | 1.0111 | 1.0029 |
| Chris0105/Inkling-2-Mini-AntiLoop-LoRA | byte4 | 1.863% | 3.312% | 1.7780 | 0.7712 |
| Asilarkness/blender-agent-inkling2-mini-lora-v2 | hadamard | 20.658% | 20.971% | 1.0152 | 1.0027 |
| nielsr/inkling-2-mini-url-agent-grpo-lora | permute | 9.376% | 9.319% | 0.9939 | 1.0024 |
| Episte/inkling2-mini-kernel-nullspace | response | 3.939% | 4.045% | 1.0268 | 1.0182 |

## Decision by publisher

Combine log ratios from releases by the same publisher first. The family has to win in all seven groups. The two numeric limits apply to the mean over the groups.

| Publisher | Response ratio | Weight ratio |
|---|---:|---:|
| Asilarkness | 1.0152 | 1.0027 |
| AtomicChat | 1.6951 | 0.6219 |
| Chris0105 | 1.7780 | 0.7712 |
| Episte | 1.0268 | 1.0182 |
| harness-hub | 1.0155 | 1.0057 |
| nielsr | 0.9939 | 1.0024 |
| sergiogmn | 1.4069 | 0.6290 |
| Geometric mean | 1.2382 | 0.8461 |

| Requirement | Observed | Pass |
|---|---:|---:|
| Lower in all seven | 1 | False |
| Response ratio at most 0.95 | 1.2382 | False |
| Weight ratio at most 1.05 | 0.8461 | True |
| Exact inverse checks | 1260 | True |
| Overall | Response test | False |

## Where the error occurs

Geometric mean relative parcel response error over the nine adapters at each projection, in percent. Earlier sites come first. Subsequent rows separate the three recurrent passes. These are repeated measurements on the same underlying examples.

| Layer / pass | four8 | byte4 | geometric | response | diagonal | permute | hadamard | phase | twist | sine | direct |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 11 | 21.355% | 15.074% | 13.517% | 11.628% | 11.821% | 11.761% | 11.780% | 11.828% | 11.772% | 11.777% | 0.727% |
| 17 | 14.002% | 7.208% | 8.385% | 6.895% | 6.919% | 6.885% | 6.937% | 6.892% | 6.867% | 6.946% | 0.452% |
| 23 | 11.452% | 2.800% | 4.375% | 4.166% | 4.216% | 4.217% | 4.232% | 4.208% | 4.211% | 4.209% | 0.194% |
| 5 | 20.333% | 14.065% | 15.415% | 9.360% | 9.791% | 9.861% | 9.840% | 9.789% | 9.790% | 9.823% | 0.915% |
| 12 | 15.791% | 6.359% | 8.816% | 7.096% | 7.194% | 7.114% | 7.130% | 7.128% | 7.217% | 7.176% | 0.357% |
| 15 | 19.677% | 14.204% | 12.575% | 11.153% | 11.224% | 11.137% | 11.249% | 11.230% | 11.191% | 11.219% | 0.690% |
| 21 | 11.967% | 3.363% | 4.742% | 4.393% | 4.419% | 4.429% | 4.444% | 4.439% | 4.416% | 4.429% | 0.179% |
| 11 / 1 | 20.359% | 13.208% | 12.571% | 10.260% | 10.494% | 10.377% | 10.408% | 10.442% | 10.356% | 10.391% | 0.657% |
| 11 / 2 | 22.423% | 15.011% | 14.103% | 12.329% | 12.525% | 12.402% | 12.491% | 12.540% | 12.372% | 12.492% | 0.758% |
| 11 / 3 | 21.845% | 16.655% | 14.180% | 12.345% | 12.506% | 12.488% | 12.490% | 12.549% | 12.548% | 12.480% | 0.798% |
| 17 / 1 | 14.384% | 7.482% | 8.372% | 7.151% | 7.224% | 7.272% | 7.233% | 7.246% | 7.241% | 7.228% | 0.445% |
| 17 / 2 | 14.400% | 6.962% | 8.397% | 6.919% | 6.950% | 6.975% | 6.986% | 7.005% | 6.981% | 7.006% | 0.439% |
| 17 / 3 | 14.080% | 7.407% | 8.608% | 7.021% | 7.039% | 6.970% | 7.056% | 6.972% | 6.937% | 7.055% | 0.472% |
| 12 / 1 | 17.311% | 8.061% | 9.776% | 7.776% | 7.834% | 7.739% | 7.764% | 7.744% | 7.878% | 7.799% | 0.403% |
| 12 / 2 | 15.480% | 5.669% | 8.677% | 6.663% | 6.768% | 6.689% | 6.683% | 6.732% | 6.795% | 6.771% | 0.356% |
| 12 / 3 | 15.096% | 5.357% | 8.325% | 7.004% | 7.122% | 7.055% | 7.077% | 7.048% | 7.119% | 7.103% | 0.333% |
| 15 / 1 | 19.401% | 12.546% | 12.428% | 10.459% | 10.694% | 10.592% | 10.570% | 10.601% | 10.574% | 10.627% | 0.653% |
| 15 / 2 | 19.606% | 13.535% | 12.423% | 10.816% | 10.836% | 10.831% | 10.922% | 10.876% | 10.844% | 10.950% | 0.684% |
| 15 / 3 | 20.098% | 15.190% | 12.923% | 11.805% | 11.857% | 11.716% | 11.888% | 11.868% | 11.832% | 11.785% | 0.719% |

## Preparation, storage and reconstruction

The six matched families get the same block search. Nonidentity counts exclude amplitude-only changes. A head can use both. Fit times include the additional common solver setup for each arm as if it ran alone. Every algorithm uses the initial SVD. Only the geometric fit includes its own five-sweep preparation instead of response calibration. Fixed-width programs do neither. The cost rows use the median of the 63 fits, and the median of both application passes across those fits. All increments were measured in the same process. Commit includes the reference comparison and is not pure deployment latency. Initial hashing is included in Decode. Final hashing is included in Total. Undo preflight also computes the prospective restored digest.

| Method | Terms | Blocks | Shapes | Gains | Peak factor B | Fit s | Decode ms | Check ms | Commit ms | Total ms | Undo ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| four8 | 8 | 0 | 0 | 0 | 344064 | 0.0058 | 5.18 | 15.96 | 30.92 | 56.83 | 47.49 |
| byte4 | 4 | 0 | 0 | 0 | 172032 | 0.0047 | 5.06 | 15.74 | 30.77 | 56.38 | 47.13 |
| geometric | 15 | 0 | 0 | 0 | 731136 | 0.8529 | 5.61 | 16.15 | 31.16 | 57.64 | 48.37 |
| response | 14 | 20256 | 0 | 0 | 688128 | 0.7175 | 5.47 | 16.11 | 31.13 | 57.43 | 48.23 |
| diagonal | 13 | 19608 | 16350 | 13066 | 645120 | 0.8474 | 5.79 | 16.05 | 31.08 | 57.65 | 48.45 |
| permute | 13 | 19608 | 16032 | 12702 | 645120 | 0.8671 | 5.87 | 16.05 | 31.06 | 57.79 | 48.50 |
| hadamard | 13 | 19608 | 14181 | 12455 | 645120 | 0.9897 | 6.46 | 16.03 | 31.05 | 58.23 | 49.12 |
| phase | 13 | 19608 | 17829 | 12785 | 645120 | 0.8619 | 5.85 | 16.05 | 31.07 | 57.70 | 48.50 |
| twist | 13 | 19608 | 16843 | 12700 | 645120 | 0.8850 | 5.96 | 16.06 | 31.05 | 57.73 | 48.65 |
| sine | 13 | 19608 | 17626 | 12835 | 645120 | 0.8785 | 5.99 | 16.07 | 31.06 | 57.81 | 48.63 |

On Jupiter the acquisition took 360.5 s including model setup and adapter access, with 12 prior distributions reproduced by digest. It wrote 58,982,400 temporary bytes. The numerical study took 701.6 s on darwin including 92.7 s for initial checks and projections and 270.0 s for adapter acquisition. Peak process RSS in platform units was 853,540,864 (bytes on macOS, KiB on Linux). The temporary packet bank occupied 13,708,800 bytes plus Python overhead. This is an experiment on the response to one projection at a time, so the bank is not an estimate of resident application memory.

Each row lattice needs 14,155,776 code bytes plus 9,216 scale bytes. The shared tables require 18,356 alphabet bytes and 6,144 optional permutation and sign bytes. The 16 amplitudes and 16 parameter levels use 256 more bytes in FP64. Indices, arithmetic constants, runtime and source code are additional. The updater reads blocks of 64 rows by 3,072 columns. A single FP64 work array of that size is 1,572,864 bytes. Multiple arrays can coexist. The held-out comparison also retains the exact float64 target (56,623,104 bytes), transient factors, activations and error terms. Those targets are unavailable to the inverse. All seven lattices are held during this study. There is no single-model servicing or latency result here.
