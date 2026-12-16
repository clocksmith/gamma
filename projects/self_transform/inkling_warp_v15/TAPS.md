# Can two directions describe a field at several positions?

[The linked readout](RANGES-RESULT.md) correctly filled 60 of 128 requests while retrieval scored 59. It uses 2.4 MB. Fit the same linear responses under 16 KiB per known domain. This is an outside alternative. Its scoring code, prompt handling and the inference model stay separate from the learned file. It does not change the checkpoint.

## Compression

Start with the linked program fixed by its full SHA-256. Allow the operations in the given desk and all fields in its 40 or 48 fitting requests. Measure an unrestricted FP32 version with just this vocabulary restriction, including any lost calls. Score **the entire request** including every ordered field on the same open development inputs. Each program has two possible fits of exactly the same size.

Share two signed 2,304-entry detectors across the five measurements of each field. A short mixing matrix supplies its first word, last word, mean word and outside-neighbor coefficients. Use five detectors for the common span score and two per operation for the prompt and mean responses. Include all names, both centering vectors with four bits per value and one half-precision scale per 32 values, the score tables and mixing coefficients in half precision, framing and a SHA-256 checksum. Fit jointly across all six desks and write self-contained files. No cached hidden-state matrix or fitted whitening dictionary is available at serving time.

* Weight control uses signs of the leading left singular vectors of each map with least squares to recover its coefficients.
* Response fit takes leading output directions on the **fitting** states and signs the corresponding input vectors. For each map W and feature matrix X, fit binary B and real C to minimize the squared error between XW and ZBC. Z uses the compressed mean vectors. For operation detectors stack the two state types by rows. For each of four rounds solve for the small C matrix, then greedily flip up to 96 signs per detector in sequence. Choose the exact largest positive reduction with C held fixed, stop at 1e-12. Refit C once more. During decoding expand the two files by the same code. Apply the original span and action algorithm without threshold tuning, a catalog prompt or postprocessing.

## Stop

Require response fitting to reach at least 59 correct calls, remain within two calls of or beat the vocabulary-restricted FP32 result and gain at least four over the equal-byte weight control. Otherwise stop before any live GPU measurement of this representation. Success would still require stronger compressed controls, an actual lifecycle saving and new independently scored inputs.

On Mars use one numerical thread and TAPS.sha256. Run python3 -B taps.py train OPEN_DIRECTORY FEATURES NEW_FOLDER RANGES_FOLDER followed by the same command with grade in place of train. Repeat in a new directory, at most six minutes per pair. Require identical trained files and grades. Store receipts/taps.json and recount with python3 -B taps_report.py. No model execution, service invocation or reserve access.
