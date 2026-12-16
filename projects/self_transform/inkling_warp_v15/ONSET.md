# How much of the specialist lives in the text it starts with?

A changed first token is an external intervention anyone can reproduce. The *history that produced it* can depend on a specialist. Compare the two directly before treating a successful first token as evidence for a persistent edit. The [previous header check](HEADERS-RESULT.md) changed completed text under shortened executions. Here all arms run the complete 48-block model and every supplied token can change what follows.

## Test

Use the same saved [e101](VISITS-RESULT.md) attention schedule, selected after seeing the original scores. Include the same gains on the outer layers. Use the pinned development prompts, 96-token cap including any supplied tokens, greedy decoding, frozen independent [Mars grader](GRADE.sha256), 324 inputs per function and base factual checks. No fitting, new selection, or reserve data. The full schedule already achieved 16/16. Zero-shot base achieved zero and four examples achieved 16. These are comparisons on a known development panel.

| Arm | Prompt processing | After predicting the first answer token |
|---|---|---|
| literal | Base | Supply the one token fn, then continue with base |
| header | Base | Supply the declaration through the opening brace, then continue with base |
| written | e101 on the whole prompt | Turn the edit off. Keep the exact history it produced |
| marker | e101 on the final reply marker only | Turn the edit off. Keep that history |
| late | e101 on the final reply marker only | Continue with e101 |

For header, read the name and parameter declaration from the ordinary request using an anchored expression. Never use the answer or an inferred formula to supply any token. The two literal substitutions apply only to this explicit grammar. Replay forced tokens through the same decoder and report count. A production code rival could also prefill a known declaration in parallel.

## Falsifiers and controls

* Require the exact original base prefill logits in both ordinary interventions and the original e101 prefill logits in written. Hash the actual valid KV rows preceding the last token and the corresponding surviving earlier convolution rows in all variants. Require exact agreement with base on those slices in marker and late. Require both the full active history and initial logits to agree between those two arms. Verify the entire checkpoint and factual logits after removing each treatment and dropping its cache.
* Compare the first-token identity, complete program grade, native score and losses relative to e101. If both issued the same visible first token and then use only base, a difference in subsequent text between written and literal cannot be explained by that token. A marker to late improvement isolates an effect of continuing the intervention after a matched prefix. Report a 15/15 factual requirement on each activation mode. The literal rules only affect matching requests.
* A code control at 15 native or higher eliminates the need for a persistent edit at the earlier 15/16 threshold on these requests. At least 15 native and 15 facts in marker suggests a single localized action might suffice. If only late achieves that among the two delayed arms, investigate ongoing work on the answer. Failure of both at that threshold means the evidence does not justify claiming delayed activation retains the previous quality. Require 16 native to match e101 exactly. No pass here is sufficient for a language or service advantage. Compare true serving cost against executable shortcuts and ordinary delayed adapters before any such claim.

## Procedure

Use ONSET.sha256 plus the worker requirements of [VISITS](VISITS.md). Run `python3 -Bu onset.py NEW_DIR` after sourcing the pinned CPU environment. Use the original worker and six threads, under 52 GiB peak and 30 minutes, 4 MiB extra disk. Keep answers and keys separate. Recount on Mars using `python3 -B onset_report.py onset01`. Times include forced token ingestion, exclude separate cache hashes from generation, and are single observations.
