## Do similar answers require similar edits?

| Fits | Same text /16 | Same syntax tree /16 | Both passed /16 | Q cosine | K cosine | V cosine | Combined cosine | Absolute-site bound |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 and 2 | 1 | 15 | 16 | -0.000304 | -0.000040 | 0.016474 | 0.003380 | 0.008234 |
| 1 and 3 | 11 | 14 | 14 | 0.003900 | -0.000170 | 0.009565 | 0.004181 | 0.015396 |
| 2 and 3 | 1 | 14 | 14 | -0.000031 | 0.000028 | 0.000973 | 0.000165 | 0.005857 |

One physical matrix counted once. All cosines refer to ideal rank-one differences before any backend rounding. The last column lets every site choose its own sign independently. Syntax compares the evaluator’s parsed trees, ignoring annotations and whitespace.

## Which factor changes agree across different starts?

Signed cosine after subtracting the exact initialized factor from each final factor. Read is the input vector. Write is the output vector.

| Fits | Q write | Q read | K write | K read | V write | V read |
|---|---:|---:|---:|---:|---:|---:|
| 1 and 2 | -0.138001 | 0.245488 | 0.046224 | -0.055513 | -0.455766 | 0.855327 |
| 1 and 3 | 0.447739 | -0.808476 | 0.149695 | 0.247725 | -0.594573 | 0.779367 |
| 2 and 3 | -0.085286 | -0.113478 | 0.156468 | 0.099098 | 0.339775 | 0.776827 |
