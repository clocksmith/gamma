# Constrained generation on all 128 assistant requests

| Method | Action | Count | Roles | Values | Fields | Complete | Won | Lost | Worst retained /15 | Expanded parameters B |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| plain | 108 | 82 | 53 | 62 | 49 | 43 | 13 | 37 | 15 | 55332 |
| values | 108 | 77 | 48 | 58 | 43 | 37 | 10 | 40 | 15 | 55332 |
| context | 101 | 80 | 45 | 55 | 38 | 33 | 9 | 43 | 15 | 57960 |
| focused | 97 | 85 | 50 | 63 | 45 | 33 | 10 | 44 | 14 | 57960 |

Wins and losses against the 67-call composite. All requests ended in a legal call.

| Method | agenda | inbox | media | travel | local | general |
|---|---:|---:|---:|---:|---:|---:|
| plain | 7 | 8 | 6 | 4 | 4 | 14 |
| values | 4 | 9 | 8 | 3 | 0 | 13 |
| context | 5 | 4 | 7 | 3 | 4 | 10 |
| focused | 4 | 3 | 6 | 4 | 0 | 16 |

| Method | Versus | Gained | Lost | Net |
|---|---|---:|---:|---:|
| values | plain | 7 | 13 | -6 |
| focused | context | 10 | 10 | 0 |
| context | plain | 4 | 14 | -10 |
| focused | values | 5 | 9 | -4 |

| Method | Input tokens | Prefill nodes | Generated | Prefill s | Decode s | Peak cache B |
|---|---:|---:|---:|---:|---:|---:|
| plain | 16,926 | 3,636 | 1,711 | 159.41 | 192.21 | 653,526,704 |
| values | 16,926 | 3,636 | 1,580 | 158.24 | 175.77 | 653,526,704 |
| context | 16,926 | 3,636 | 1,476 | 160.24 | 156.31 | 653,526,704 |
| focused | 16,926 | 3,636 | 1,663 | 159.55 | 182.77 | 653,526,704 |

Trial wall 2091.04 s, peak 21,360,904 KiB.
