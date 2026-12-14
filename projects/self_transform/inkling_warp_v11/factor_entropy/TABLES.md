# Retaining every bit of three numerical releases

Size in bytes. Each column excludes the common 46-byte record per release. General allows the seven listed options when Zstandard is installed. The arithmetic stream includes its twelve-byte field header, model choices and lengths. The empirical sum uses a histogram of whole high words and a separate histogram of whole low words. It charges neither histograms nor coding overhead and does not constrain other compressors.

| Release | Raw | Best general | Field arithmetic | Selected | Method | Empirical sum |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| A (1) | 6,881,280 | 5,773,325 | 5,643,907 | 5,643,907 | arithmetic | 5,762,200 |
| B (2) | 26,738,688 | 22,386,228 | 21,906,278 | 21,906,278 | arithmetic | 22,473,364 |
| C (6) | 34,996,224 | 23,716,467 | 22,343,221 | 22,343,221 | arithmetic | 24,137,288 |

For 68,616,192 raw bytes the original five options gave 52,441,117. General gives 51,876,020 and the full search gives 49,893,406. With all three outer records the stream uses 49,893,544 bytes. The clean decoder returned all three original byte arrays exactly.

| Release | High bits / context | Low bits / context | Read (s) | Compare (s) | Verify (s) |
| --- | --- | --- | ---: | ---: | ---: |
| A | top four / factor type | raw low / all | 4.19 | 12.42 | 0.83 |
| B | conditional bits / tensor | raw low / all | 13.96 | 53.85 | 3.61 |
| C | conditional / factor type | absent | 19.92 | 95.07 | 4.33 |

The field settings refer only to the best arithmetic representation. Verification includes reconstruction in another process for the selected method. Total elapsed time was 208.35 s. The sum of process high-water marks was 903,053,312 bytes.

| Release | General method | Bytes | Encode (s) | Decode and compare (s) |
| --- | --- | ---: | ---: | ---: |
| A | raw | 6,881,280 | 0.000 | 0.000 |
| A | DEFLATE | 6,369,651 | 0.185 | 0.014 |
| A | DEFLATE_planes | 5,809,992 | 0.741 | 0.021 |
| A | XZ | 6,341,760 | 1.642 | 0.483 |
| A | XZ_planes | 5,799,064 | 1.549 | 0.079 |
| A | Zstd | 6,379,930 | 0.517 | 0.015 |
| A | Zstd_planes | 5,773,325 | 0.588 | 0.027 |
| B | raw | 26,738,688 | 0.000 | 0.000 |
| B | DEFLATE | 24,694,940 | 0.688 | 0.052 |
| B | DEFLATE_planes | 22,552,551 | 3.189 | 0.082 |
| B | XZ | 24,590,380 | 7.303 | 1.868 |
| B | XZ_planes | 22,554,936 | 7.220 | 0.305 |
| B | Zstd | 24,801,835 | 3.099 | 0.034 |
| B | Zstd_planes | 22,386,228 | 4.011 | 0.088 |
| C | raw | 34,996,224 | 0.000 | 0.000 |
| C | DEFLATE | 27,462,849 | 1.756 | 0.079 |
| C | DEFLATE_planes | 24,089,502 | 8.665 | 0.125 |
| C | XZ | 25,364,864 | 8.564 | 1.899 |
| C | XZ_planes | 24,184,264 | 9.101 | 0.749 |
| C | Zstd | 26,813,076 | 9.129 | 0.084 |
| C | Zstd_planes | 23,716,467 | 8.771 | 0.120 |

## What the stream can occupy

The ideal allowance for observing parities on three pairs is 51,904,512 bytes, with every pair usable and no headers. The new unframed size differs from this by -2,011,106 bytes. The [block bound](../phase_capacity/PROOF.md) still excludes blocks up to 2 pairs with whole binary outputs and 2 with arbitrary labels.

Each entry is spare bytes after charging the framed stream and accounting for the previous active-state origin and header costs. Negative numbers are shortfalls. These are capacity calculations. The last column refers to a phase code that uses one of three labels per pair. A mask says which edits are applied. All three programs must remain recoverable for every mask.

| Active | Two independent bits per pair | Four bits per three pairs | Phase | Largest number of short sites /120 |
| --- | ---: | ---: | ---: | ---: |
| A | +27,294,414 | +1,374,698 | +11,069,501 | 0 |
| B | +27,257,709 | +1,330,595 | +11,026,886 | 0 |
| AB | +27,233,214 | +1,306,098 | +11,002,481 | 0 |
| C | +27,315,259 | +1,383,742 | +11,080,766 | 0 |
| AC | +27,282,950 | +1,351,427 | +11,048,305 | 0 |
| BC | +27,250,190 | +1,318,662 | +11,015,283 | 0 |
| ABC | +27,226,467 | +1,294,953 | +10,991,375 | 0 |

The site count gives the binary code perfect grouping within each strip and the prior proportional assignment across sites. Different assignments or encodings require a separate check. The data do not give a lower bound on all lossless encodings of these particular factors.
