# Keep job identity through the practice run

**The original six-item smoke test stopped while exporting a job with no corrections.** The first two positions in each shuffled round referred to jobs 06/14, 06/19, then 04/20. All eight requests settled. Neither 04 nor 20 had learned files to export. The catalog assertion refused to invent them and the worker exited 1. The service remained active and the hardware lock was free. No scored experiment had started. This run does not count for quality or timing.

Keep the [original plan](PLAN.md), all three 480-request queues, the decision thresholds, GPU worker, loader and guard unchanged. For the replacement check only, [select](check_queue.py) the same first two **jobs** throughout the first three shuffled feedback rounds, at zero-based indices 0, 1, 20, 32, 45, 59. Use the first four for feedback and the last two for repeat. These six are all outside scored requests. Keep the [new input digest](receipts/preflight/smoke.sha256) separate from the original. Require full completion, including export, selective removal, recovery and audit, before starting the study.

The failed run remains in its original directory. Its event and monitor stream SHA-256 digests are `5873d4cb12fe62a3e8934a768aea173f47202f5cecf3e949af8723ad092496c1` and `d8f9456f4773abcc5fcd49f12fe56f6a7e7d1838a87281d40ca9c690da44ca58`.
