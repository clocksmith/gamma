# Memory tests for cmix-max-flex 1.2

Sharing sketches saved 672 MiB in two full-size indexes, but the synthetic
lookup and insertion workload took about 3.9 times as long. Keep the original
indexes for the next build. Test the existing PPMd reserve setting first.

These are development checks of components from the
[published source](https://storage.googleapis.com/hutter-prize-max/f292523a74b644557345de76/index.html).
Neither test opens corpus data. The tables affect runtime memory, and
no archive or prize score was measured. A single operator built and tested
both variants on Linux x86-64, using one core of a Ryzen AI Max+ 395.

## One sketch per live entry

The parent writes an identical 96-bit sketch into 16 tables for each
insertion. The [variant](variant.py) stores one padded sketch per live
serial in each cache. Each bucket has 15 serials and one padding lane.
When the ring wraps, the oldest sketch remains live until every table has
chosen a victim. Queries filter expired serials before indexing the ring.

| Full-size synthetic test | Parent | Shared |
| --- | ---: | ---: |
| Allocated index bytes | 1,509,949,440 | 805,306,368 |
| Elapsed seconds, parent first | 0.306 | 1.187 |
| Elapsed seconds, shared first | 0.306 | 1.188 |
| Predictor object bytes, GCC 15.2 | 197,752 | 197,880 |

[The probe](probe.cpp) uses the production victim, insertion and query
loops extracted from each source and supplies synthetic buckets and queries.
Both predictor translation units also compile independently. The small
rings wrap 8 and 16 times. Each of 8,192 steps records both caches' touched
serials, candidate order, distances and histograms. At full size, all buckets
start populated with live serials. The first 1,024 steps are traced and the
remaining 31,744 are timed. Both orders produced matching trace hashes
and candidate counts. [Measurements](cache.json) include process peaks.
The dense access pattern and synthetic serial locality limit extrapolation.
The test does not check the complete predictor or the packaged decoder.

## Reserving space in the page pool

The parent dynamically grows the PPMd cache to use available memory.
A smaller index can therefore leave process peak memory unchanged.
[The second test](pager.cpp) compiles the unmodified upstream page controller
with its default 320 MiB reserve and with `-DNEIF2_ABSTAND_KIB=983040ULL`
(960 MiB). Both begin with the same 1,024 MiB pool. After writing 576 MiB
the probe announces an upcoming 8,800 MiB allocation through the normal
controller API. It never allocates that additional memory.

The [default pool stayed at 1,024 MiB](page.json). The larger reserve
shrank it to 448 MiB and wrote 576 MiB to the backing file. Both variants
recovered every word in a strided read. The controller targets 9,280 MiB
with the larger reserve. This leaves about 257 MiB below the project limit of
10 billion bytes for transient usage. That margin is calculated. Full-run
RSS, paging time, archive identity and final package size are unverified.
The probe uses a memory-backed file, so its timings cannot predict disk cost.

## Reproduction

Use a disposable offline Linux x86-64-v3 environment with the upstream
`src` directory mounted read-only at `/src`, this directory at `/lab`,
an empty writable temporary directory, Python 3.10 or later and GCC 15.
Use one CPU. Run the following commands inside that environment.

```sh
python3 -B /lab/check.py
python3 -B /lab/pager.py
```

The runners check pinned input digests and discard temporary builds.
Retain the upstream licenses and notices for any private generated files.
Do not commit the third-party sources, weights or executables.
