# Can an ordinary vocabulary provide the directions for a compact specialist?

**Try to learn a change of coordinates between tokens Inkling already knows, using its ordinary output rows as the read directions.** On [64 validation requests](CALL-FIT-TABLE.md) the unmodified model chose 138 of 143 copied tokens correctly when given the previous correct tokens. An error about which field to copy could precede a good copy. Test a change to action, field and boundary decisions while leaving the words themselves alone.

## The proposed transformation

The [grammar](DECISIONS.md) defines 64 output tokens S that distinguish actions, field names and their endings at a branch, including the separator and stop token. Take the subwords spelling all 70 actions and fields. Also tokenize their underscore-separated parts with a leading space. Removing every token in S leaves a disjoint set R of 84 tokens. No answer frequencies select the two sets.

At the answer boundary read the 84 scores **before** the model's final tanh cap. Keep them for the request, including when its first action token is forced. Each time a choice is needed, read the current 84 scores too. Standardize each channel with its fitting mean and standard deviation floored at 0.01 and rounded to FP16. Divide by the square root of 84. Append one of three grammatical phases and either the supplied domain or the already emitted operation as indicators, 41 numbers. A single learned matrix with 64 rows converts these 209 numbers to score offsets. Use all offsets while selecting actions and names. During a value allow offsets only for the separator and stop. Keep the original cap and mask.

For fixed flags and the first measurement, the current term has a concrete weight interpretation. With unedited vocabulary scores z and a learned normalized map M, the rule is z′[S] = z[S] + M z[R] + b. Here b contains the centering, first measurement and indicators. The corresponding change to the selected head weights is M times the existing R rows. R never changes. Applying the opposite shift in real arithmetic inverts this shear. Test the two ways of evaluating the scores in FP32 with a maximum difference below 0.005. A small numerical difference is **not** exact recovery by floating-point subtraction.

The actual experiment scores a temporary correction after the last state write. It changes no resident checkpoint word. Old outputs return by dropping the correction and recomputing. A conventional external decoder can implement it too. Any benefit here concerns representation and task quality. It cannot establish a benefit from physical mutation.

## Packet and controls

| Stored component | Bytes |
|---|---:|
| Header and semantic dictionary | 953 |
| Means and standard deviations of 168 inputs | 672 |
| 64 row scales in FP16 | 128 |
| 64 by 209 signed one-byte coefficients | 13,376 |
| SHA-256 | 32 |
| **Total** | **15,161** |

The 84 initial scores take another 336 bytes of working memory per request. The expanded FP32 reader takes 774,144 bytes in this implementation. The expanded matrix takes 53,504 bytes. The 64 composed rows for the algebra check take 589,824 bytes. None is free at runtime. The same dictionary, tokenizer, program and unchanged checkpoint must be available. A numerical rank of 64 alone would say nothing about useful directions.

Use the same [192 fitting and 64 validation examples](DESKS.md) and exact hidden states as the earlier terminal corrections. Five alternatives receive the same fitting budget. Permuted applies one common permutation of hidden coordinates across the reading rows. Random reads 84 other output rows. Repeat reads the 64 competing channels themselves and 20 of the 84 other channels, dropping the disjointness constraint. Static drops the initial question scores. Context uses just the 41 indicators. The two shorter controls store only what they use. Include the unchanged model and the existing trained and retrieval results as competitors.

Train with capped masked cross-entropy summed over 1,277 choices and half the squared matrix norm multiplied by 2, 0.5, 0.125 or 0.03125. Use at most 70 L-BFGS iterations from zero for each. Choose the lowest validation loss among the four **serialized** candidates per method, preferring stronger regularization on a tie. Check exact path counts on the 64 reused requests. These counts use logits at the correct prefix. A change in batch arithmetic can affect a close choice in free generation.

## Stop or proceed

If no fitted method reaches 40 complete paths, close the current recipe. Otherwise generate real calls for native, static and the strongest alternative by validation path count, then smaller loss, then listed order. A five-call lead over every control is the screening threshold for attributing value to the chosen vocabulary. The later 128-case comparison still requires at least 13 additional exact successes over the strongest ordinary method and all original factual answers. The separate 90 percent target is 116. Only independent data could qualify a new result.

Run python3 -Bu shear_fit.py desks.json FRESH under the pinned six-thread CPU environment. Cap at 80 minutes, 52 GiB peak and four MiB output. Require the original training and validation hashes and both original model and factual logit hashes after capture and selection. No sealed cases or model service. Recount the public scores twice using python3 -B shear_report.py shear01. Separate the comparison from the [fixed packet schedule test](FORKS.md).
