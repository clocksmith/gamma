# Two-pass controls

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| base2 | 0 | 5 | 8 | 0 | 15 | 16 |
| shots2 | 2 | 2 | 8 | 0 | 13 | 15 |

| Arm | Packet B | FP32 data B | Best step | Validation loss | Decode incl. prefill s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| base2 | 0 | 0 | – | – | 101.85 | 461,833,808 |
| shots2 | 0 | 0 | – | – | 165.67 | 1,271,149,408 |

Wall 369.41 s. Peak RSS 22,323,876 KiB. Single engineering clocks include routing measurements on expert arms. No timing qualification follows from these values.

## What changed with depth

Three-pass observations come from ST14 (base, four examples) and Arm V (Q/K/V). Prompt token counts sum over requests before trie sharing. Cold generation clocks are descriptive. Each row is one set of 16 requests.

| Input | Passes | Prefix tokens | Unique nodes | Generated | Ended | Parsed | Solved | Cache B | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Base | 3 | 1,303 | 1,048 | 624 | 16 | 0 | 0 | 615,777,872 | 112.76 |
| Base | 2 | 1,303 | 1,048 | 691 | 14 | 0 | 0 | 461,833,808 | 101.85 |
| Four examples | 3 | 8,183 | 2,357 | 656 | 16 | 16 | 16 | 1,694,864,224 | 196.64 |
| Four examples | 2 | 8,183 | 2,357 | 637 | 16 | 2 | 2 | 1,271,149,408 | 165.67 |
| Q/K/V | 3 | 1,303 | 1,048 | 671 | 16 | 16 | 15 | 615,777,872 | 111.84 |
| Q/K/V | 2 | 1,303 | 1,048 | 864 | 12 | 3 | 2 | 461,833,808 | 139.18 |

Two-pass survivors with four examples — cloud, cotton.

Two-pass survivors with q/k/v — amber, yacht.
