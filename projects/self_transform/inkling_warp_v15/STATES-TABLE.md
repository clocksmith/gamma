# From state prediction to emitted functions

State error removed relative to a two-pass exit. The four-vector projection with access to the true answer removes 44.26% on training and 44.23% on validation. Groups can leave this span.

| Schedule | Train | Validation | Next token /163 | Loss | End /16 | Parse /16 | Native /16 | YES /16 | Facts /15 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| full | – | – | 160 | 0.152 | 16 | 16 | 15 | 9 | 15 |
| twice | 0% | 0% | 151 | 0.341 | 12 | 3 | 2 | 16 | 8 |
| scalar | 0.59% | 0.55% | 152 | 0.342 | 14 | 6 | 4 | 16 | 8 |
| linear | 42.28% | 42.26% | 79 | 2.533 | 2 | 0 | 0 | 11 | 11 |
| groups | 48.46% | 48.31% | 143 | 0.375 | 10 | 0 | 0 | 15 | 7 |
| angle | 42.58% | 42.54% | 89 | 2.229 | 0 | 0 | 0 | 8 | 14 |

Training and validation use correct prefixes (638 and 163 next tokens). Loss is mean validation cross entropy. The next three columns use free development generation. YES counts first choices on all factual prompts, including the one already missed by the base.
