# A stronger encoder removes the original size obstruction

**The binary control is back in contention.** With the same three published numerical adapters, encoding the bit planes of each floating-point factor reduced the original compressed body from 52,441,117 to **49,893,406 bytes**. Every decoded bit matched the input in a fresh process. The upper halves of A and B and the full BF16 words of C all benefited from adaptive probabilities. Both FP32 releases retained a verbatim low half. The common release records add 138 bytes.

The shorter stream is below the four-bits-per-three-pairs limit even after charging the measured strip headers and indices of the original words. The tightest of the seven states has 1,294,953 bytes of total slack. No individual projection fails the optimistic allocation test. This removes the [previous argument from size alone](../phase_capacity/README.md) for three-pair blocks. We still have to exercise the full writes and exact removal. The one-pair result and the classification of the three-valued phase remain unchanged.

Getting the size by brute-force compression search cost 208.35 seconds including public reads and verification. Zstandard and XZ are credited where available. The numerical comparison excludes decoder code and uses the known tensor layouts as shared information. It measures the representation of actual factor bytes, independent of any answer quality, prefill time or model state. The [tables](TABLES.doc.jsonl) show which alternatives would fit and what each cost.

[Prior gate](PLAN.doc.jsonl) · [Evidence](measured) · [Scorer](score.py) · [Repetition](REPLAY.doc.jsonl)
