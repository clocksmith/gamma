# Ordinary application rules on previously recorded decisions

24 requests have one literal. The others require clarification. The application uses the text parser before consulting a decision in either version.

## Use the decision for the version in effect

| Source | Both correct /36 | New /36 | Old /36 | Both correct with literal /24 | Any excess reads | Requests missed, one based |
|---|---:|---:|---:|---:|---:|---|
| parser | 33 | 33 | 34 | 21 | 1 | 7, 11, 17 |
| brief | 33 | 34 | 35 | 21 | 1 | 4, 11, 17 |
| full | 32 | 33 | 35 | 20 | 0 | 1, 3, 4, 17 |
| bare | 18 | 18 | 35 | 6 | 0 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 16, 18, 19, 21, 24 |
| four | 35 | 36 | 35 | 23 | 0 | 4 |
| hot | 30 | 31 | 35 | 18 | 0 | 1, 4, 7, 9, 11, 17 |
| eighteen | 35 | 36 | 35 | 23 | 0 | 4 |
| activate | 15 | 15 | 35 | 3 | 0 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 21, 23, 24 |

## Interpret once in the newer vocabulary and map to each interface

| Source | Both correct /36 | New /36 | Old /36 | Both correct with literal /24 | Any excess reads | Requests missed, one based |
|---|---:|---:|---:|---:|---:|---|
| parser | 33 | 33 | 34 | 21 | 1 | 7, 11, 17 |
| brief | 34 | 34 | 34 | 22 | 1 | 11, 17 |
| full | 33 | 33 | 34 | 21 | 0 | 1, 3, 17 |
| bare | 18 | 18 | 18 | 6 | 0 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 16, 18, 19, 21, 24 |
| four | 36 | 36 | 36 | 24 | 0 | none |
| hot | 31 | 31 | 32 | 19 | 0 | 1, 7, 9, 11, 17 |
| eighteen | 36 | 36 | 36 | 24 | 0 | none |
| activate | 15 | 15 | 15 | 3 | 0 | 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 18, 19, 21, 23, 24 |

All three attempts use the local simulator. Every old result was reproduced on return. These are counterfactual policies applied to recorded decisions, without new generations or latency measurements.
