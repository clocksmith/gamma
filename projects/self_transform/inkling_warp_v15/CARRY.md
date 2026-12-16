# Let the same layer leave itself one number

**Can an attention layer's earlier output tell a later visit how to write the answer?** The [original three-visit graph](GEOMETRY.md) already sends messages across language-model depth. Here we give each core layer a private scalar for each live position, extracted from its own output projection. We compare using it against an equally small correction reading the current visit. This is separate from the [intervention on the model's four existing feedback messages](EXCHANGE.md).

## What changes

Write y = W h for each ordinary attention output projection. W is 2,304 by 3,072. In the first core visit leave y alone. The treatment writes a correction to the result y in the second and third visits. No existing value, key, query or router matrix is changed. All 48 block calls and all ordinary expert evaluations still run.

All variants add 0.01 × b[t] × s × u. The 24 gains b are tied to receiving **calls**, and u is a shared direction in the residual basis. A second direction v selects a scalar s. The two signed directions below are divided by four after decoding. Use no future tokens.

| Method | Scalar | Bytes |
|---|---|---:|
| echo | v·y from the same layer's preceding visit, before this extra write, divided by 48 | 3,016 |
| current | v·y at this visit divided by 48 | 3,016 |
| head | v·h at this visit divided by √3072 | 3,496 |
| offset | 1 | 1,576 |

Echo observes the full input to the current projection through the ordinary network. The scalar it adds arrives separately from twelve blocks earlier. The extra operation on a fixed tape of the original outputs is triangular in depth. In real arithmetic subtract each correction in original visit order after recovering its earlier source. This is **not** an inverse of the entire language model. The actual exact undo discards the modified history and removes the read hook. Check the whole model and full factual logits after every variant. A diagnostic that keeps a weight backup or simply subtracts a rounded edit would be a different experiment.

Each packet has a fixed eight-byte header, 24 FP32 gains, five bits per signed coordinate in −15 through 15, and a 32-byte SHA-256 digest. Decode into one or two FP32 vectors plus the gains. Echo needs at most twelve retained FP32 scalars per position during a forward, plus transient operands and outputs. It drops them at the end of that forward. No extra token history is carried between calls. Report CPU RSS, including training. The current correction corresponds to a rank-one update with input direction Wᵀv at a given site. The head control is ordinary additive low rank. Any runtime that exposes the same sequence of calls can implement echo, so a win cannot establish a need for in-place writes.

## Comparison and retirement

Check CARRY.sha256 and the frozen [training setup](SMALLFIT.md). One seed, 151901, per intervention. Initialize by rounding standard normal values scaled by four, clipping to 15 either way. Gains start at zero and must reproduce all factual logits. Use 16 updates, Adam, gradient norm cap one, direction rate 0.24 with straight-through rounding, gain rate 0.12 with absolute cap four. Select by the least validation loss at steps 8 and 16, breaking ties toward 8, then by the same validation loss over arms, ties in table order. Check all 16 native function outputs and the factual probes on the serialized packet. Only the validation winner may enter two additional orders with new initializations and shuffles under the original seeds. Require at least 12/16 native and 15/15 facts in each attempt with a range no greater than two. A claim for delay also needs two more successful functions than **each** current-only alternative at equal retention. Otherwise keep the cheaper successful conventional control where appropriate. No selection using protected results. No development result here can qualify a rung.

Check the site and trace against the pinned CPU implementation and every input SHA-256. Before starting, compare the 48 calls against direct vector operations in all four cases. Require a gradient into the matching earlier layer only with echo in a test without other connecting paths. Check cleanup on an exception, and reject one single-bit error per byte. On Jupiter use python3 -Bu carry.py NEW_DIR [REPLICATED_METHOD] with six CPU threads, 52 GiB limit, 90 minutes and 6 MiB of new files per invocation. Grade on Mars and run python3 -B carry_report.py LABEL [REPLICATED_METHOD]. No new reserves or old blind data.
