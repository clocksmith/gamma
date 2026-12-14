# Can a specialist learn 32 calls with new arguments?

## Stage zero. New development task, frozen before fitting

The [two-desk study](../dispatch/README.md) failed its external-generator test immediately. Here the action identifier alone never determines the complete output. Each request needs a typed operation and one to four **actual argument spans** with field names in mention order. Every complete answer is unique across the partitions. On 101 of 128 development requests at least one value string is absent from fitting answers. Three slot types in development do not occur in fitting. Those cases count. All actions are inert data. No answer invokes a tool, executes generated code, or performs a real user request.

Read the English training partition of [MASSIVE 1.1](https://huggingface.co/datasets/AmazonScience/massive/tree/ff6bd8e4b27c3543e4f8fe2108f32bb95a6f8740), credited to [FitzGerald and colleagues](https://arxiv.org/abs/2204.08582), Amazon.com Inc. or affiliates, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Use the original English intents, slots and span labels. Our split, format and procedure are new. The archive SHA-256, normalized input selection, exclusions, split hashes, 32 named intents and tokenizer are pinned in [slot_data.py](slot_data.py). Do not import dataset code. The prompts are public and might occur in pretraining. This is a new allocation from a public source rather than a claim of pretraining exclusion or an official leaderboard score. We selected verbs and limits using **source counts and example lengths**. No model predictions entered the choices.

Each of 32 operations in 14 scenarios has eight fitting utterances, four development utterances and six reserved utterances. No duplicate normalized utterances. The [commitment](slot-layout.json) covers the 192 reserved requests and answers. Only the fitting records and unlabeled development requests go to the experiment process. No inference on the reserved set, no access by the fitting process and no change based on that split. Development cannot itself promote the claim. Release reproduction instructions, per-case hashes, scores and rules.

### Grading

Use one call on a line. The original intent name precedes arguments separated by vertical bars. Each argument has the field name, equals sign and exact value. The text must terminate within 48 tokens, including the message end. Permit edge whitespace around the call, each field, name and equals sign. Do not re-order, translate, synthesize or normalize field values. No other text. Score the **entire parsed call** against source fields. Also report raw exact strings, action alone, ordered typed values alone and validity. Each request is a unit. Give every item equal weight. Both action and values must be right simultaneously. Compare an independent equivalent string canonicalization with the structured check.

### First veto. External solutions

Fit a generator with two distinct opportunities to replace inference.

1. Lexical control. Fit the same word and within-word character ridge as in the desk screen to the intent. For the fields fit a separate word tagger with regularized multinomial logistic loss and local context, using the action as a feature. Decode tags jointly by Viterbi with valid typed spans, and render a typed call by copying the marked spans. Give the tagger true training actions, but require predicted actions on every development request.
2. If the first control does not veto, extract last-layer features of the same original Inkling model at the request boundary and the final subtoken of each input word, with the unmodified prompt. Use a ridge readout for action and token features plus local context for fields. Test combinations of the two action and two field predictors including mixed combinations. No development hyperparameter search. Freeze details before running. Charge both generators for classification, extraction, decoding and the codebook. They can exceed the deployment limit as a conservative screen. Report their actual sizes.

**Stop on any outside score of 64/128 or better.** This is an engineering veto, not a significance test. It measures a sufficient alternative. A lower score cannot prove all possible outside solutions fail.

### Second veto. Empirical rank

If the outside controls all complete fewer than 64 requests, run independent FP32 LoRAs of rank 1, 2, 4, 8, 16 and 32 at the same three attention outputs, layers 11, 17 and 23. Use the actual repeated model, full-vocabulary loss and unrestricted complete generation. Freeze the optimization rule and error checks before fitting. No per-rank development selection or truncating a larger fitted adapter. Require rank 32 to exceed rank four by **at least 20 of 128 calls**, and to improve on the original model and the best external system. Also check training behavior and retention. If rank 32 fails to learn, distinguish optimization failure from evidence of parity. A gap is evidence about these trained adapters on this distribution. It cannot bound the minimum rank of any network that solves it.

### Forbidden until both gates pass

No new complex fit. Retain the 16,384-byte total per specialist cap, counting all seeds, headers, scales and fitted state. Measure actual feasible quantized ranks from the layout. Even at these three sites a two-bit rank-four dense pair needs 16,128 payload bytes before metadata. Also compare [VeRA](https://arxiv.org/abs/2310.11454) with fixed random factors and learned scaling, fresh full-budget shift, pure learned turns, turn plus independent harmonic shears, and a permuted pairing of the same weights. Hold out the fresh requests through the entire design and selection stage. A strong outside procedure takes precedence over an internal-only comparison. System tradeoffs are a separate question. No claim about autonomous or improving edits follows.
