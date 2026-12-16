# Constrained generation on all 128 assistant requests

| Method | Action | Count | Roles | Values | Fields | Complete | Won | Lost | Worst retained /15 | Expanded parameters B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| catalog | 96 | 79 | 50 | 56 | 42 | 36 | 13 | 44 | 15 | 0 |
| atlas | 117 | 89 | 68 | 77 | 63 | 60 | 18 | 25 | 15 | 0 |
| near | 118 | 99 | 75 | 83 | 70 | 68 | 16 | 15 | 15 | 0 |
| shared | 117 | 99 | 76 | 83 | 68 | 63 | 21 | 25 | 15 | 48416 |

Wins and losses against the 67-call composite. All requests ended in a legal call.

| Method | agenda | inbox | media | travel | local | general |
|---|---:|---:|---:|---:|---:|---:|
| catalog | 6 | 3 | 5 | 5 | 5 | 12 |
| atlas | 9 | 12 | 7 | 8 | 8 | 16 |
| near | 10 | 13 | 7 | 8 | 13 | 17 |
| shared | 8 | 10 | 8 | 11 | 9 | 17 |

| Method | Versus | Gained | Lost | Net |
|---|---|---:|---:|---:|
| catalog | original catalog | 17 | 0 | 17 |
| atlas | original atlas | 9 | 0 | 9 |
| near | original near | 9 | 0 | 9 |
| shared | original shared | 2 | 0 | 2 |

| Method | Input tokens | Prefill nodes | Generated | Prefill s | Decode s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| catalog | 16,926 | 3,636 | 1,819 | 157.75 | 198.26 | 653,526,704 |
| atlas | 36,258 | 6,333 | 1,783 | 278.24 | 239.40 | 1,194,593,296 |
| near | 31,453 | 18,605 | 1,781 | 834.33 | 251.39 | 849,840,584 |
| shared | 16,926 | 3,636 | 1,784 | 158.82 | 198.22 | 653,526,704 |

Trial wall 3049.14 s, peak 21,998,640 KiB.
