# Exact CPU switching on three full generated projections

On Jupiter's six CPU threads we measured **8.42 ms median, 17.63 ms p99 and 20.11 ms maximum** for 100 changes with exclusive ownership and an output digest. The requirement that every change finish in less than 20 ms failed. With both the incoming and outgoing hashes the median was 14.22 ms and the maximum was 28.52 ms. Both versions checked every destination including removal of the earlier of two overlapping programs. These are generated weights and coefficients. No real request or model prediction enters these clocks.

On one Mac thread neither regime had any measurements under 20 ms. Both platforms produced the same five expected states and restored the exact initial word digest. The [separate word tests](test_packed.py) checked 360 changes on each host with all three geometries and multiple step types against the reference. A reference copy is used for the small differential tests only. On each timed host the same three full matrices were reused, including for generation of the independent expected digests before the clocked run. No original numerical arrays are retained for recovery.

## Why this path was faster

Two bounds, one for each coordinate, propagate through the integer shears, the fixed sine increments and the translation. If the upper bound stays strictly inside the grid at each instruction boundary, this certifies that the write cannot leave the invertible domain. Excluded words stay unchanged. The proof covered all 200 clocked transitions per platform. The inverse retraces accepted operations. Failure of the bound calls the full preflight. A failed preflight cannot partially change another matrix. The smaller test exercises this fallback, stale inputs, nonfinite numbers, and a bad expected digest after writing.

The x86 implementation uses AVX-512 for a single pairing, keeping both halves and every step in registers. Different geometries invoke the scalar orbit code. Each worker writes complete chunks of 16 rows and computes their SHA-256 before releasing the chunk. The host then hashes the sorted site identifiers, dimensions and leaves with a fixed prefix. These trees differ from the [device comparison](../doppler/PLAN.doc.jsonl) and the ordinary flat root. The independent table stores five digests plus the packet identifiers. The loader and test each check the ordinary flat SHA-256 over the actual matrix words at the two endpoints. The output-only path must own the inputs exclusively, and an integrity failure after the write makes the session unusable.

The comparison includes digest lookup and computation. A real new state must first earn a reference, here by running the slower scalar sequence. Jupiter spent 2.10 s building those five targets before setup. An arbitrary new program cannot claim the warm clock. The active numerical arrays use 84,934,656 bytes, packet storage peaks at two 30,012-byte instruction sets, and the host uses 13,824 bytes of hash leaves. The [table](TABLES.doc.jsonl) reports expanded parameters, setup and individual transition clocks. These byte counts exclude the runtime, Python objects, hash library, call stack and allocator overhead. The [AMD](amd.json) and [Mac](arm.json) records include process high-water marks.

## Recheck

Use **bash verify.sh** for receipt verification and independent costs. Run **WITH_TENSORS=1 bash verify.sh** with Python, NumPy and a C11 compiler for a one-thread repetition of the differential tests. Linux also requires the OpenSSL headers. To repeat the clock on the [Jupiter CPU environment](../../inkling_warp_v11/duel/REPLAY.doc.jsonl), start in a new directory with STUDY pointing to projects/self_transform.

~~~sh
d="$STUDY/inkling_warp_v12"
cp "$d"/packed_cpu/{PLAN.md,vector.c,checked.py,test_packed.py,bench12.py,analyze12.py,start.sh,lock.sh,LOCK.sha256,arm.json,arm-check.json} .
cp "$d"/lifts/{program12.py,pair.c,cycle.inc} .
bash start.sh
~~~

A Mac build uses the same source without OpenMP or libcrypto, with the system CommonCrypto SHA-256. Set LIFT to the absolute path of the compiled shared library, OMP_NUM_THREADS to 1 and run test_packed.py followed by bench12.py. Timing observations are environment specific. [Original test](PLAN.doc.jsonl) · [Verifier](analyze12.py) · [CPU code](vector.c)
