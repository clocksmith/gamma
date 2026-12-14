# Back-training on three layers of nine published adapters

[Release numbers](../peft_live/SPECTRA.md) follow the frozen numerical roster. Each release contributes one observation after pooling the full squared errors and target energies over layers 8, 14 and 20. For publisher means, each of the three harness-hub entries contributes a third of one log observation. Error is a percentage of the Frobenius norm of the published change. Smaller is better.

| Release | Phase | Lowest other | Other error | Phase / other | Overall lowest |
|---|---|---|---|---|---|
| 1 | 18.11753% | continue | 18.12637% | 0.999512 | phase |
| 2 | 16.55356% | random | 16.54090% | 1.000765 | random |
| 3 | 48.36132% | random | 48.36588% | 0.999906 | phase |
| 4 | 51.24006% | continue | 51.21475% | 1.000494 | continue |
| 5 | 50.89546% | random | 50.82695% | 1.001348 | random |
| 6 | 31.59305% | continue | 31.58149% | 1.000366 | continue |
| 7 | 50.84216% | continue | 50.82287% | 1.000380 | continue |
| 8 | 57.42888% | random | 57.43044% | 0.999973 | phase |
| 9 | 16.32663% | random | 16.30838% | 1.001119 | random |

The ratios compare against the best other method per release. The final two columns are separate tests for a useful reduction and closeness.

| Publisher | Ratio | At most 0.99 | At most 1.01 |
|---|---|---|---|
| sergiogmn | 0.999512 | False | True |
| AtomicChat | 1.000765 | False | True |
| harness-hub | 1.000582 | False | True |
| Chris0105 | 1.000366 | False | True |
| Asilarkness | 1.000380 | False | True |
| nielsr | 0.999973 | False | True |
| Episte | 1.001119 | False | True |

## Relative errors for every method

### After applying the actual Q16 change

| Method | Grouped | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| four8 | 38.15793 | 25.4636 | 23.8501 | 56.5748 | 60.1528 | 59.7546 | 37.2952 | 59.7847 | 63.4103 | 23.3274 |
| byte4 | 44.55480 | 30.3519 | 29.2297 | 65.7457 | 69.8638 | 69.7537 | 43.0207 | 70.0278 | 69.7104 | 27.3386 |
| twist | 30.43619 | 18.3768 | 16.7478 | 48.6839 | 51.5854 | 51.2188 | 31.8055 | 51.2206 | 57.6486 | 16.5827 |
| free | 30.20361 | 18.1685 | 16.5727 | 48.4158 | 51.2494 | 50.9065 | 31.6003 | 50.8676 | 57.4584 | 16.4336 |
| continue | 30.17057 | 18.1264 | 16.5475 | 48.3805 | 51.2147 | 50.8738 | 31.5815 | 50.8229 | 57.4375 | 16.4122 |
| pair | 30.18249 | 18.1394 | 16.5520 | 48.4039 | 51.2423 | 50.8961 | 31.5901 | 50.8416 | 57.4556 | 16.4177 |
| phase | 30.15083 | 18.1175 | 16.5536 | 48.3613 | 51.2401 | 50.8955 | 31.5931 | 50.8422 | 57.4289 | 16.3266 |
| random | 30.14469 | 18.1343 | 16.5409 | 48.3659 | 51.2429 | 50.8269 | 31.5903 | 50.8419 | 57.4304 | 16.3084 |
| shear | 30.18160 | 18.1385 | 16.5529 | 48.3988 | 51.2346 | 50.8936 | 31.5928 | 50.8403 | 57.4537 | 16.4155 |
| general | 30.18117 | 18.1384 | 16.5494 | 48.4015 | 51.2377 | 50.8922 | 31.5905 | 50.8413 | 57.4545 | 16.4175 |

### Decoded factors before the final lattice rounding

| Method | Grouped | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 |
|---|---|---|---|---|---|---|---|---|---|---|
| four8 | 38.08460 | 25.4457 | 23.8271 | 56.3390 | 60.0359 | 59.6156 | 37.0855 | 59.7623 | 63.2622 | 23.3127 |
| byte4 | 44.49014 | 30.3368 | 29.2106 | 65.5420 | 69.7634 | 69.6343 | 42.8384 | 70.0085 | 69.5752 | 27.3260 |
| twist | 30.35106 | 18.3518 | 16.7147 | 48.4089 | 51.4487 | 51.0560 | 31.5582 | 51.1954 | 57.4846 | 16.5614 |
| free | 30.11807 | 18.1432 | 16.5390 | 48.1389 | 51.1132 | 50.7439 | 31.3521 | 50.8412 | 57.2953 | 16.4121 |
| continue | 30.08506 | 18.1012 | 16.5141 | 48.1051 | 51.0769 | 50.7113 | 31.3326 | 50.7969 | 57.2734 | 16.3908 |
| pair | 30.09689 | 18.1141 | 16.5180 | 48.1269 | 51.1042 | 50.7335 | 31.3419 | 50.8152 | 57.2922 | 16.3964 |
| phase | 30.06497 | 18.0920 | 16.5197 | 48.0855 | 51.1022 | 50.7328 | 31.3426 | 50.8158 | 57.2663 | 16.3051 |
| random | 30.05919 | 18.1088 | 16.5071 | 48.0897 | 51.1049 | 50.6667 | 31.3423 | 50.8153 | 57.2667 | 16.2870 |
| shear | 30.09607 | 18.1136 | 16.5194 | 48.1228 | 51.0984 | 50.7303 | 31.3430 | 50.8139 | 57.2908 | 16.3941 |
| general | 30.09538 | 18.1128 | 16.5155 | 48.1250 | 51.1010 | 50.7297 | 31.3417 | 50.8151 | 57.2898 | 16.3961 |

