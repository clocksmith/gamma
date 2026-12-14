# Exact single-step errors

Relative norms of discrepancies from the full directly merged update. Sum squared physical errors over thirteen projections before dividing by summed update energy and taking the square root. The first two columns are earlier continuous and integer lower bounds. The next two are attained minima with 32,769 choices per pair and with added free right angles. The final columns are earlier 21,760-byte deployments.

| Release | Ideal lower | Q14 lower | Exact | With quarter turns | Four-bit rank 8 | Adaptive phase |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| harness-hub/Inkling-2-Mini-pi-adapted | 70.6847% | 46.1795% | 67.3192% | 65.8352% | 56.3154% | 49.6255% |
| harness-hub/Inkling-2-Mini-codex-adapted | 70.7128% | 52.3369% | 67.9651% | 66.9488% | 58.2363% | 51.0782% |
| harness-hub/Inkling-2-Mini-opencode-adapted | 70.6992% | 50.5394% | 67.7540% | 66.6149% | 58.7512% | 51.5718% |
| nielsr/inkling-2-mini-url-agent-grpo-lora | 70.7092% | 49.0462% | 67.6031% | 66.3589% | 64.2425% | 59.2097% |

| Release | Pairs | Exact targets | With quarter turns | 4-bit beats exact | 4-bit beats wider |
| --- | ---: | ---: | ---: | ---: | ---: |
| 3 | 46,006,272 | 2,982,563 | 5,525,066 | True | True |
| 4 | 46,006,272 | 2,150,389 | 3,984,708 | True | True |
| 5 | 46,006,272 | 2,356,779 | 4,367,045 | True | True |
| 8 | 46,006,272 | 2,488,589 | 4,621,447 | True | True |

Together with the five earlier exclusions, four-bit rank eight is strictly better on 9/9 releases without free right angles and 9/9 with them. All inequalities use integer sums and the exact binary row steps. Equal errors count against exclusion.

## Deployment and cost

All 104 scored arrays matched their second implementation and returned to the exact starting code and scale digest. Literal exhaustive checks covered 312 pairs. Times in this table are CPU medians per projection in milliseconds. Each move includes checking both state digests and the packet, preflight and a separate write.

| Method | Bytes | Install ms | Undo ms |
| --- | ---: | ---: | ---: |
| direct | 7077952 | 45.08 | 44.33 |
| wide | 8847424 | 48.32 | 48.38 |

Total 512.55 seconds, including 169.18 for source files, 166.13 for finite optimization and 16.79 for independent verification. Process peak RSS 844,709,888 in native units on darwin (bytes on macOS). A separate code array of the desired target and both angle proposals coexist for scoring. The target is discarded before installation. A single live grid uses 14,155,776 bytes plus 9,216 bytes of scales. The native kernel derives a 65,538-byte sine table per call. The packet carries the instructions for each coordinate pair.

## All projections

