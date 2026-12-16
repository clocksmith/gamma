# How long does the packet have to be active?

Wins, losses and changed texts are relative to the 16/16 e101 reference.

| Intervention | Native | With translator | Facts | Wins | Losses | Text changes |
|---|---:|---:|---:|---:|---:|---:|
| literal | 0 | 0 | 15 | 0 | 16 | 16 |
| header | 14 | 14 | 15 | 0 | 2 | 16 |
| written | 3 | 3 | 15 | 0 | 13 | 15 |
| marker | 0 | 5 | 15 | 0 | 16 | 16 |
| late | 3 | 8 | 15 | 0 | 13 | 16 |

| Arm | Prompt nodes | Output tokens | Forced | Began fn | Edited positions | Prefill s | Decode s |
|---|---:|---:|---:|---:|---:|---:|---:|
| literal | 1048 | 864 | 16 | 16 | 0 | 47.179 | 82.584 |
| header | 1048 | 755 | 133 | 16 | 0 | 47.285 | 71.851 |
| written | 1048 | 783 | 0 | 16 | 1048 | 47.050 | 75.275 |
| marker | 1048 | 706 | 0 | 8 | 16 | 46.718 | 78.056 |
| late | 1048 | 684 | 0 | 8 | 684 | 47.276 | 72.481 |

Wall including validation 838.3 s. Timings are single observations.
