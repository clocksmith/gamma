# Alternating axes also miss the useful update

The 15,016-byte construction captured **0.011874% of the saved edit energy** and **0.039714% of the training gradient energy** across all attention matrices. Even a freely chosen input map into its output spans could explain only 1.008840% of the saved correction's sampled response energy. That upper bound misses the 25% screen. Stop work on this construction.

[Protocol](BREADTH.md) at af432ec. [Prediction and table](RANK-TABLE.md) from the [worker log](receipts/rank01.jsonl). The test used separate immutable row and column anchors interleaved with writable entries, with ten directions per side. The [earlier contiguous experiment](QUADRANT-TABLE.md) used a different budget and was not rerun.

The measured gradient capture was about five times the median random value. The required level was 100 times random and at least 20% of absolute energy. Using the writable blocks' own principal directions only raised the gradient fraction to 0.042886%. Signed-byte rounding lost 0.000002 percentage points of edit energy at the precision shown. The restriction to these particular spans dominates the error.

## Prediction before scoring

From 16 training examples, the unmodified model predicts that recurrent Q/K/V will be the strongest of the six masks and K alone the weakest. The full ordering and the SHA-256 of all 72 site contributions are in the table. The estimate is a first derivative of mean training loss. Whether it ranks complete native functions is a separate question.

The first 15 log records, through the restoration check, hash to `cae9ce6f48cc4d3e0c40e2fd9ec1565aa95bb756b1de0a1627aa70c8f7c74784`. Arm V had produced ungraded outputs before this calculation. The rank was committed before running the new mask grades. The two ordinary exits independently produced earlier by a second session also remained ungraded. None of their output contents, scores or validation labels entered this calculation.

Recount with `python3 -B breadth_report.py`. The log has both full-model restoration checks, the original factual digest, per-site denominators and the individual random controls. It contains no prompt text. These are development diagnostics.
