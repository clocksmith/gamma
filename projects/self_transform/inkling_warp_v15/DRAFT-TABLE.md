# Proposals along previously generated answers

| Arm | Rule | One / two / three input calls | Replays of one / two | Matched drafts |
|---|---|---|---|---:|
| fresh | local | 377 / 0 / 195 | 126 / 42 | 96/390 |
| fresh | suffix | 84 / 7 / 333 | 185 / 66 | 259/673 |
| fresh | many | 64 / 7 / 339 | 183 / 68 | 270/685 |
| fresh | vote | 84 / 4 / 341 | 189 / 73 | 253/686 |
| fresh | route | 84 / 3 / 319 | 153 / 76 | 272/641 |
| timed | local | 387 / 0 / 182 | 117 / 44 | 86/364 |
| timed | suffix | 82 / 7 / 324 | 177 / 66 | 257/655 |
| timed | many | 63 / 7 / 331 | 179 / 64 | 266/669 |
| timed | vote | 82 / 4 / 325 | 173 / 68 | 259/654 |
| timed | route | 82 / 4 / 307 | 147 / 66 | 272/618 |
| shots | local | 385 / 0 / 176 | 116 / 41 | 79/352 |
| shots | suffix | 81 / 0 / 317 | 160 / 72 | 257/634 |
| shots | many | 66 / 0 / 325 | 163 / 75 | 262/650 |
| shots | vote | 81 / 0 / 315 | 155 / 76 | 259/630 |
| shots | route | 81 / 0 / 300 | 133 / 75 | 272/600 |

| Arm | Greedy | Price of two / three | Best text + replay | Best text + cut | Route + cut | Gain vs same cut |
|---|---:|---|---|---|---:|---:|
| fresh | 668 | 1 / 1 | many 661 | many 410 | 406 | 0.98% |
| fresh | 668 | 1.5 / 2 | greedy 668 | greedy 668 | 726.5 | -8.76% |
| fresh | 668 | 2 / 3 | greedy 668 | greedy 668 | 1047 | -56.74% |
| timed | 655 | 1 / 1 | many 644 | many 401 | 393 | 2.00% |
| timed | 655 | 1.5 / 2 | greedy 655 | greedy 655 | 702 | -7.18% |
| timed | 655 | 2 / 3 | greedy 655 | greedy 655 | 1011 | -54.35% |
| shots | 640 | 1 / 1 | vote 627 | many 391 | 381 | 2.56% |
| shots | 640 | 1.5 / 2 | greedy 640 | greedy 640 | 681 | -6.41% |
| shots | 640 | 2 / 3 | greedy 640 | greedy 640 | 981 | -53.28% |

Each price is relative to one decode call. No prompt, switch, draft or commit costs. No wall clocks.
