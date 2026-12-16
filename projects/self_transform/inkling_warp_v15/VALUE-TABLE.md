# One standalone value program

Two signed-byte vectors 1024 + 2304 B. 24 signed three-byte gains. Header 8 B. Digest 32 B. Total 3,440 B. The timed variant also takes a schedule choice.

| Variant | Native | With translator | Kept | Wins | Losses | Text changes |
|---|---:|---:|---:|---:|---:|---:|
| plain | 15 | 15 | 15 | 1 | 1 | 3 |
| timed | 9 | 9 | 15 | 1 | 7 | 12 |

Relative to the full attention edit at trained strength. All unscaled value outputs, first logits, token-ID digests and active factual logits match the earlier mask.

| Variant | Lost | Gained | Factual RMS | Generate s |
|---|---|---|---:|---:|
| plain | signal | star | 2.1970 | 120.04 |
| timed | amber, boulder, cliff, field, park, signal, yacht | star | 2.0178 | 117.91 |
