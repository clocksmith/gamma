# Correct the call to the packet reader

The [first trial](receipts/greptrain01.jsonl) completed its 18 training steps, saved a [12,360-byte edit](receipts/greptrain01.bin) and restored the original checkpoint and factual logits. The process exited with [status 1](receipts/greptrain01.status) before measuring active facts. At grep_fit.py line 41 the reader received the kind string where it requires the bytes, raising ValueError with message "packet identity". The correct call on Mars decoded all 72 sites.

Keep [GREP.md](GREP.md) and its frozen sources. Run grep_fit_v2.py from the start in greptrain02. The one changed expression passes the packet first and the kind second to programs.unpack. Require identical packet bytes and the same step hashes before accepting an active retention result. Use the complete second record for grading and GPU eligibility. No changes to data, model, optimization, cutoffs or scoring.
