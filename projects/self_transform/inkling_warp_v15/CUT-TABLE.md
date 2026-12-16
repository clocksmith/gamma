| Arm | Retain / verify | Suffix invariant | Same committed KV | Same history | Same retained scores | Same next logits | Same next state |
|---|---:|---|---|---|---|---|---|
| base | 1/2 | yes | no | no | no | no | no |
| base | 1/3 | yes | no | no | no | no | no |
| base | 2/3 | yes | yes | yes | yes | yes | yes |
| fresh | 1/2 | yes | no | no | no | no | no |
| fresh | 1/3 | yes | no | no | no | no | no |
| fresh | 2/3 | yes | yes | yes | yes | yes | yes |
| reset | 1/2 | yes | no | no | no | no | no |

14 cuts. Middle two times 3.046 and 3.145 ms. Maximum 10.527 ms. Recorded buffer peak 13,927,689,728 B.

Changed a retained or following greedy choice in 0 of 14 cuts.

One cancellation restored the prefix. The three reset checks reproduced the original cases.
