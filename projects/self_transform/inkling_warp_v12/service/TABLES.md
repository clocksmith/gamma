# Independent decisions on one development set

The same 64 requests enter every row. Channel and state are the two bits of one winning letter. Joint requires both. Free counts the exact letter as the unrestricted next token. A lost fact is a new error on a previously correct binary probe. A dash means the measurement does not apply.

| Alternative | Channel | State | Joint | Free | A, B, C, D | Facts lost |
|:--|--:|--:|--:|--:|:--|--:|
| raw | 29 | 22 | 8 | 8 | 17, 22, 25, 0 | – |
| frequency | 32 | 32 | 16 | – | 64, 0, 0, 0 | – |
| odds | 28 | 29 | 13 | – | 21, 21, 18, 4 | – |
| words | 63 | 51 | 50 | – | 24, 9, 21, 10 | – |
| trigram | 51 | 57 | 47 | – | 13, 22, 20, 9 | – |
| ridge | 51 | 60 | 47 | – | 12, 19, 18, 15 | – |
| rule | 61 | 58 | 55 | 55 | 21, 14, 15, 14 | – |
| shots | 33 | 32 | 17 | 17 | 63, 0, 1, 0 | – |
| float-channel | 35 | 33 | 14 | 14 | 33, 0, 30, 1 | 0 |
| float-state | 31 | 45 | 24 | 24 | 0, 19, 39, 6 | 0 |
| float-joint | 32 | 34 | 18 | 18 | 0, 0, 62, 2 | 0 |
| byte-channel | 37 | 32 | 16 | 16 | 35, 0, 29, 0 | 0 |
| byte-state | 25 | 41 | 17 | 17 | 0, 39, 25, 0 | 0 |
| byte-joint | 33 | 35 | 18 | 18 | 0, 7, 57, 0 | 0 |

The rule gives the complete instruction. Shots adds eight examples with one attribute known per example. Words is a pair of explicit keyword checks. Trigram retrieves one fitting example per bit. Ridge learns two linear readouts of the unedited hidden state. Odds learns a threshold per bit. Float and byte denote rank four and rank two unmerged adapters. A solo adapter receives only its own labels.

## Training and selection

An epoch hit count uses changing parameters. Fit and Dev score the frozen last update. Bytes include both the header and the SHA-256 trailer. Live counts decoded factors in host memory.

| Arm | Epoch losses | Epoch hits | Fit | Dev | Net vs raw | Packet | Live | Charged seconds | Admitted |
|:--|:--|:--|--:|--:|--:|--:|--:|--:|:--|
| float-channel | 0.70620, 0.57939, 0.49279 | 35, 44, 44 | 48 | 35 | 6 | 258096 | 258048 | 455.58 | no |
| byte-channel | 0.70132, 0.64894, 0.60473 | 38, 36, 41 | 41 | 37 | 8 | 32352 | 129024 | 455.55 | – |
| float-state | 0.80001, 0.64252, 0.52553 | 34, 39, 54 | 53 | 45 | 23 | 258096 | 258048 | 470.94 | no |
| byte-state | 0.79677, 0.63692, 0.55278 | 36, 45, 55 | 56 | 41 | 19 | 32352 | 129024 | 473.89 | – |

Each charge counts the shared initial gradient on 64 fitting cases and 24 eight-case updates. Only the full teacher controls eligibility. Each threshold requires at least 48 correct, at least 12 additional correct answers net over raw and at most one lost fact.

For the float adapters, combining the two separate predictions gave 24 correct letters. Simultaneous activation gave 18, losing 18 and gaining 12.

For the byte adapters, combining the two separate predictions gave 25 correct letters. Simultaneous activation gave 18, losing 18 and gaining 11.

## Site gradients at the initial weights

Coverage is the squared Frobenius share of the leading four singular values. The gradient check compares summing the individual call contributions with differentiating the shared tensor.

| Skill | Layer | Uses | Relative error | Rank-four coverage |
|:--|--:|--:|--:|--:|
| channel | 11 | 3 | 4.51e-08 | 88.9764% |
| channel | 17 | 3 | 4.49e-08 | 94.1873% |
| channel | 23 | 1 | 0 | 99.9527% |
| state | 11 | 3 | 4.53e-08 | 90.9080% |
| state | 17 | 3 | 4.45e-08 | 94.9392% |
| state | 23 | 1 | 0 | 99.9868% |

## Session

Context counts all input positions. Nodes count distinct token prefixes within each group of eight. Forward seconds include prefix construction, model execution and the full vocabulary projection. This fixed execution order cannot establish a speed difference.

| Model calls | Context | Nodes | Forward seconds |
|:--|--:|--:|--:|
| raw | 3363 | 1484 | 64.529 |
| rule | 5795 | 1788 | 77.935 |
| shots | 14243 | 2844 | 124.371 |
| float-channel | 3363 | 1484 | 63.531 |
| float-state | 3363 | 1484 | 63.899 |
| float-joint | 3363 | 1484 | 63.344 |
| byte-channel | 3363 | 1484 | 63.673 |
| byte-state | 3363 | 1484 | 63.603 |
| byte-joint | 3363 | 1484 | 63.976 |

The entire CPU session took 2801.59 seconds and peaked at 29.032 GiB process RSS. The opening and closing SHA-256 over the three projections was `bc571fffd7e9061347c136e88631b428aff60dd37b9eb4cb25852aac5f4724cc`. The initial and final factual logits also matched over the whole vocabulary.
