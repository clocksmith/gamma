# Reploid Grep version switch in a simulated filesystem

Each complete sequence requires the original answer, the changed answer and the original after removal.

| Set | Policy | Changed | Same | Missing | All sequences | Wrong reads | Wrong stops | Median ms 1 | Median ms 2 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| scope | typed | 6/6 | 6/6 | 6/6 | 18/18 | 0 | 0 | 0.00271 | 0.00296 |
| scope | first | 5/6 | 5/6 | 6/6 | 16/18 | 1 | 0 | 0.00621 | 0.00565 |
| scope | revised | 6/6 | 6/6 | 6/6 | 18/18 | 0 | 0 | 0.00879 | 0.00771 |
| search | typed | 12/12 | 12/12 | 12/12 | 36/36 | 0 | 0 | 0.00248 | 0.00246 |
| search | first | 9/12 | 11/12 | 12/12 | 32/36 | 2 | 0 | 0.00598 | 0.00669 |
| search | revised | 10/12 | 11/12 | 12/12 | 33/36 | 1 | 0 | 0.00865 | 0.00802 |

Numbers of requests with a failed step, one-based in each source file

* scope, first — 4, 12

* scope, revised — none

* search, first — 3, 7, 11, 17

* search, revised — 7, 11, 17

Timings cover individual local calls and their result hashes. No model or chat processing is included.
