# Fraction of request time inside the measured operations

Imagine that the three timed projection bodies and all work outside generation take zero time. Keep the rest of generation unchanged. See the [assumptions](ACCOUNTING.md). The table gives the fraction of the measured window that would disappear in this calculation.

| Method | Window | Median % | Maximum % | Rounds reaching 5% | Smallest shortfall (ms) |
|---|---|---:|---:|---:|---:|
| M | ready | 0.675 | 0.689 | 0/8 | 1858.02 |
| M | bf16 | 0.714 | 0.732 | 0/8 | 1841.77 |
| M | cold | 1.108 | 1.140 | 0/8 | 1669.89 |
| I | ready | 0.666 | 0.687 | 0/8 | 1845.45 |
| I | bf16 | 0.705 | 0.725 | 0/8 | 1829.99 |
| I | cold | 1.108 | 1.146 | 0/8 | 1661.53 |
| F | ready | 0.627 | 0.653 | 0/8 | 1846.64 |
| F | bf16 | 0.627 | 0.653 | 0/8 | 1846.63 |
| F | cold | 0.668 | 0.746 | 0/8 | 1808.71 |
| L | ready | 0.642 | 0.658 | 0/8 | 1860.08 |
| L | bf16 | 0.642 | 0.658 | 0/8 | 1860.08 |
| L | cold | 0.684 | 0.758 | 0/8 | 1816.50 |

M uses embedded recovery, I uses an index, and F and L use unmerged LoRA. Shortfall gives the additional time that would have to disappear elsewhere to reach 5%. See [individual rounds](scope.json) and [measured comparisons](TABLES.md). This secondary calculation was added after the first single-order replay.
