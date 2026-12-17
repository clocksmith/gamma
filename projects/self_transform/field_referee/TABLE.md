# Field choice counts

The input is [64 open observations](observations.json). Each ceiling allows the referee to decline any choice. A rescue needs an entirely correct tool call. At risk counts correct originals with at least one damaging alternative. Nothing here measures an actual teacher.

## All legal decisions

Reference coverage includes the expected name or end marker even if the existing action or prefix is already wrong. Upper bounds for each fork include all 64 original requests. Raw errors are grouped by the first disagreement.

| Position | Can change | Branches | Reference available | In top two | Best span agrees with greedy |
| --- | ---: | ---: | ---: | ---: | ---: |
| first | 64 | 2432 | 62 | 55 | 64 |
| second | 33 | 1318 | 58 | 49 | 64 |

| Outcome | Baseline | First rescues | Next rescues | Shared rescues | Either | Either in top two | Perfect case and position |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| direct | 37 | 6 | 4 | 0 | 10 | 7 | 47 |
| corrected | 41 | 6 | 3 | 1 | 8 | 5 | 49 |

## Frozen selections

Each row refers at most 16 distinct requests. Can rescue uses the full menu. Top two limits choices to the two highest scores. The ceiling equals the appropriate original score plus full rescues.

### Direct generation

| Selection | Selected | Already exact | Wrong action | Can rescue | Top two | At risk | Ceiling /64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| first-random | 16 | 11 | 2 | 1 | 1 | 11 | 38 |
| first-margin | 16 | 6 | 2 | 4 | 4 | 6 | 41 |
| first-mass | 16 | 7 | 3 | 2 | 2 | 7 | 39 |
| first-confidence | 16 | 7 | 3 | 3 | 3 | 7 | 40 |
| first-loop | 16 | 7 | 2 | 2 | 2 | 7 | 39 |
| first-combined | 16 | 5 | 3 | 3 | 3 | 5 | 40 |
| second-random | 16 | 5 | 2 | 2 | 1 | 5 | 39 |
| second-margin | 16 | 8 | 2 | 3 | 1 | 8 | 40 |
| second-mass | 16 | 7 | 2 | 3 | 1 | 7 | 40 |
| second-confidence | 16 | 7 | 2 | 3 | 1 | 7 | 40 |
| second-loop | 16 | 11 | 1 | 2 | 1 | 11 | 39 |
| second-combined | 16 | 9 | 2 | 2 | 1 | 9 | 39 |
| mixed-confidence | 16 | 6 | 3 | 4 | 3 | 6 | 41 |
| mixed-combined | 16 | 8 | 2 | 3 | 2 | 8 | 40 |

### After deterministic lookup

| Selection | Selected | Already exact | Wrong action | Can rescue | Top two | At risk | Ceiling /64 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| first-random | 16 | 11 | 2 | 1 | 1 | 11 | 42 |
| first-margin | 16 | 8 | 2 | 3 | 3 | 7 | 44 |
| first-mass | 16 | 9 | 3 | 2 | 2 | 8 | 43 |
| first-confidence | 16 | 9 | 3 | 2 | 2 | 8 | 43 |
| first-loop | 16 | 9 | 2 | 2 | 2 | 9 | 43 |
| first-combined | 16 | 7 | 3 | 3 | 3 | 7 | 44 |
| second-random | 16 | 5 | 2 | 2 | 1 | 5 | 43 |
| second-margin | 16 | 10 | 2 | 2 | 0 | 9 | 43 |
| second-mass | 16 | 8 | 2 | 2 | 0 | 7 | 43 |
| second-confidence | 16 | 8 | 2 | 2 | 0 | 7 | 43 |
| second-loop | 16 | 12 | 1 | 1 | 0 | 10 | 42 |
| second-combined | 16 | 10 | 2 | 1 | 0 | 9 | 42 |
| mixed-confidence | 16 | 8 | 3 | 3 | 2 | 6 | 44 |
| mixed-combined | 16 | 10 | 2 | 2 | 1 | 9 | 43 |

## Extra lookup from 32 actions

Both rules use the original four retrieved examples for generation. The number in the rule name limits how many earlier examples each action record can store. Changed counts proposed changes to a name or stop decision. Unavailable counts proposals rejected as illegal. Gains and losses refer to the same baseline before that rule.

| Rule | Bytes across actions | Changed | Unavailable | Direct gains | Losses | Direct exact | With lookup gains | Losses | With lookup exact |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| unanimous-3 | 2432 | 4 | 0 | 0 | 2 | 35 | 0 | 3 | 38 |
| unanimous-6 | 2624 | 2 | 0 | 0 | 1 | 36 | 0 | 1 | 40 |
| unsupported-3 | 2432 | 4 | 0 | 0 | 2 | 35 | 0 | 3 | 38 |
| unsupported-6 | 2624 | 4 | 0 | 0 | 3 | 34 | 0 | 3 | 38 |

## First disagreement before lookup

Both means name and value differed. Missing and extra compare whether a second field should have been emitted. The last column counts rescues by either intervention without lookup.

| First disagreement | Requests | Exact after lookup alone | Possible raw rescues |
| --- | ---: | ---: | ---: |
| action | 6 | 0 | 0 |
| exact | 37 | 37 | 0 |
| first-both | 8 | 1 | 3 |
| first-name | 4 | 1 | 3 |
| first-value | 3 | 1 | 0 |
| second-both | 2 | 0 | 1 |
| second-extra | 1 | 0 | 1 |
| second-missing | 2 | 1 | 2 |
| second-name | 1 | 0 | 0 |
