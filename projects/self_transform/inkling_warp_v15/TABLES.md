# ST15 | Hemlock development only

Wins, losses and changed texts are paired with the installed ST14 shared rank-one packet. Native and translated totals each use 16 requests. Retention uses 15 previously correct probes.

| Arm | Native | Including translator | Kept | Wins | Losses | Changed texts |
|---|---:|---:|---:|---:|---:|---:|
| gates | 0 | 8 | 15 | 0 | 15 | 16 |
| qkv | 15 | 15 | 15 | 0 | 0 | 1 |
| external1 | 15 | 15 | 15 | 0 | 0 | 0 |
| neutral | 0 | 9 | 15 | 0 | 15 | 16 |
| base | 0 | 9 | 15 | 0 | 15 | 16 |
| external2 | 15 | 15 | 15 | 0 | 0 | 0 |

| CPU run | Total s | Correction s | Setup and removal ms | Conditional saving | Projection calls |
|---|---:|---:|---:|---:|---:|
| external1 | 122.8837 | 0.6661 | 0.1795 | 0.5422% | 20736 |
| neutral | 124.3786 | 0.6344 | 9.0168 | 0.5173% | 22464 |
| base | 113.2467 | – | – | – | – |
| external2 | 121.8883 | 0.6712 | 0.2338 | 0.5508% | 20736 |
