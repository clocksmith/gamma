# Parallel rank, single-proof replay and Metal counting

On an eight-core Apple M3, four processes replayed the complete 86-node B04 certificate in 2.772 seconds, compared with 3.756 seconds in one process. The P04 rank calculation gained little at four workers and slowed down at eight. The compiled CPU digram counter completed the P04 job six times faster than the Metal implementation.

## Process scaling

| Workers | P04 rank, seconds | B04 proof, seconds |
| ---: | ---: | ---: |
| 1 | 0.248 | 3.756 |
| 2 | 0.260 | 2.978 |
| 4 | 0.235 | 2.772 |
| 8 | 0.351 | 2.844 |

These are medians of three runs with rotating worker order. Each timing starts with the original programs in memory and includes worker startup, serialization, the complete calculation, result collection, and shutdown. The score run had finished. macOS and other host processes remained active. The 13 ms rank difference at four workers is smaller than the run-to-run variation. The serial upstream implementations, timed once separately, took 0.402 seconds for rank and 4.002 seconds for certificate replay.

**Rank.** P04 contains four public Brotli headers with 34,384 characters. Each shard counts each digram once per document. The parent sums these counts before any worker cuts a block. Across the entire corpus, 704 of 1,203 observed digrams occur in at least two documents. The parallel run reproduced the upstream cuts and 1,028 unique forced blocks. All workers use global alphabet columns and the same prime and base. They reduce local block vectors, then reduce the union of their bases to a canonical reduced row echelon form. Both fields yielded rank 90. A second check on the rank-deficient B04 corpus matched both complete rank-22 bases across all worker counts and checked orthogonality to the stored 43-dimensional kernel.

**One certificate.** B04 is the public WGSL linear-attention corpus from the Six-Bit race. The verifier checks the field, global block rank, kernel, root, node shapes, depths and legal entries before distributing the witness checks across one tree. The parent accepts only after every node passes. Each worker count reproduced the upstream certified lower bound of 25. Both the original checker and the four-worker checker rejected a missing root child at node 0 and a damaged leaf witness at node 85. This measures replay of an existing certificate. Finding a new certificate and searching competing branches require separate measurements.

## Physical Metal comparison

| P04 digram support | Compiled CPU | Apple M3 Metal |
| --- | ---: | ---: |
| New process and one complete query | 4.641 ms | 28.244 ms |
| Per-query work with backend initialized | 0.0237 ms | 0.3660 ms |

The C++ CPU implementation makes one pass with a last-seen document index per digram. The GPU assigns threads to adjacent character positions, updates per-digram document masks using atomic OR, and returns the masks for host popcount. All 8,100 support counters, including absent digrams, agreed with the independent Python reference on every run. Both native binaries were built with Apple Clang and `-O3`.

The first row is the median of five new-process runs per backend. It includes symbol encoding from the original strings, binary input, launch, runtime initialization, per-query work, and writing the exact counts. OS caches could persist across processes. The second row is the median of three process medians, each over 50 warm queries after one initial query. It includes fresh per-query allocations, Metal input and output handling, dispatch, completion, and conversion to counts. Building the native executables took 839 ms for CPU and 810 ms for Metal in this run. The new-process timings include Metal library and pipeline initialization. This single small workload establishes no GPU crossover point or result for a discrete GPU.

## Reproduction

Run in this directory on a Metal-capable Mac with Python 3.10 or later and the Apple command line developer tools. The scripts use source corpora and certificates already checked into Gamma and store native binaries in a temporary directory. Use `--output PATH` to keep a fresh run beside the original receipt.

```sh
python3 -B bench_solver.py --output /tmp/sixbit-solver-results.json
python3 -B bench_metal.py --output /tmp/sixbit-metal-results.json
```

[Solver measurements, checks and input hashes](solver-results.json) and [native CPU and Metal measurements](metal-results.json) include the samples and exact implementation hashes.
