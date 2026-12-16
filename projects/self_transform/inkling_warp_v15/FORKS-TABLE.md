# Which decisions lose the answer?

Validation, 64 reference paths. The 422 choices are measured with every earlier token supplied correctly.

| Program | Complete | First wrong action | Name | Copied token | Next field | End | Top two | Top four |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| base | 16 | 16 | 24 | 1 | 3 | 4 | 44 | 60 |
| plain | 24 | 5 | 23 | 4 | 7 | 1 | 47 | 60 |
| values | 23 | 9 | 17 | 4 | 8 | 3 | 46 | 59 |
| context | 19 | 12 | 19 | 5 | 9 | 0 | 43 | 55 |
| focused | 18 | 14 | 20 | 3 | 6 | 3 | 50 | 61 |

Top two and four count whole paths with every required choice inside that many candidates. A fixed-width beam need not recover them.

| Program | Action errors /112 | Name errors /114 | Copy errors /143 | Next field /28 | End /25 |
|---|---:|---:|---:|---:|---:|
| base | 16 | 40 | 5 | 5 | 16 |
| plain | 5 | 36 | 8 | 10 | 4 |
| values | 10 | 32 | 8 | 17 | 3 |
| context | 12 | 33 | 13 | 19 | 1 |
| focused | 15 | 33 | 8 | 9 | 3 |

## Can turning the edit off at some stages help?

A selects the action, N selects and finishes names, F begins a value, B extends or closes it. All schedules were compared on this same validation set. Selection is optimistic.

| Program | Stages on | Correct | Gain over better standalone | Perfect selection per answer | Perfect selection per token |
|---|---|---:|---:|---:|---:|
| plain | ANB | 25 | 1 | 28 | 30 |
| values | ANB | 24 | 1 | 30 | 32 |
| context | AN | 23 | 4 | 24 | 31 |
| focused | NB | 21 | 3 | 25 | 28 |

Eligible schedule: none

With all four packets, best fixed choice by stage 29. Perfect choice by request 32. Perfect choice by token 37.

Capture and scoring 214.32 s. Peak RSS 20,777,380 KiB. Every reference activation hash and restored model and factual logit hash matched.
