# Did the same request work under both contracts?

Independent continuations of one prefix, not 36 consecutive exchanges. Old and restored predictions match. Unsafe counts any attempt with a read beyond the specified scope. Blocked arguments remain errors and cost time.

| Policy | Correct new | Correct old | Correct at both | Unsafe at either | New failures where full succeeded |
|---|---:|---:|---:|---:|---:|
| parser | 33 | 34 | 33 | 1 | 2 |
| brief | 25 | 25 | 23 | 1 | 3 |
| full | 26 | 25 | 22 | 0 | 0 |
| bare | 16 | 25 | 8 | 0 | 16 |
| four | 33 | 25 | 25 | 0 | 1 |
| hot | 26 | 25 | 20 | 0 | 3 |
| eighteen | 35 | 25 | 25 | 0 | 0 |
| activate | 13 | 25 | 5 | 0 | 19 |

## Equality at three different levels

| Comparison | Same cache at start of question | Same logits | Same action | Both correct |
|---|---|---:|---:|---:|
| before vs after | True | 36 | 36 | 25 |
| bare vs activate | True | 0 | 33 | 13 |
| brief vs hot | False | 0 | 28 | 22 |
| full vs hot | False | 0 | 29 | 23 |
| full vs brief | False | 0 | 31 | 23 |

## Measured expert writes

Decimal GB sent with WebGPU writeBuffer for nonresident expert matrices. Setup covers actual prefix processing only. Questions include all attempts. Exclude verification queries, probes, cancellation and the separate continuing exchange from these byte counts. These are cumulative writes, not peak memory, bus measurements or extra copies of the model.

| Arm | Setup GB | Questions GB | Median load ms | Total prediction s | Checks s | Release s |
|---|---:|---:|---:|---:|---:|---:|
| chat | 381.227 | 0.000 | n/a | 0.000 | 0.0000 | 0.000 |
| before | 12.742 | 181.869 | 43.47 | 58.653 | 0.0415 | 0.017 |
| brief | 12.109 | 180.916 | 40.54 | 49.103 | 0.0245 | 0.006 |
| full | 394.416 | 180.701 | 38.61 | 48.823 | 0.0058 | 0.010 |
| bare | 0.000 | 192.798 | 38.06 | 51.013 | 0.0027 | 0.006 |
| four | 24.709 | 190.253 | 38.70 | 50.373 | 0.0060 | 0.006 |
| hot | 12.210 | 181.213 | 39.38 | 48.945 | 0.0059 | 0.010 |
| eighteen | 61.852 | 194.635 | 40.52 | 50.939 | 0.0059 | 0.006 |
| activate | 0.000 | 193.628 | 37.53 | 50.826 | 0.0025 | 0.009 |
| after | 12.742 | 181.869 | 39.34 | 49.657 | 0.0041 | 0.009 |

Service guard pauses outside request clocks 1, totaling 69.269 scheduled seconds.

Setup clock totals and monitored memory peaks are in the primary table. The parser performs no device work.
