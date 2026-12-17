# Trying both first answers can recover at most one more complete request with the full examples

**With the recorded two-choice scores, exact joint search could raise Inkling's full-history result from 128 to at most 129 out of 160.** This bound rules out a separate search-only experiment on these development requests. It still makes sense to trace both branches when an adapter changes the first answer or the scores themselves.

| Greedy method | Both correct now | First choice could change | Already correct in that set | Could become correct | Optimistic ceiling |
| --- | ---: | ---: | ---: | ---: | ---: |
| Plain Inkling | 101 | 12 | 4 | 6 | 107 |
| Retrieve four examples | 120 | 3 | 0 | 2 | 122 |
| Keep all corrected examples | 128 | 3 | 1 | 1 | 129 |

For the same model and prefix, restrict each of two decisions to Yes or No. Normalize the two available logits at each step with softmax at unit temperature. Let `p` be the probability of the first greedy choice. Let `q` be the probability of the second greedy choice given that first one. Greedy obtains `p q`. An answer starting with the other choice can get at most `1 - p`. On the greedy first branch, the second choice already maximizes the score. Preserve the greedy path on a tie.

So only requests with `1 - p > p q` could change. For absolute first and second score gaps `a` and `b`, that condition is `a < log(1 + exp(-b))`. It needs no second branch and no answer key. The [recount](search_bound.py) checks this inequality against a 60-digit calculation of both probabilities and checks every original choice against the archived prediction.

The development answer key narrows the bound further. A changed first choice could fix a mistake only where that choice was originally wrong. If the first choice was right and only the second was wrong, exact joint search cannot recover the correct pair. The [record](search.json) lists every eligible item, including possible losses. Granting every possible gain and no losses yields the optimistic ceilings above. No altered answers were measured.

This reasoning covers exactly these logits, this order, this two-step grammar and this objective. Changing the evidence, reversing the question order, recalibrating scores, fitting an adapter or asking a user can change the distribution. The ceiling applies to none of those alternatives.

From the parent directory with the [reconstructed public key](../rebuild_open.py), use a fresh output path.

```sh
python3 -B ledger/search_bound.py "$TRUTH" check-search.json
cmp check-search.json ledger/search.json
```
