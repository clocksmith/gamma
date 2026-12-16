# Intervening on recurrent messages

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| exchange1 | 14 | 15 | 14 | 1 | 2 | 9 |
| diagonal1 | 14 | 16 | 15 | 1 | 2 | 11 |
| offset1 | 16 | 16 | 12 | 1 | 0 | 3 |

| Arm | B | Selected step | Validation loss | Fact RMS | Prefill + decode s | Adjusted rows |
|---|---:|---:|---:|---:|---:|---:|
| exchange1 | 2,728 | 16 | 0.20972 | 2.233 | 111.97 | 49,176 |
| diagonal1 | 2,728 | 16 | 0.20044 | 2.278 | 112.53 | 48,960 |
| offset1 | 2,728 | 16 | 0.10531 | 4.253 | 111.92 | 48,480 |

Validation choice offset1. Additional orders eligible — no.

Wall 1471.70 s. Peak RSS 29,250,248 KiB. Adjusted rows include the factual probes. No timing inference.
