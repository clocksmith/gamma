# Time the sign-bit method against the ordinary grid

This comparison follows the Mac correctness test. The hypotheses separate the cost to **change** a grid from the cost to read it. The index is allowed to stay in memory, without disk traffic. The sign-bit method masks part of the input at the matrix product and reuses 64 bytes per worker while moving. The external-grid reader does neither. Its index is hashed on each verified change, under the same integrity rule as the earlier clock.

After the rank run and the earlier CPU clocks, run the same boundary and numerical checks on the six-thread serving CPU. The 17 tree digests for each method must agree with those from the Mac. The two production readers must return identical products on that CPU. Refuse timing otherwise.

Measure in two orders, marked then index and index then marked, in separate owners and processes. Each process receives the three BF16 matrices once. Preflight each method, reproduce all 16 registered subset roots including independent flat checks, and return to BF16 before measuring. Charge registration separately.

For each method and order run the 100 requests once in integer idle mode, with one BF16 entry and one final BF16 exit, and once with BF16 on every idle return. Time up to and including equality against the registered digest. Preserve all outliers. A regime meets the 20 ms limit for a given method only when **every** one of its 100 calls in **both** orders is strictly faster. This tests these requests, with no claim about a future latency bound.

Check projections in the empty, H, HCV, CV and HCVD subsets. For each subset and layer use the identical deterministic random vectors with 1, 8, 32 and 128 rows. Time the first call and three repeats, including allocation of the output, and record every digest. Require all digest matches across methods and orders. Compare the median of three repeats for each matched subset, site, order and batch size. Report median and worst observed ratios separately for each batch size and order. Count resident data and scratch space. No end-to-end serving conclusion from these clocks.
