# Three prompt policies on the same six assistant contracts

**Which complete calls can an unchanged resident model produce when we provide the action catalog, examples or retrieved examples?** These are [known development requests](DESKS.md). The comparison measures how much room a compiled specialist has, before fitting one. It never executes any action.

## Trial

Load one Inkling checkpoint in the six-thread Jupiter CPU service. Use only the pinned desks.json produced by desks.py on Mars. No development answers leave Mars. The shared setup provides the correct broad domain in every arm. Use a bare catalog, an atlas with one example of each action and four retrieved examples near the request. The examples come from the six fitting rows per action. Run the three arms on every domain, rotating first position by one for each domain. Use the existing shared-prefix prefill with at most eight sequences and 880 distinct prompt nodes per batch. Generate greedily through the end marker or 48 tokens. Limit 115 minutes, 52 GiB peak RSS, 6 MiB of private scratch.

Require identical reference probe digests after every method and the whole-model digest after every group of three. Count prefill nodes separately from the unshared token sum. Include all generated tokens, charge for incomplete responses and log peak active history. No speed claims from a single ordered CPU run. Prompt construction and the retrieval index have costs outside these model times.

## Scoring

Mars rechecks the private token file hash, opaque request set, ordered batch inputs, prefill nodes, output digests and token charges. Compare the whole ordered call with the original action, labels and values. Require the end marker and agreement between the structured parser and a second literal check ignoring only separator and outer whitespace. Exact, valid, ended, action and argument judgments were compared to the original slot_score.py (SHA-256 398ff85a475aee73a14d7847063666994c17419dc2867802c535c56746485a13) on 1,792 variants of open gold calls prior to launch. Keep raw text local. Store only case and response digests and outcomes.

Count a domain as already solved by prompting if any single policy reaches 80% complete calls there. Five such domains would leave at most one domain for the two required heavy-tier wins, closing the proposed six-domain selector test here. Stop the ten-point accuracy direction if any one conventional method reaches 116/128. Include the [six classifier variants](DESKS-RESULT.md). Display the best answers by domain and unions by case as unattainable hindsight bounds. They cannot act as real selectors. Passing the headroom checks alone earns no capability claim.

## Replay

Check CATALOG.sha256 and dependencies. Run python3 -Bu desk_serve.py desks.json NEW_DIR under the [six-thread CPU controls](SMALLFIT.md), redirecting events into NEW_DIR/events.jsonl. On Mars run python3 -B desk_grade.py NEW_DIR OPEN_JUDGE TOKENIZER desks.json. Copy just those grades and events to receipts/LABEL.score.json and receipts/LABEL.jsonl. Recount with python3 -B desk_report.py LABEL.
