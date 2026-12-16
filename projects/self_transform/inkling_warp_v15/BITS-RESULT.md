# A 496-byte specialist passes the minimum and misses the stability test

**The same compression rule produced 12, 14 and 15 correct Hemlock functions out of 16 across three training orders. All three kept the 15 factual answers.** The range was three. The [frozen limit](BITS.md) was two. Stop this format here. It cannot supply a second reliable family for the compiler. The three grades use the same 16 functions.

## What survived compression

With no additional fitting, validation on the first order chose two signed levels for 30 of the 128 experts in each row, zero elsewhere. Matching each row's energy won even though it had **the largest squared error** in the original table, 46.25%. [All four choices](BITS-TABLE.md) saw identical data. The second and third orders received that encoder unchanged.

The errors nest. All three missed the grammar on `cliff`. The first two also produced valid code for `star` that only passed 269/324 inputs. The first alone missed the syntax of `meter` and `signal`. Even picking the successful program per function after seeing the answers would give 15/16. Four [ordinary demonstrations](DEMO-RESULT.md) solved 16/16 and fit in 495 bytes. They add 430 prompt tokens.

## Costs and recovery

The specialist uses 24 × 19 bytes plus 40 framing and checksum bytes. An active CPU table is 12,288 bytes. These programs inherit the [cost of the original fits](ORDERS-RESULT.md). The two runs including validation, decoding and checks took 304.9 and 380.5 seconds. While active, probe logit RMS changes were 1.906, 2.499 and 2.645. Removing the binding and discarding the history restored the original checkpoint digest and full probe logit digest in every case. An unchanged answer alone would have been insufficient evidence for recovery.

[First run](receipts/bits01.jsonl) · [Two repeats](receipts/bits02.jsonl) · [First grade](receipts/bits01_bits1.score.json) · [Second](receipts/bits02_bits2.score.json) · [Third](receipts/bits02_bits3.score.json)

Check BITS-RESULT.sha256 and run `python3 -B bits_report.py bits01 bits02`. It rebuilds the files from their fitted sources, checks the selection and counts the independent Mars grades. Development only. No reserve use.
