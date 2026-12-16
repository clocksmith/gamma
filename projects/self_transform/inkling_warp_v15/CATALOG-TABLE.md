# Prompt and retrieval coverage on 128 open requests

| Desk | Cases | Catalog | Atlas | Near | Best per desk | Any prompt | Best text | Any method |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| agenda | 24 | 2 | 8 | 7 | 8 | 11 | 10 | 14 |
| inbox | 20 | 1 | 11 | 12 | 12 | 13 | 9 | 14 |
| media | 20 | 3 | 7 | 7 | 7 | 9 | 2 | 10 |
| travel | 20 | 3 | 6 | 7 | 7 | 10 | 6 | 12 |
| local | 20 | 2 | 5 | 11 | 11 | 12 | 5 | 13 |
| general | 24 | 8 | 14 | 15 | 15 | 16 | 6 | 17 |
| all | 128 | 19 | 51 | 59 | 60 | 71 | 38 | 80 |

Desks reaching 80% with a single prompt policy chosen in hindsight: 0/6.

| Method | Exact | Action | Ordered fields | Parses | Ended | Action right but call wrong |
|---|---:|---:|---:|---:|---:|---:|
| catalog | 19 | 92 | 20 | 118 | 121 | 73 |
| atlas | 51 | 115 | 54 | 125 | 125 | 64 |
| near | 59 | 118 | 61 | 127 | 127 | 59 |

| Method | Input tokens | Prefill nodes | Generated | Prefill s | Decode s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| catalog | 16,926 | 3,636 | 2,347 | 158.46 | 317.46 | 653,526,704 |
| atlas | 36,258 | 6,333 | 2,037 | 277.61 | 286.00 | 1,194,593,296 |
| near | 31,453 | 18,605 | 1,931 | 836.23 | 277.60 | 849,840,584 |

Wall time 2477.7 s. Peak RSS 21,951,624 KiB.

Best per desk and best text use hindsight at the desk level. Any prompt and any method use hindsight for each request. Any method includes all six text predictions. Timings describe this run only.
