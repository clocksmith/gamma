# What one extra observed symbol buys

A byte must survive in six weight pairs. Each pair may change one position by one binary16 step. On the [same distribution of physical starts](PLAN.doc.jsonl), the phase observation achieves **2.832714 changes per byte**. Every decoder seeing only the twelve parity bits requires **at least 2.8359375** in expectation. The exact separation proved here is small. The previous linear comparison had a larger gap.

| Rule | Exact expected changes per uniform byte | What is fixed |
|---|---:|---|
| Best linear parity | 761/256 | Same cost at each starting parity word |
| Any parity function | ≥ 726/256 | Uniform starting parities |
| Conditional phase | 742579/262144 | Same physical starting positions as the parity bound |
| Conditional phase with a shared shift | 14687/5184 | Any starting point, six independent uniform trits of shared randomness |
| Independent changes to both axes | 708/256 | Relaxed scalar control |

The exact difference on the common distribution is at least 845/262144 changes per byte. The phase code can also be implemented as a table. Its deterministic worst start costs 734/256, above the general lower bound. Neither exact model outputs nor application speed follow from the proof. Both the observations and the restriction on joint movements matter.

[Argument](PROOF.doc.jsonl) · [Counts](bounds.json) · [Second implementation](cross.py) · [Prior linear comparison](../phase_rate/README.md) · [What happens if both weights can move](../phase_bank/RELAX_RESULT.doc.jsonl)

The lower bound applies to arbitrary partitions into 256 classes of **unequal** sizes and any choice of representative after inspecting the starting weights. It comes from counting common starts at small movement radii. A graph on separated words prevents too many of the same common starts from being counted twice. It leaves open the optimum for unrestricted parity functions and for richer observations.

Run `bash verify.sh` in the full Gamma tree with Python 3.10 or later. This reproduces both the finite bound and the exact upper costs with the standard library. The two programs use different counts for the common balls, triangle restrictions, integer inequalities and phase partition. They were written in the same study. No independent external audit, model access or new fitting cases are implied.
