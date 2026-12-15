# One reversed reading pass | development scorecard

Paired wins count sentences mirror alone got entirely right. Losses count the reverse. Every method uses a 9,968-byte program. All 80 development documents are distinct. Selection used 64 different documents. The reserve is closed.

| Reader | State | Validation / 64 | Exact / 80 | Tokens / 1,182 | Mirror wins | Mirror losses | Net |
|---|---|---:|---:|---:|---:|---:|---:|
| forward | p3 | 1 | 2 | 952 | 4 | 1 | +3 |
| mirror | p3 | 1 | 5 | 957 | 0 | 0 | +0 |
| shuffle | p3 | 1 | 6 | 968 | 2 | 3 | -1 |
| open | p3 | 1 | 4 | 956 | 2 | 1 | +1 |
| allopen | p3 | 0 | 0 | 811 | 5 | 0 | +5 |
| echo | p3 | 0 | 2 | 879 | 5 | 2 | +3 |
| backward | p3 | 0 | 6 | 929 | 5 | 6 | -1 |
| lookahead | p3 +1 | 1 | 0 | 765 | 5 | 0 | +5 |
| twoway | p3 | 1 | 5 | 987 | 3 | 3 | +0 |

Eight-sentence margin over forward and shuffle — fail.

Four-sentence margin over every remaining control — fail.

An oracle choosing one complete output per sentence from all nine readers would get 16/80.

## CPU work

Total encoder seconds cover 400 examples per stream including fit and validation. They include graph construction and feature collection. Readout seconds include fitting all choices, selection, packet write, replay and scoring input preparation. Lookahead uses saved forward features. Twoway consumes forward and backward. The training study stores more states than a deployed reader would require.

| Arm | Input subtokens | Encoder seconds | Readout seconds | Graph bytes at largest batch |
|---|---:|---:|---:|---:|
| forward | 6976 | 304.95 | 2.26 | 1,198,080 |
| mirror | 6976 | 302.68 | 1.49 | 2,396,160 |
| shuffle | 6976 | 311.06 | 1.54 | 2,396,160 |
| open | 6976 | 330.81 | 1.50 | 2,396,160 |
| allopen | 6976 | 334.26 | 1.56 | 2,396,160 |
| echo | 14352 | 635.42 | 1.55 | 1,198,080 |
| backward | 6976 | 309.25 | 1.42 | 2,396,160 |
| lookahead | 6976 | 304.95 | 3.11 | 1,198,080 |
| twoway | 13952 | 614.20 | 1.59 | 2,396,160 |
