# Six outer experts during decoding only

All 96 initial score vectors match the eight-expert run. All 64 probe traces reproduced.

| Arm | Native 8 | Native 6 | Gained | Lost | Texts changed | Output tokens 8 / 6 | Upload GB 8 / 6 | Uploaded MB per tail step 8 / 6 | Total s 8 / 6 | Peer ms 8 / 6 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| timed | 16 | 16 | 0 | 0 | 0 | 671.00 / 671.00 | 354.02 / 280.00 | 540.48 / 427.47 | 185.76 / 169.86 | 0.00 / 0.00 |
| fresh | 16 | 16 | 0 | 0 | 4 | 684.00 / 684.00 | 359.74 / 285.27 | 538.54 / 427.06 | 189.34 / 172.24 | 0.00 / 0.00 |
| shots | 16 | 16 | 0 | 0 | 1 | 656.00 / 656.00 | 360.79 / 286.88 | 563.73 / 448.25 | 185.83 / 170.21 | 0.00 / 0.00 |

Each width ran in a different session. Upload per tail step includes the varying prefill suffix. Times are descriptive. The probe tests end at first logits.

| Arm | Upload reduction % | Per tail step % | Eligible |
|---|---:|---:|---|
| timed | +20.91 | +20.91 | yes |
| fresh | +20.70 | +20.70 | yes |
| shots | +20.49 | +20.49 | yes |

Eligible for new comparisons include timed, fresh, shots.
