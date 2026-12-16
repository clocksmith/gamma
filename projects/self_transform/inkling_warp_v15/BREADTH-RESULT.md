# Different solutions inside one successful family

**Three fresh attention fits solved 16, 16 and 14 functions and retained all 15 original factual answers.** The 13,960-byte expert output program scored 5/16 and kept 15/15. Only attention cleared the [disjoint-site requirement](SMALLFIT.md). Stop before training a selector for these families. Four examples in the prompt already solve all 16. Self-Transform remains at Rung 2.

## Which differences matter?

The first two 12,360-byte attention programs agree exactly in text on just **one** of 16 functions, in parsed structure on 15, and in behavior on every tested input. On `wagon`, one chooses the first argument on strict inequality and one includes equality. Choosing either equal value has the same effect. The third fit adds a special case for a nonpositive first argument, passing only 229/324 inputs. On `star` it reverses the two return branches, passing 22/324. Both mistakes are well-formed programs. Each arm ran with its original constant gains through all 48 blocks. The two-point spread meets the preregistered limit exactly.

Changing only the pre-sigmoid router projection gave **zero** valid native programs. The independent translator salvaged nine. That fit used hard expert selection with a training surrogate. A separate question concerns [offsets affecting selection alone](SMALLFIT.md). Fitting only keys and values in the twelve recurrent layers yielded three complete native successes. Those sites are a subset of attention. Each of the five expert-output programs the evaluator could parse passed all 324 cases. The other eleven failed to parse. Translations rescued none.

[All grades, costs and recovery checks](BREADTH-TABLE.md) come from [one execution](receipts/breadth01.jsonl) with six independent fits, three on attention and one each elsewhere. Sixteen updates per arm, selection on validation loss at steps 8 and 16. Each new attention fit changes the initialization, and the later two also vary batch order. One failed configuration does not rule out all possible uses of its sites.

## Nearly orthogonal edits with a common direction

This [comparison across starts](SEEDS-TABLE.md) was developed **after** inspecting the results. Treat it as a new hypothesis. For each family let a be the 24 gains, r the vector written and g the input direction read. The inner product of two nominal edits summed over layers is the product of the three vector inner products. Sum these values over Q, K and V and divide by the two full norms. Count each physical matrix once, before any backend rounding. Even summing absolute values of the site contributions gives a cosine bound of 0.016 or less. Opposite signs in different layers cannot explain the small total on their own.

Yet the learned changes to the value read vectors, g minus the exact initial g, have pairwise cosines **0.855, 0.779 and 0.777**. These quantities depend on the parameterization. A simultaneous sign flip of factors can represent the same operation. Global weight angles also ignore the inputs the model actually sees. This result suggests a direct experiment exchanging only the learned direction across fits, with initialization and constant-output controls. It does not establish different reasoning pathways or the necessity of that direction.

## Independent recount

Check BREADTH-RESULT.sha256 and its dependencies. Run `python3 -B fit_report.py breadth01 breadth` and `python3 -B seeds.py` to reconstruct both tables. The latter checks the initialized packet digests against the training events. To regenerate the initializations use `python3 -B starts.py receipts/breadth01.jsonl EMPTY_DIRECTORY` on the original CPU stack. A grader with the open prediction files can also run `python3 -B seeds.py PREDICTION_DIRECTORY DEV_PROMPTS` and compare with [the syntax hashes](receipts/breadth01.trees.json). That step verifies the prediction and grammar hashes before parsing. Only predictions returned for grading. No reserve or evaluation key went to the worker.
