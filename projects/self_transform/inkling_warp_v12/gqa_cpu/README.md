# Switching the three real output projections

All 100 changes met the [primary timing rule](PLAN.doc.jsonl). Each change updates the only live copies of the three FP32 projections and verifies its destination against an independently constructed tree. On six CPU threads with AVX-512 the median was **7.622 ms** and the maximum **13.502 ms**. The repeat that additionally rehashed every source had one late change at **20.078 ms**. All 200 destination digests agreed, including every removal from the bottom of a stack. Both streams returned to the startup flat SHA-256.

These measurements use the same arrays and [three packets fitted on Hemlock](../generation/README.md). They cover the transition alone. They say nothing about three different task abilities, generation speed, physical GPU timing or a worst-case execution guarantee. The [timing table](TABLES.doc.jsonl) separates startup, closing, ordinary changes and out-of-order removal. In particular, storing just the reference hashes for 15 destinations cost 4.808 seconds of work up front. This approach needs a known menu. A process with other writers cannot use the cheaper primary check safely.

## Why removal works

After A, B and C, retaining B and C means undoing C, B and A in that order, then reapplying B and C. The two choices of pairing touch a common set of four coordinates across two groups. The [vectorized kernel](packed_gqa.c) holds that set in registers for the full sequence. The [caller](engine_gqa.py) proves bounds on the new stack or runs a dry traversal before writing. The old prefix is already verified. A failed destination hash makes the instance unusable. Hashes alone could not recover lost weights after external corruption.

## Space and checks

* The three matrices total 84,934,656 bytes. No backup matrix is used. Each compressed program is 4,092 bytes. The largest transition has five instructions per site. Expanded instruction storage totals 22,344 to 111,720 bytes across sites, including operation descriptors.
* The C implementation can reserve 430,080 bytes for the 15 sets of vector coefficients at one site, a 4,096-byte widened sine table and up to 960 bytes of row broadcasts per worker, in addition to the shared 2,048-byte sine table. The system may keep some worker data in registers.
* Leaf digests occupy 13,824 bytes across sites. Fifteen SHA-256 references need 480 raw bytes plus keys, encoding and container overhead. Temporary CPU hashing, decoding, import and interpreter allocations also count toward the measured 128.8 MiB process high water. No other layers are resident in this timing experiment.

Run `WITH_TENSORS=1 bash verify.sh` here to check the recorded trace and repeat 38 small checks, including rejection on overflow. To rerun the timed stream, set STUDY to the absolute path to projects/self_transform and MODEL to the checkpoint directory. In an empty staging directory run the [stage script](stage.sh), then `bash start.sh --time "$STUDY/inkling_warp_v12/generation/functions-run"` with Linux, GCC, OpenMP, OpenSSL and NumPy. The time test requires AVX-512 to match the recorded vector width. See [the trace](amd-gqa.json), [replay checker](verify_gqa.py) and [verdict](verdict-gqa.json).
