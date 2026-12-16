# Can two reasoning histories jointly identify the right fields?

**Choose the same next token in two different histories and feed it back to both.** Four fixed output corrections failed even with [perfect switching](FORKS-RESULT.md). Two distinct prompts can disagree earlier in the computation. A third program can process the examples under the edit. None of these comparisons requires fitting another model.

## One exact question before paying for two histories

Use the unshifted legal logits at 422 true decisions across 64 [validation calls](POTENTIAL.md). A is four retrieved examples. B is the attention correction applied to a catalog. C is the same attention correction applied to the four examples. For each pair, at each legal token use the score

    score = (1 - t) * first + t * second

Allow t between −1 and 2. This includes limited subtraction and both original programs. Coefficients are shared across all requests. Compare one shared coefficient to three separate coefficients for the action, name and value phases. The value phase also includes ending or starting a new field.

Each competing token contributes a linear inequality in t. A tie succeeds only against a token with greater ID. Intersect all inequalities for one request within one phase. The answer is an interval with two independently open or closed endpoints, a singleton, or nothing. Exact rational arithmetic on the stored binary numbers resolves ties. Every complete correct path is a box. Enumerate all endpoints and the intervals between them to find a point in the most boxes. Check singleton ties, contradictory boundaries and constant logits against direct scoring. Verify every endpoint behavior at t = 0 and 1 against the original scores. This is an exact maximum **on the given logit traces**. Finite device arithmetic, alternative prompts, sampling, beam search or a decision rule varying within a phase can give different results.

## Do the directions transfer?

Hold out each validation domain from coefficient selection in turn. Use only the intervals from the other five domains to form the list of endpoints. Always include the two limits, both original settings and 1/2. Test those points and the midpoints of adjacent distinct points. Break ties in number correct by preferring the coefficient closest to 1/2 then smaller, in action, name and value order. Choose separately for each fixed pair and number of coefficients. Sum the excluded domain results. Give the simple average without selection as a control. A model's original training and checkpoint selection have already seen these domains. No claim of fresh validation.

The maximum over all three pairs counts as a diagnostic. If no fixed pair and phase count gets 40/64 with at least five more than every single source under the excluded-domain procedure, close this combination. Otherwise choose by excluded-domain count, fewer coefficients, then AB, AC, BC. Require the choice fitted on all six to retain those same absolute thresholds. Refit just the coefficients on all six. Check serialized FP32 rounding against the exact intervals before allowing an open generation. Compare against the matched ordinary two-history rival, other single methods and the strongest application with all overhead included. Require 13 more complete calls than the strongest rival and every known fact retained before considering fresh evaluation. This is an external operation on a single checkpoint with two contexts. Charge both branches, their caches, the fitting pass and every program byte. The spectrum of an internal matrix is irrelevant here.

No other model execution during screening. On the grader run `python3 -B mix_scores.py potential01 DESKS TOKENIZER RUN_FOLDER` twice. Keep only exact interval endpoints and case hashes in receipts/RUN.mix.json. Recount with `python3 -B mix_scores.py potential01`. Limit 90 seconds and 1 GiB per run. All sealed cases stay closed.
