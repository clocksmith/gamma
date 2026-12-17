# The storage comparison checked a stopwatch as part of the answer

**The first practice run completed and the first offline check stopped at feedback item zero.** The original and new 310-byte lessons had the same digest, job and example count. Their serialization took 0.526 and 0.696 ms. The verifier had compared that time for equality along with the lesson itself.

Use [shelfaudit.py](shelfaudit.py) in place of `working/check.py` in the [replay procedure](PLAN.md). It requires the same lesson fields and finite, nonnegative time in each run and excludes only that time from equality. Every measured cost still uses the original event data. The original verifier, both workers and all numerical checks stay frozen.

The [two-job recording](one-job-practice.zip) passed the repaired check against all eight original recommendations. The original mismatch and seven counterexamples are reproduced by `python3 -B working/repair_test.py`. Unpack the archive with `records.py open` and run the corrected verifier with `--small` to check it again. No full-run criterion was evaluated on these two jobs.
