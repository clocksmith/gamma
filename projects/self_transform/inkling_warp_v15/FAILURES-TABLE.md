# Exact matches and errors in two span decoders

| Requests | Method | Correct | Operation only | Wrong role with right values | Too few | Too many | Different values at right count | Any wrong operation |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| All | Compact | 57 | 5 | 10 | 32 | 1 | 23 | 25 |
| All | Block six | 61 | 11 | 12 | 20 | 5 | 19 | 30 |
| Both missed | Compact | 0 | 5 | 7 | 24 | 1 | 18 | 21 |
| Both missed | Block six | 0 | 7 | 9 | 18 | 5 | 16 | 24 |

The operation column at right overlaps the other columns.

Both wrong on 55 of 128 with identical answers on 23 of those.
Both chose the correct operation but failed on the fields on 27 of those.
Both got the value list wrong on 37 of those.

The 192 fitting calls contain 2717 target tokens including end markers.

* end 192 (7.1%)
* operation 672 (24.7%)
* role 705 (25.9%)
* separator 572 (21.1%)
* value 576 (21.2%)