| Release / layer | Exact | With quarter turns | Four-bit | Adaptive phase | Visits per pair | Search s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [3 / 4](measured/4/03.json) | 66.8720% | 65.0166% | 72.0776% | 62.9747% | 200.9 | 3.02 |
| [3 / 6](measured/6/03.json) | 67.2792% | 65.7661% | 62.4802% | 55.0438% | 188.7 | 2.92 |
| [3 / 7](measured/7/03.json) | 67.0110% | 65.2978% | 65.4937% | 57.7675% | 197.3 | 2.98 |
| [3 / 8](measured/8/03.json) | 67.1382% | 65.4902% | 65.1117% | 57.2477% | 194.6 | 2.97 |
| [3 / 9](measured/9/03.json) | 67.2033% | 65.5858% | 64.5301% | 57.3411% | 189.7 | 2.93 |
| [3 / 10](measured/10/03.json) | 67.1865% | 65.5469% | 56.7676% | 50.7826% | 198.2 | 3.00 |
| [3 / 13](measured/13/03.json) | 67.2723% | 65.7747% | 59.8661% | 53.4042% | 191.7 | 2.94 |
| [3 / 14](measured/14/03.json) | 67.3833% | 65.9169% | 54.0511% | 48.3818% | 193.4 | 2.96 |
| [3 / 16](measured/16/03.json) | 67.2597% | 65.7814% | 49.7934% | 44.1066% | 220.5 | 3.16 |
| [3 / 18](measured/18/03.json) | 67.7387% | 66.4975% | 44.4593% | 38.6650% | 205.3 | 3.05 |
| [3 / 19](measured/19/03.json) | 67.2799% | 65.8616% | 52.8211% | 46.0799% | 198.3 | 3.01 |
| [3 / 20](measured/20/03.json) | 67.4871% | 66.1456% | 52.0054% | 45.5208% | 202.7 | 3.03 |
| [3 / 22](measured/22/03.json) | 67.5962% | 66.3607% | 42.1938% | 36.3827% | 213.6 | 3.11 |
| [4 / 4](measured/4/04.json) | 67.6211% | 66.4150% | 72.1879% | 63.2241% | 242.4 | 3.35 |
| [4 / 6](measured/6/04.json) | 67.9327% | 66.9102% | 64.2595% | 56.6605% | 224.9 | 3.20 |
| [4 / 7](measured/7/04.json) | 67.6812% | 66.5276% | 67.1333% | 58.7631% | 234.3 | 3.30 |
| [4 / 8](measured/8/04.json) | 67.8088% | 66.6893% | 68.2059% | 59.8661% | 230.9 | 3.27 |
| [4 / 9](measured/9/04.json) | 67.8716% | 66.7852% | 67.1697% | 59.2527% | 226.5 | 3.21 |
| [4 / 10](measured/10/04.json) | 67.8351% | 66.7372% | 63.6735% | 56.3756% | 238.0 | 3.33 |
| [4 / 13](measured/13/04.json) | 67.8738% | 66.8254% | 67.0443% | 58.8103% | 223.9 | 3.20 |
| [4 / 14](measured/14/04.json) | 67.9672% | 66.9317% | 60.9555% | 54.1120% | 227.7 | 3.27 |
| [4 / 16](measured/16/04.json) | 67.8709% | 66.8482% | 50.7324% | 44.0753% | 258.6 | 3.49 |
| [4 / 18](measured/18/04.json) | 68.5004% | 67.7449% | 38.4452% | 33.0803% | 250.1 | 3.42 |
| [4 / 19](measured/19/04.json) | 67.9727% | 67.0075% | 49.6243% | 43.5066% | 234.0 | 3.32 |
| [4 / 20](measured/20/04.json) | 68.1028% | 67.1417% | 52.2158% | 45.6604% | 236.8 | 3.33 |
| [4 / 22](measured/22/04.json) | 68.0677% | 67.0963% | 43.4258% | 37.5127% | 241.0 | 3.41 |
| [5 / 4](measured/4/05.json) | 67.3457% | 65.9880% | 71.1220% | 62.5018% | 228.9 | 3.23 |
| [5 / 6](measured/6/05.json) | 67.6739% | 66.4843% | 64.9286% | 57.1616% | 209.9 | 3.11 |
| [5 / 7](measured/7/05.json) | 67.5041% | 66.2260% | 64.4857% | 56.6545% | 222.9 | 3.20 |
| [5 / 8](measured/8/05.json) | 67.6179% | 66.3637% | 65.3717% | 57.6085% | 219.9 | 3.22 |
| [5 / 9](measured/9/05.json) | 67.6659% | 66.4477% | 65.4448% | 57.1367% | 215.1 | 3.15 |
| [5 / 10](measured/10/05.json) | 67.6768% | 66.4375% | 61.4672% | 54.3415% | 224.6 | 3.27 |
| [5 / 13](measured/13/05.json) | 67.7376% | 66.6062% | 66.6353% | 58.6385% | 217.3 | 3.17 |
| [5 / 14](measured/14/05.json) | 67.8521% | 66.7406% | 62.7472% | 55.8906% | 220.8 | 3.23 |
| [5 / 16](measured/16/05.json) | 67.5950% | 66.4345% | 57.2006% | 50.4219% | 251.6 | 3.46 |
| [5 / 18](measured/18/05.json) | 68.1932% | 67.2614% | 43.6912% | 37.8603% | 231.0 | 3.31 |
| [5 / 19](measured/19/05.json) | 67.7458% | 66.6638% | 52.8353% | 46.1525% | 223.3 | 3.27 |
| [5 / 20](measured/20/05.json) | 67.9288% | 66.8778% | 52.1130% | 45.4462% | 226.2 | 3.26 |
| [5 / 22](measured/22/05.json) | 67.9415% | 66.9355% | 41.9793% | 35.8862% | 232.4 | 3.34 |
| [8 / 4](measured/4/08.json) | 67.3032% | 65.8999% | 76.2011% | 70.6493% | 226.8 | 3.26 |
| [8 / 6](measured/6/08.json) | 67.6768% | 66.4796% | 64.4422% | 59.5263% | 207.2 | 3.07 |
| [8 / 7](measured/7/08.json) | 67.4426% | 66.1274% | 68.2675% | 63.4284% | 220.2 | 3.22 |
| [8 / 8](measured/8/08.json) | 67.5292% | 66.2057% | 72.4980% | 67.2439% | 214.1 | 3.17 |
| [8 / 9](measured/9/08.json) | 67.5808% | 66.2741% | 71.1655% | 65.8981% | 208.0 | 3.12 |
| [8 / 10](measured/10/08.json) | 67.4072% | 66.0518% | 67.7636% | 62.3976% | 216.3 | 3.19 |
| [8 / 13](measured/13/08.json) | 67.6239% | 66.3534% | 71.3505% | 66.0292% | 206.1 | 3.09 |
| [8 / 14](measured/14/08.json) | 67.6614% | 66.4257% | 63.1118% | 58.6770% | 209.1 | 3.15 |
| [8 / 16](measured/16/08.json) | 67.3389% | 65.9781% | 63.0793% | 58.0308% | 235.1 | 3.36 |
| [8 / 18](measured/18/08.json) | 67.9854% | 66.8961% | 51.6608% | 47.0749% | 220.5 | 3.23 |
| [8 / 19](measured/19/08.json) | 67.6370% | 66.5054% | 58.8637% | 53.6074% | 221.8 | 3.28 |
| [8 / 20](measured/20/08.json) | 67.7863% | 66.6723% | 55.8533% | 50.9200% | 222.2 | 3.25 |
| [8 / 22](measured/22/08.json) | 67.6906% | 66.4983% | 54.6915% | 49.6906% | 226.9 | 3.30 |

Descriptive check after the test. The wider angle map wins against four-bit rank eight in 15 of 52 projections. Against adaptive phase it wins in 2 (8 / 4, 8 / 8).
