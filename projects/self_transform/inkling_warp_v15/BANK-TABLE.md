# Can decoding stay inside a fixed expert bank?

The expert bank holds 1,078,686,720 bytes. 622 goal positions for calibration. Recorded tensors 141,875,712 B. Setup through calibration 114.67 s.

| Layer | Experts | Original top eight retained % | Four | Eight | Pooled | Individual |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 8 | 45.92 | 0.7458 | 0.6469 | 0.6175 | 0.6132 |
| 1 | 8 | 44.69 | 0.6464 | 0.5235 | 0.4648 | 0.4572 |
| 2 | 10 | 38.57 | 0.8537 | 0.6856 | 0.5863 | 0.5820 |
| 3 | 10 | 34.36 | 0.7814 | 0.6495 | 0.5608 | 0.5561 |
| 4 | 12 | 41.42 | 0.8027 | 0.6292 | 0.5161 | 0.5119 |
| 5 | 11 | 38.26 | 0.6655 | 0.5491 | 0.5152 | 0.5085 |
| 18 | 13 | 83.54 | 0.2201 | 0.0647 | 0.0580 | 0.0565 |
| 19 | 13 | 61.98 | 0.3912 | 0.2770 | 0.2418 | 0.2289 |
| 20 | 21 | 83.94 | 0.2056 | 0.0594 | 0.0534 | 0.0520 |
| 21 | 23 | 80.95 | 0.2500 | 0.0815 | 0.0722 | 0.0693 |
| 22 | 20 | 69.37 | 0.4744 | 0.3377 | 0.3140 | 0.3107 |
| 23 | 21 | 66.72 | 0.3927 | 0.2851 | 0.2708 | 0.2553 |

Residuals are summed squared errors divided by the original mixture energy in that layer. Lower is better.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| four | 15 | 15 | 15 | 0 | 1 | 5 |
| eight | 15 | 15 | 15 | 0 | 1 | 5 |
| pooled | 11 | 11 | 15 | 0 | 5 | 8 |
| individual | 11 | 11 | 15 | 0 | 5 | 8 |

| Arm | B with specialist | Generation inputs | Top eight retained % | Decode s | Full check s |
|---|---:|---:|---:|---:|---:|
| four | 12,592 | 661 | 55.66 | 66.33 | 148.82 |
| eight | 12,592 | 665 | 56.45 | 66.22 | 148.53 |
| pooled | 12,640 | 657 | 56.90 | 65.24 | 147.35 |
| individual | 13,272 | 660 | 56.88 | 64.90 | 146.43 |

First eligible for a physical check: none. Individual gains clear the two-function gap: no.

Elapsed 727.61 s. Peak RSS 21,617,264 KiB. Full checks include factual probes, prefill, generation and recovery. Facts test prefill only. CPU simulation performs no GPU uploads and evaluates eight experts even for four.
