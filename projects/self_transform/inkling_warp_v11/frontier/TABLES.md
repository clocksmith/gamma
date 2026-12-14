# Best possible decisions from one or two LoRA scores

Numbers show correct items / complete pairs / ordered pairs, out of 32 / 16 / 16. Each of the three maxima can use its own monotone function and all true answers. A deployed classifier cannot use these answers. The zero rows give outcomes at the original decision threshold.

| Group | Plain zero | SVD zero | Plain ceiling | SVD ceiling | Joint ceiling |
|---|---:|---:|---:|---:|---:|
| solo-S2 | 16 / 1 / 10 | 22 / 6 / 12 | 19 / 4 / 10 | 23 / 7 / 12 | 24 / 8 / 15 |
| binding-S2 | 14 / 3 / 6 | 16 / 0 / 9 | 18 / 4 / 6 | 21 / 7 / 9 | 26 / 10 / 13 |
| solo-S4 | 15 / 1 / 8 | 17 / 1 / 13 | 20 / 7 / 8 | 27 / 11 / 13 | 27 / 11 / 15 |
| binding-S4 | 13 / 3 / 6 | 16 / 0 / 8 | 20 / 5 / 6 | 20 / 4 / 8 | 22 / 6 / 9 |
| binding-S1 | 17 / 5 / 8 | 16 / 0 / 12 | 21 / 8 / 8 | 25 / 11 / 12 | 26 / 12 / 13 |

Where both adapters score a negative example at least as high as its paired positive, every jointly nondecreasing combiner must also tie or reverse that pair. Other obstructions can arise from comparisons across different pairs. The verified maxima account for both. They give no bound for another layer, another optimizer, nonmonotone functions, or a model retrained on new evidence.
