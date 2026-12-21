# Fitted to Swift rank 4's change, no nonlinear pair function beats plain translation

**A plumbing check, on the weights alone.** [attn_fit.py](../../attn_fit.py) fitted every function in [functions.py](../../functions.py) to the change Swift rank 4 makes, D = B @ A, in all 96 attention matrices. One row vector and one column vector per matrix type are shared by the 24 blocks, and each matrix has one gain. Each file was written into float32 copies of the real stored weights and taken out again, and every bit came back in all 56 files. No prompt or answer was involved. [Log](fit1.log) · [Pins](FIT.sha256)

| Share of rank 4's change left out, as written | 3 KB, 1-bit codes | 18 KB, 8-bit codes |
| --- | ---: | ---: |
| `constant`, plain translation | 96.5% | 92.3% |
| `cosine` | 96.6% | 92.5% |
| `sine_phase` | 96.6% | 92.5% |
| `tanh_offset` | 96.9% | 93.2% |
| `arctan_offset` | 97.0% | 93.3% |
| `sine_of_tanh` | 97.1% | 93.5% |
| `sine` | 100.0% | 99.9% |
| [compact.py](../../compact.py) at the same bytes, best code width | 94.0% (1 bit, 4 directions) | 76.7% (2 bits, 14 directions) |

**What it shows.** The curve fit chose the gentlest setting in its grid for almost every matrix type, the one closest to a constant. No curve beat translation. Rank 4's change is a different few directions in each matrix. One shared row and column cannot hold it, with a curve or without. The strongest directions of each matrix, coded, hold more in the same bytes.

**What it does not show.** A file this size cannot stand in for rank 4, so none goes to inference. Nonlinear terms were not tried with a row and column per matrix, with several terms, or on recorded inputs instead of the weights. This check is too small to rule those out.
