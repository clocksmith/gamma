# Six-Bit and original Canzar: Apple M3 replication

This is separate from the [Orin comparison](../sixbit-outside-baseline-v1/README.md). It uses the same 225 questions across 73 fixed file groups from Gamma `471cccb5f87ed7d67a0fbbc11042a6306a30e94d`. Both programs got up to 60 seconds per group; time includes file preparation, running the solver, and writing its result. Checks without a solver run off the clock. Each pair ran serially with alternating order. Two pairs could run concurrently. Each solver used one computation thread. macOS did not pin a CPU or enforce a virtual-memory cap; the wrapper sampled each process's resident memory every 250 ms and stopped it above 4 GiB. See [platform and versions](receipts/platform.txt).

| Evidence counted | Six-Bit | Canzar | Six-Bit only | Canzar only | Both | Neither |
|---|---:|---:|---:|---:|---:|---:|
| Independently checked | 124 | 103 | 82 | 61 | 42 | 40 |
| Checked or solver-reported | 124 | 182 | 20 | 78 | 104 | 23 |

No verdicts conflict. Six-Bit timed out on 28 groups; Canzar timed out on 19 and hit the sampled memory limit on eight. This adapter passes forced blocks and only legal entries to the original Canzar C++ search; Orin used a different adapter that priced illegal entries above the feasible limit. The Mac wrapper retained streamed Canzar dictionaries, while Six-Bit returned its result only on exit. Timing, changing memory limits, evidence retention, and adapter effects were not isolated. Do not combine these runs or treat either row as a universal speed or quality ranking.

The separately run six-file case reproduced the exclusion of 70 in 51.96 s. Six-Bit produced a 73-entry dictionary; Canzar timed out with an 86-entry dictionary and a solver-reported lower bound of 70. The earlier independently checked 72-entry dictionary is still tighter. The minimum remains 71 or 72.

## Replay

The [receipt archive](receipts/panel.tar.gz) contains a record for every paired group and both logs; [summary](receipts/summary.json) retains each budget verdict. Replay with a local checkout or extraction of Gamma at the frozen revision:

```sh
python3 -B replay.py /path/to/pinned/gamma
```

The checker revalidates the byte hash of each input, checks each saved dictionary can spell the untouched files with only eligible entries, and independently rechecks rank or the saved proof. [Replay result](receipts/replay.json): 73 paired groups plus A08; zero solver calls. A solver-reported lower bound by Canzar is not a proof. The [nine tiny tests](receipts/smoke.json) and [six-file receipt](receipts/a08.json) are separate from the 225-question panel.

## Rerun

Copy the four measured files here (`campaign.py`, `summarize.py`, the compressed patch and driver) to a scratch directory. Link the pinned Gamma tree as scratch `gamma/`. Retrieve the original Google Code archive at the URL in the Orin report, verify SHA-256 `0c72963ca7147ee0aec2fe48b8141cc11af930983c65c9f5d909468629a98b10`, and extract it into `upstream/`. The upstream C++ revision is `1a63a54cd92542878b5f17639ccfa457afb54741`; retain its GPL license. From scratch:

```sh
(cd upstream/string-cover
 gzip -dc ../../canzar-w2.patch.gz | git apply -
 cp ../../w2_driver.cpp src/
 clang++ -O3 -std=c++14 -Wno-deprecated-declarations -include limits -I/path/to/Boost-1.83/include \
  src/{w2_driver,StringFactorization,SubstringStore,SCSolver,ProblemInstance,Solution,BranchAndBoundNode,BranchAndBoundSolver,Multipliers,IntervalNumbering,LagrangianBoundProvider}.cpp \
  -o ../../stringcover-w2)
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1
python3 -B campaign.py smoke
nice -n 10 python3 -B campaign.py a08
nice -n 10 python3 -B campaign.py panel --shards 2 --shard 0 &
nice -n 10 python3 -B campaign.py panel --shards 2 --shard 1 &
wait
python3 -B summarize.py results/panel --out results/mars-comparison.json
```
