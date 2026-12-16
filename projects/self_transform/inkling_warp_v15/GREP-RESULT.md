# The Grep adapter passed the CPU retention check

**A 12,360-byte attention adapter preserved all 15 known correct factual answers while active and restored the original model and factual logit hashes on removal.** That makes it eligible for the [physical switch trial](CHAT.md). The CPU check establishes no accuracy or cost result on the 36 contract requests.

[Training measurements](GREP-TABLE.md) · [Exact replay](GREP-REPLAY.md) · [Original protocol](GREP.md) · [Correction](GREP-RETRY.md) · [Packet](receipts/greptrain02.bin)

Training used the same 18 newer-version examples three times. On the third pass all 36 next tokens were correct during training, including 18 terminators. The one-letter decision still needs testing on ordinary English outside those examples. This edit is an external adapter. It changes no checkpoint words.

The first worker completed all 18 updates and saved the edit but failed to read it back for the active probe. We reversed the argument order in one function call and repeated the fit from the start. All update packet hashes, losses, gradient norms, scored tokens and hit counts matched. Both files were identical on Jupiter and again after transfer to Mars. The second attempt took 349.81 seconds including setup, training, activation and verification. The first attempt cost at least the recorded 259.41 seconds of training updates in addition. No failed trial contributed a retention score.

Use python3 -B grep_report.py greptrain02 and python3 -B grep_retry_report.py for the offline checks. The packet is experimental. No model-generated search reached real files or a public service. Every reserve stayed closed.
