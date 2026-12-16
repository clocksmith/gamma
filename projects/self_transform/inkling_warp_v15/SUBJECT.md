# Can the ordinary model choose better examples from its own reading of a request?

**Test whether four examples chosen to cover different likely fields outperform the nearest four, and whether eight ordinary examples close the gap.** The [first constrained comparison](USUAL-RESULT.md) got the action right on 118 requests and the complete call right on 68. Additional examples may improve fields or distract the action choice. This is a stronger ordinary control. The model weights never change.

## What selection can see

Use the same [six domains](DESKS.md), 192 examples and [common grammar](DECISIONS.md). Obtain word and final prompt states from the [existing final-block capture](FIELDS.md). Center features using support only. For each input, average cosine similarity of the sentence state and mean word representation. Convert those scores within the domain into an action distribution by summing softmax probabilities, with inverse temperature eight. For each word use similarity to all support words at inverse temperature ten. Sum by role and estimate which roles are present by the complement of the product of absence probabilities. Ignore outside labels. No request annotations are inputs. Domain is supplied equally to all competitors.

Pick four examples greedily. The score is sentence similarity plus remaining action probability plus 1.5 times the sum of remaining probabilities for represented roles. Zero previously covered actions and roles. Preserve rank order in the prompt. The other new policy uses the usual lexical procedure with eight examples. Reproduce all 128 four-neighbor prompt sequences exactly before dispatch. Require the same instructions, catalog, last user question, legal actions, fields, limits and evaluator.

Selection is exploratory. We examined feature depths, lexical mixing and coverage weights on four support folds before choosing this version. Four lexical examples included the right action and all required names across the set on 179 of 256 requests. Eight did so on 204 and the new four on 213. A single matching action and entire sequence of names appeared on 125, 138 and **119**, respectively. These are descriptive coverage counts. No development output entered the selector. The requests and earlier scores are known.

## Decision and cost

Record both new outcomes. A material advance in this ordinary control needs thirteen more exact calls over each lexical comparator with all original facts and hashes intact. A win would raise the bar for the specialist. No field recall score or hindsight mixture substitutes for a complete call. Stop the current selection recipe after these two arms. Only if it passes, consider an edit which makes the same decision within a single model pass. A new specialist still needs thirteen more than every matched competitor. A 90% score needs 116/128.

Charge the extra 48-block model read, 15,003,648 bytes for stored support vectors, 10,248,192 total bytes of query features and host selection separately. Representations can be recomputed but are not free. The original measurements used all 256 support requests. Only 192 enter each fit. No serving-speed or compact-storage claim. Repeat all factual checks per domain.

## Replay

On Mars with a single numerical thread run python3 -B retrieve_subject.py OPEN_DIRECTORY FEATURES TOKENIZER DESKS NEW_FILE twice to distinct private paths. Compare both bytes and summary to [the source record](receipts/subject-folds.json). Only the resulting input IDs and opaque cases go to the worker. Under the six-thread pinned CPU setup run python3 -Bu subject_run.py desks.json NEW_FILE FRESH. Budget 105 minutes, 52 GiB RSS, eight MiB output. Grade on Mars with python3 -B subject_run.py DESKS NEW_FILE FRESH OPEN_JUDGE TOKENIZER and repeat. Recount using python3 -B subject_report.py subject01. No access to reserves or live services.
