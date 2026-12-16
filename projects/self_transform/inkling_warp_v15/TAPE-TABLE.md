# Terminal correction from shared model features

| Arm | Native /16 | With translator | Kept /15 | Wins | Losses | Changed texts |
|---|---:|---:|---:|---:|---:|---:|
| now | 15 | 15 | 15 | 0 | 0 | 14 |
| last | 15 | 15 | 15 | 0 | 0 | 11 |
| tape | 14 | 14 | 13 | 0 | 1 | 6 |

Wins and losses relative to the existing 15/16 full edit. One shared capture 90.12 s and 29,534,472 bytes of features and target IDs.

| Arm | Packet B | Decoded B | Step | Validation NLL | Fit s | Generate s | Generated |
|---|---:|---:|---:|---:|---:|---:|---:|
| now | 13876 | 55308 | 32 | 0.07981 | 25.95 | 116.08 | 741 |
| last | 13888 | 55320 | 32 | 0.06907 | 23.67 | 108.04 | 680 |
| tape | 13912 | 55344 | 32 | 0.06792 | 23.82 | 109.04 | 665 |

| Frontier | Shared state digest prefix | Existing cache B | Extra h B | Distinct next logits |
|---|---|---:|---:|---:|
| 0 | a0c5dba8ce7639a6 | 112,952,032 | 27,648 | 4 |
| 1 | 5b38a7e033b3f4b0 | 112,952,032 | 27,648 | 4 |

Total time 718.5 s and peak 21.62 GiB.
