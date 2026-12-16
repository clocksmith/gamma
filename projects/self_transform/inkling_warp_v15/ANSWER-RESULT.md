# A 9,040-byte outside readout recovered 45 of 128 calls

**The best compact result was 45/128, against 51 for an uncompressed linear readout and 52 for [a fixed combination of earlier controls](PAIRS.md).** These choices use hindsight on open requests. The correct broad domain was always supplied. Close this compression candidate under the [original rule](ANSWER.md).

[All scores and paired changes](ANSWER-TABLE.md) · [Per-case record](receipts/answer-bits.jsonl)

## What balancing bought

Using 192 training examples and unmodified word states, balancing low-precision errors recovered 14 calls over ordinary signs and lost two. The fit kept the same 9,040-byte maximum across desks, including field and action names. Together the six independent files need 44,436 bytes. The 192-example ternary predictor used up to 14,057 bytes per domain and solved 41. The dense version of that particular predictor got 49 right.

On the two required comparisons with neighboring words, balancing solved 42 calls each. Ternary solved 39 and 41. Both gaps miss the four-call requirement. The dense solutions reached 46 and 48. None of the compact methods reached 48. Reducing the error on the fitting activations did not preserve enough decisions elsewhere.

One counterexample to using intent alone as a proxy for a useful assistant is the 256-example plain sign predictor. It identified 113 actions, the best total here, and produced only 34 complete, correct calls.

## What the measurement covers

All results use the existing open [frozen capture](FIELDS-RESULT.md). Classification happens after the question, with no answer generation, model mutation or tool execution. This is a separate output program, with no evidence of an in-place advantage. No timing below includes the original 272.010 seconds of capture.

Two single-threaded runs of the full comparison on Mars took 5.88 and 5.84 seconds with reported peaks of 668,467,200 and 668,811,264 resident bytes, including feature data, dense fits and temporary arrays. Their complete output files matched byte for byte. A single activation metric H in FP64 costs 42,467,328 bytes during construction. The largest compact readout here, 30 labels, expands to 553,200 bytes of FP64 coefficients and intercepts in this implementation. Original model state, prefix processing and decoder code remain additional costs.

Recount with `python3 -B answer_bits_report.py` and verify ANSWER-RESULT.sha256. No reserved data entered the computation.
