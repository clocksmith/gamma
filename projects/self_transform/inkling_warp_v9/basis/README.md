# Greedy projection screen

Percentage of target squared norm retained before coefficient quantization. Higher is better. Each pair of columns gives the 16-atom and 24-atom results.

| Layer | Factor | Dictionary | Missing 16 | Missing 24 | Time 16 | Time 24 |
|---:|---|---|---:|---:|---:|---:|
| 23 | output | head | 80.40 | 81.57 | 79.08 | 80.51 |
| 23 | output | anchor | 3.37 | 4.35 | 3.03 | 4.09 |
| 23 | input | v/anchor | 2.54 | 3.38 | 2.73 | 3.22 |
| 23 | input | v/E | 19.69 | 22.30 | 16.41 | 19.29 |
| 23 | input | q/anchor | 2.52 | 3.37 | 2.28 | 3.05 |
| 23 | input | q/E | 8.98 | 12.78 | 9.05 | 12.23 |
| 23 | input | gate/anchor | 1.45 | 1.91 | 1.31 | 1.75 |
| 23 | input | gate/E | 5.40 | 7.38 | 5.05 | 7.13 |
| 17 | output | head | 11.24 | 16.30 | 11.69 | 16.48 |
| 17 | output | anchor | 3.64 | 4.78 | 3.98 | 4.84 |
| 17 | input | v/anchor | 15.06 | 16.63 | 5.32 | 6.29 |
| 17 | input | v/E | 18.87 | 23.95 | 11.02 | 14.02 |
| 17 | input | q/anchor | 2.37 | 3.03 | 2.37 | 3.02 |
| 17 | input | q/E | 10.15 | 13.69 | 8.36 | 11.42 |
| 17 | input | gate/anchor | 2.80 | 3.33 | 2.55 | 3.44 |
| 17 | input | gate/E | 8.13 | 10.80 | 7.91 | 10.72 |

All tested dictionaries missed 85%. Even the best 24-atom input result fell below 24%. For comparison, v8 selected 88 entries directly and retained 57.42% (missing) and 43.82% (time) at layer 23. These budgets and parameterizations differ. We rejected the tested reconstructions. Greedy failure does not upper-bound the best sparse fit. No mixed dictionary, residual-coordinate supplement or new codec was evaluated.

## What the target means

For a fixed, unit-length input direction d and output perturbation u, adding u dᵀ to the output projection adds u times the scalar dᵀk at each position. We differentiated binary loss through the packed network and contracted the local gradients against that scalar. At layer 17 this sums over all three uses of the same parameter. At each top-eight routing choice the derivative is local to the selected experts. The scores here measure reconstruction of this chosen direction. They say nothing directly about accuracy after a finite step.

The v8 layer-23 keys come from the archived native run. The CPU reconstruction had cosine 0.99999993 on missing information and 0.99765942 on deadlines. For layer 17 we obtained a separate direction per pass from CPU keys and normalized the sum. It is a new diagnostic target. The VJP uses the CPU checkpoint path at each site, with FP32 accumulation and selected packed experts. The four packed matmul adjoint checks had relative errors below 0.000003. These are numerical checks, not an identity claim across runtimes.

E denotes unnormalized frozen token embeddings. The alternatives project through query, output gate, or value matrices. For value we repeat each of eight KV heads three times. Anchor refers to the real hidden states after layer 5 on the sixteen fitting prompts, with the same projection for input dictionaries. Neither those states nor the original embeddings directly equal the gated attention input. All layer-5 states were available optimistically without a packet charge. Head denotes the frozen 200,058-row output matrix. See [scores and selected atom indices](capture.json), [target construction](probe.py), [packed adjoint](transpose.c) and [selection](omp.py).