## Fitting and independent replay

Each row summarizes 27 full matrices. Relative target errors from the rank bound and nearest unconstrained grid are pooled by squared error and energy within a release, then averaged geometrically by publisher. The rank bound applies before final rounding only. Grid is the distance to the independently nearest Q16 steps. Changes are summed over the 27 first installs, excluding the repeats. Bytes count expanded factor arrays in binary64.

| Method | Ranks | Rank bound | Grid | Rounding alone | Changed | Near ties | Max bytes |
|---|---|---|---|---|---|---|---|
| four8 | 8–8 | 33.19803% | 1.93444% | 1.93404% | 180,603,058 | 4 | 344,064 |
| byte4 | 4–4 | 44.47486% | 1.93444% | 1.93415% | 177,831,011 | 3 | 172,032 |
| twist | 11–18 | 21.24747% | 1.93444% | 1.93452% | 181,346,909 | 6 | 774,144 |
| free | 11–19 | 20.95483% | 1.93444% | 1.93441% | 181,368,309 | 3 | 817,152 |
| continue | 11–19 | 20.95483% | 1.93444% | 1.93435% | 181,370,498 | 5 | 817,152 |
| pair | 11–19 | 20.95483% | 1.93444% | 1.93429% | 181,371,139 | 4 | 817,152 |
| phase | 11–19 | 20.95483% | 1.93444% | 1.93442% | 181,367,096 | 4 | 817,152 |
| random | 11–19 | 20.95483% | 1.93444% | 1.93432% | 181,370,154 | 3 | 817,152 |
| shear | 11–19 | 20.95483% | 1.93444% | 1.93434% | 181,373,098 | 0 | 817,152 |
| general | 11–19 | 20.95483% | 1.93444% | 1.93424% | 181,375,508 | 1 | 817,152 |

The independent check sums in another order. For cells within 1e−8 of a rounding tie it checks the alternate sum against the declared product and defers to that product for the final comparison.

### Median seconds to fit and milliseconds to deploy a single projection

The first timing is local to the optimizer. Cumulative includes the shared decomposition, candidate menu and initial free path as appropriate. Witness is an additional read-only check including its decode. First install includes the public squared error calculation. Every transition checks digests and preflights the full site.

| Method | Local s | Cumulative s | Witness ms | Install ms | Undo ms | Repeat ms | Undo ms |
|---|---|---|---|---|---|---|---|
| four8 | 0.0026 | 0.0136 | 67.63 | 65.17 | 42.71 | 42.67 | 42.71 |
| byte4 | 0.0017 | 0.0128 | 63.56 | 64.69 | 42.36 | 42.33 | 42.30 |
| twist | 1.3667 | 1.9649 | 77.70 | 68.43 | 46.06 | 46.11 | 46.05 |
| free | 1.2961 | 1.8968 | 77.11 | 67.50 | 45.06 | 45.08 | 45.00 |
| continue | 1.9435 | 3.8357 | 77.18 | 67.65 | 45.16 | 45.02 | 45.08 |
| pair | 2.0093 | 3.9058 | 76.68 | 67.39 | 45.07 | 45.02 | 44.99 |
| phase | 2.2155 | 4.0847 | 76.63 | 67.35 | 45.02 | 45.02 | 45.02 |
| random | 2.2232 | 4.0834 | 76.89 | 67.40 | 45.03 | 45.01 | 45.14 |
| shear | 2.1992 | 4.1040 | 76.91 | 67.42 | 45.02 | 44.96 | 45.01 |
| general | 2.2115 | 4.1201 | 76.65 | 67.46 | 45.02 | 45.05 | 45.06 |

## Which candidates survived?

Counts pool every visit. Pair choices are unchanged, identity, first alternative, second alternative. Single choices are unchanged, ordinary, midway, extrapolated. A fallback uses the two original single updates on a singular pair. Each iteration also uses singles for odd ranks. The final column measures errors in the proposed unquantized change of basis.

| Method | Pairs | Singles | Fallback | Vector fits | Basis checks | Max difference |
|---|---|---|---|---|---|---|
| continue | 0, 0, 0, 0 | 223, 4647, 2, 0 | 0 | 14616 | 0 | 0 |
| pair | 480, 487, 203, 0 | 13, 178, 1, 0 | 0 | 14616 | 0 | 0 |
| phase | 608, 534, 21, 7 | 16, 176, 0, 0 | 0 | 14616 | 2340 | 2.43e-15 |
| random | 595, 560, 8, 7 | 11, 181, 0, 0 | 0 | 14616 | 2340 | 2.3e-15 |
| shear | 616, 340, 102, 112 | 7, 185, 0, 0 | 0 | 14616 | 2340 | 2.32e-15 |
| general | 625, 307, 116, 122 | 9, 183, 0, 0 | 0 | 14616 | 2340 | 2.85e-15 |

Clock time was 902.97 s, including 42.49 s reading the three initial states and 359.81 s acquiring the pinned factors. The process peaked at 635,879,424 bytes. The packets each cost 21,760 bytes, in addition to the indicated static tables and workspace. No prompts or model answers were used.
