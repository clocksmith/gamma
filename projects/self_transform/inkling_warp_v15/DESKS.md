# Six assistant contracts with the vocabulary visible

**Can a method learn which action and which exact ordered values the user requested when every method receives a small, explicit catalog?** A previous [32-action experiment](../inkling_warp_v12/slot_calls/PLAN.md) left the names implicit. A [text classifier](INTENTS-RESULT.md) nearly solved a different action-only task. An exact, typed call requires more.

## Source and exclusions

Use only the open 256 fitting and 128 development requests previously drawn from the English training partition of [MASSIVE 1.1](https://arxiv.org/abs/2204.08582), FitzGerald and colleagues, Amazon.com Inc. or affiliates, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The allocation to desks, catalogs, new prompts and experiments here are our changes. No affiliation is implied. Use **only** the two existing fit/dev exports. Do not run the old split generator or open any reserve. These examples have been studied before, including action, slot and model errors. No blind claim is possible.

Give the correct broad domain to every participant, including retrieval and the outside classifier. This amounts to a user selecting one of six tools before asking for a call. The broad domain uses the reference on the grading machine. Each desk has five or six possible actions. This deliberately measures the best case for correct tool selection. Do not score this as routing among domains. Never execute generated calls.

## Prepare once on the grading host

Use desks.py with the original argument_data directory and pinned tokenizer. Its two source digests cover the exact normalized fit and development exports. The 32 operations belong to agenda, inbox, media, travel, local and general. Use all of them. Keep six fit examples per action, selected by deterministic hash, and two for validation. The original four development cases per action are unchanged. The first 20 hashed-and-grouped fit rows of each desk can supply five disjoint groups of four for inexpensive sensitivity measurements in a later protocol. No development scores choose the grouping.

Print the original instruction followed by all action names and all distinct field names observed in that desk's six-per-action fit. The catalog thus knows every operation. A field missing from fit can still be required and must be scored. The atlas prompt adds the first hashed example of each action. The near prompt adds the four nearest examples at that desk by TF-IDF cosine on word unigrams, bigrams and character 3–5 grams. Break ties by original opaque ID. The bare catalog has neither. Send only token IDs and opaque cases, with targets only for fit and validation, to any worker. The original answer files remain on Mars. Private worker input SHA-256 is 115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54. Longest observed input among the three prompt types is 322 tokens on development. No artificial context ceiling drives this comparison.

## Strong ordinary rule first

Compare two outside logistic classifiers for actions and BIO span tags, fitted once on 192 cases and again with all 256 available cases. Share training between desks. Restrict the action choice to that desk. Train the extractor using each fitting action and use the predicted action at inference. Use contiguous spans, copy their words, and choose one to four fields by dynamic programming. Compare independent emission scores, smoothed adjacent-tag transitions at weight one half, and transitions with a field restriction from the action's fitting examples. All answer positions and labels must agree, in order. Include the best development result even though that gives an optimistic control. No credit for a correct operation with an incorrect field. Keep the older [38/128 outside result](../inkling_warp_v12/slot_calls/OUTSIDE.md) separate, since it lacked the domain information.

Require more than twelve remaining errors across 128 for a ten-point aggregate improvement to be possible. Otherwise stop the ten-point direction. Passing that test only establishes headroom. It does not warrant an autonomous selector. A useful choice between multiple independently replicated circuits must still be demonstrated, with prompt-only, retrieval, inexpensive code and matched external search controls.

## Reproduction

Run `python3 -B desks.py ARGUMENT_DIRECTORY TOKENIZER NEW_FILE`. Check DESKS.sha256. On one BLAS thread run `python3 -B desk_text.py ARGUMENT_DIRECTORY` twice with a five-minute cap per invocation. Require identical JSON and save receipts/desk-text.json. Count coefficient bytes separately from other state. Reconstruct with `python3 -B desk_index.py`. The outputs contain no original examples or answer text.
