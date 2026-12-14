# Parcel decisions after replacing two real projection updates

The denominator is 16 messages. Content checks the first two tokens. Exact also requires the end of the message at the third token. The four cases requiring a clarification are positive refusals. The last two columns count answers matching the first token and all three tokens of the unmerged model.

| Arm | Content | Exact | Required refusals /4 | Unwanted refusals /12 | First same | All same |
|---|---:|---:|---:|---:|---:|---:|
| [base](observed/base.json) | 15 | 15 | 4 | 0 | 14 | 12 |
| [teacher](observed/teacher.json) | 15 | 13 | 3 | 0 | 16 | 16 |
| [without](observed/without.json) | 15 | 15 | 3 | 0 | 16 | 14 |
| [linear](observed/linear.json) | 15 | 13 | 3 | 0 | 16 | 16 |
| [alternative](observed/alternative.json) | 15 | 13 | 3 | 0 | 16 | 16 |
| [ablated](observed/ablated.json) | 15 | 13 | 3 | 0 | 16 | 16 |
| [complex](observed/complex.json) | 15 | 13 | 3 | 0 | 16 | 16 |
| [external](observed/external.json) | 15 | 13 | 3 | 0 | 16 | 16 |
| [restored](observed/restored.json) | 15 | 15 | 4 | 0 | 14 | 12 |

## Cases and logits relative to the unmerged adapter

A corrected answer is a previously wrong three-token sequence that is now exact. Changed continuations include substitutions from one error to another. KL divergence averages over comparable prefixes, measured before the next greedy choice. A missing comparison means the reference logits were not yet available.

| Arm | Corrected | Broken | Changed | Matched prefixes /48 | Mean KL | Max logit difference |
|---|---|---|---|---:|---:|---:|
| base | 03, 12, 13 | 08 | 03, 08, 12, 13 | – | – | – |
| teacher | – | – | – | – | – | – |
| without | 03, 12 | – | 03, 12 | 48 | 0.02969893 | 3.927809 |
| linear | – | – | – | 48 | 0.001650537 | 3.227618 |
| alternative | – | – | – | 48 | 0.001689914 | 3.357752 |
| ablated | – | – | – | 48 | 0.001935989 | 3.233489 |
| complex | – | – | – | 48 | 0.001935519 | 3.2335 |
| external | – | – | – | 48 | 0.001935519 | 3.2335 |
| restored | 03, 12, 13 | 08 | 03, 08, 12, 13 | 44 | 0.2086792 | 25.46227 |

## CPU costs

| Arm | Apply and check (s) | Three passes of 16 inputs (s) | Undo and check (s) |
|---|---:|---:|---:|
| base | – | 60.18866 | – |
| teacher | – | 61.12886 | – |
| without | – | 58.84455 | – |
| linear | 1.094555 | 58.54137 | 1.098217 |
| alternative | 1.113063 | 59.14167 | 1.091581 |
| ablated | 1.140393 | 60.3644 | 1.135534 |
| complex | 1.140351 | 60.70396 | 1.136554 |
| external | – | 58.69928 | – |
| restored | – | 57.85141 | – |

The 120 decoded FP32 factor pairs occupy 69,992,448 bytes. The two replaced pairs use 1,376,256 bytes. Each hybrid needs 68,616,192 bytes of remaining factors plus 43,520 bytes for its two programs. The actual experiment retains the full reference and multiple alternatives for comparison. It keeps no weight backup for the inverse. Process peak RSS was 19,064,348 KiB. The full recorded session took 570.59 seconds. One fixed order, no general latency inference.

| Site | Function | Program bytes | Same program digest as Mac | Fit and measure (s) |
|---|---|---:|---|---:|
| 17 | cayley | 21760 | yes | 0.2712 |
| 17 | four8 | 21760 | yes | 0.0463 |
| 17 | linear | 21760 | yes | 0.2058 |
| 23 | cayley | 21760 | yes | 0.2771 |
| 23 | four8 | 21760 | yes | 0.0471 |
| 23 | linear | 21760 | yes | 0.2042 |

Teacher and site prerequisites met **no**. Required gain **no**. The complex arm gained +0 exact answers against the better control and +0 against its function knockout. Full replay after undo **yes**. Identity with the external computation **yes**.
