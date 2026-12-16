# Delaying an internal read by one visit

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| echo1 | 0 | 7 | 15 | 0 | 15 | 16 |
| current1 | 5 | 5 | 15 | 0 | 10 | 16 |
| head1 | 8 | 8 | 15 | 1 | 8 | 13 |
| offset1 | 0 | 0 | 15 | 0 | 15 | 16 |

| Arm | B | Selected step | Validation loss | Fact RMS | Prefill + decode s | Peak stored scalars |
|---|---:|---:|---:|---:|---:|---:|
| echo1 | 3,016 | 16 | 0.31469 | 0.984 | 103.87 | 6,672 |
| current1 | 3,016 | 16 | 0.26674 | 1.472 | 119.84 | 0 |
| head1 | 3,496 | 16 | 0.26168 | 1.664 | 116.64 | 0 |
| offset1 | 1,576 | 16 | 0.26061 | 1.657 | 116.28 | 0 |

Validation choice offset1. Additional orders eligible — no.

Wall 1958.52 s. Peak RSS 28,869,048 KiB. Calls include the factual probes. No timing inference.
