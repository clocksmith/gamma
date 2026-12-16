### probe · 2 positions

| Arm | Logits equal to staged | Top choices agreeing with base | Calls | Outer bytes uploaded | Bytes avoided | Wall ms | Concurrent engine ms |
|---|---|---:|---:|---:|---:|---:|---:|
| base | yes | 2/2 | 96 | 3,604,829,184 | 0 | 1395.7 | 0.00 |
| zero | yes | 2/2 | 96 | 3,509,028,864 | 95,800,320 | 1172.4 | 0.00 |
| active | yes | 2/2 | 96 | 3,442,839,552 | 90,326,016 | 1583.5 | 0.00 |
| reset | yes | 2/2 | 96 | 3,509,028,864 | 95,800,320 | 1146.8 | 0.00 |

Host bank 8,790,736,896 B. Upload arena 1,082,916,864 B. Peak tracked GPU buffers 13,514,623,712 B. Highest sampled process RSS 9,589,329,920 B. Load including bank check 64.38 s.

### trace · 32 positions

| Arm | Logits equal to staged | Top choices agreeing with base | Calls | Outer bytes uploaded | Bytes avoided | Wall ms | Concurrent engine ms |
|---|---|---:|---:|---:|---:|---:|---:|
| base | yes | 32/32 | 1536 | 20,087,460,864 | 0 | 8818.4 | 0.00 |
| zero | yes | 32/32 | 1536 | 14,993,869,824 | 5,093,591,040 | 7664.7 | 0.00 |
| active | yes | 31/32 | 1536 | 14,848,303,104 | 5,167,494,144 | 7654.5 | 0.00 |
| reset | yes | 32/32 | 1536 | 14,993,869,824 | 5,093,591,040 | 7583.9 | 0.00 |

Host bank 8,790,736,896 B. Upload arena 1,082,916,864 B. Peak tracked GPU buffers 13,514,623,712 B. Highest sampled process RSS 9,668,198,400 B. Load including bank check 61.02 s.
