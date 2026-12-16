# Fresh circuit fits

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| attention1 | 16 | 16 | 15 | 1 | 0 | 16 |
| attention2 | 16 | 16 | 15 | 1 | 0 | 4 |
| attention3 | 14 | 14 | 15 | 0 | 1 | 14 |
| gate1 | 0 | 9 | 15 | 0 | 15 | 16 |
| middlekv1 | 3 | 7 | 15 | 0 | 12 | 16 |
| down1 | 5 | 5 | 15 | 1 | 11 | 16 |

| Arm | Packet B | FP32 data B | Best step | Validation loss | Decode incl. prefill s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| attention1 | 12,360 | 48,416 | 16 | 0.19018 | 111.03 | 615,777,872 |
| attention2 | 12,360 | 48,416 | 16 | 0.17375 | 111.43 | 615,777,872 |
| attention3 | 12,360 | 48,416 | 16 | 0.19293 | 110.20 | 615,777,872 |
| gate1 | 2,568 | 9,824 | 16 | 0.46766 | 103.43 | 615,777,872 |
| middlekv1 | 6,792 | 26,720 | 16 | 0.25612 | 110.36 | 615,777,872 |
| down1 | 13,960 | 55,392 | 16 | 0.24822 | 119.60 | 615,777,872 |

Three attention seeds span 2 requests. Distinct qualifying site sets 1. Recurrent K/V is nested inside Q/K/V. Both together count once.

Wall 3258.79 s. Peak RSS 33,258,668 KiB. Single engineering clocks include routing measurements on expert arms. No timing qualification follows from these values.
