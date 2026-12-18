# Accounting for selected and rejected interventions

These checks supplement the [frozen comparison](PLAN.md). They do not add a policy, change its budget or affect the pass criterion. They can be run from released votes, readouts and keys.

1. Reconstruct each training coefficient from the signed gaps and two-token probabilities by solving a separate least-squares problem with the original features and explicit regularization rows. Rebuild the evaluation rankings, choices, adoption decisions and optional calls independently. Report mismatches. Numerical tolerance applies to real-valued scores only. No bit or rank decision may differ.
2. For a reference point, draw five of each round's 20 items uniformly without using any signal. Report the exact expected number of errors found, available repairs, spoiled answers and net change under unconditional adoption. Show the middle 95 percent of the distribution for this randomized rule using counts of equally likely subsets. This distribution describes a random router on the observed cases. It cannot give confidence limits for other jobs.
3. Account for the entire difference between FC and F0. On new calls count FC's actual changes. On abandoned calls subtract F0's changes. On common calls count changes in adoption. Repeat against the simple confidence router with and without its adoption gate. Use no hypothetical replies in this decomposition. Count mistakes shared by both models separately from fixable errors. Report what accepting all would have done on the same list.
4. Charge for the complete peer panel even when only some of the calls would be used at serving time. Recompute both chat prompt hashes from the released inputs and check the hashes of the fitted methods, results, code, data and timing records. Time each offline verification separately from inference.

These diagnostics use the same 240 evaluation items, with each job yielding 12 related observations. They establish no additional generalization or promotion result.

## Did the pre-call forecasts predict gains?

Before opening the evaluation key, add one descriptive [forecast check](forecast.py) for the five learned policies. Each predicts a signed change in correctness **if the helper's answer is adopted unconditionally**. Compare its total prediction to repairs minus losses on the selected and skipped requests. Under the same 240 outcomes, compare mean squared error with predicting zero gain everywhere. Zero is also the average gain on the 144 training examples. Use raw scores, count any estimates outside the possible range and never clip or retune. A signed gain is neither a probability nor a price. Adoption, context disclosure and elapsed time remain separate. This does not change the primary comparison.
