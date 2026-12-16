# Do Reploid's 18 file tools force a long prompt?

**The full directory and original help for any two chosen tools fit in at most 948 Inkling tokens.** Choosing those two correctly remains an open question. File size alone gives no reason to expect a specialist to beat a short prompt. This is an exploratory static measurement. No model generated answers and no Reploid tool was invoked.

I took the [Reploid surface at 5ebabeb90](https://github.com/clocksmith/reploid/blob/5ebabeb901091d5a8d2732bb0c283b563eb1f76d/shared/config/tool-surfaces.js) with the tool writer available. Zero has a different surface. The [reader](directory_tools.mjs) extracts declarations from the pinned source tree without loading the product. These are alternative representations of selected fields. They do not establish what the chat runtime actually sends.

| What the model receives | Inkling tokens |
|---|---:|
| Compact JSON of the tool metadata as declared | 3,754 |
| With argument schemas added for four tools | 4,009 |
| All structural information, including a legend | 474 |
| Same structure and all 18 original tool summaries | 969 |
| Same structure and just one tool's summary and field explanations, maximum | 769 |
| Same structure and two tools' summaries and field explanations, maximum over 306 ordered pairs | 948 |

Four tools have no declared input schema. For Grep, Find, Head and Tail the [encoder](directory_cost.py) checks names against the arguments used by each implementation. I supplied natural types and required markers for these ten fields. They are assumptions. A JavaScript function can accept other inputs. No alias support, runtime preconditions, permissions or unrecorded defaults are inferred from these shapes.

I decoded the 474-token form and checked equality after removing explanatory strings. That preserves 77 top-level arguments, nested fields, defaults, enumerations and the recorded capability metadata. Restoring the 18 summaries and 67 field descriptions reproduced the augmented objects. For example, the required path field alone cannot explain when EditFile needs replacement text or patch operations. Runtime policy checks still belong to the application.

## Decision

Give an ordinary system the compact directory, retrieval and deterministic validation. Include retrieval mistakes, chat markers, user turns, past evidence and generated tokens. Even 948 tokens leave only 76 positions in a 1,024-token window. Nothing here guarantees that a question fits, that a model understands the notation, or that it recalls earlier turns. The hardest cases would need more than two tools at once or lose decisive details during selection. Compare on those before paying to fit another edit. This cannot earn a rung.

## Replay

Use Node 22.20.0 with the Reploid checkout's Babel parser 7.29.15, Python with tokenizers 0.22.2 and the same tokenizer as [the assistant study](desks.py). The [receipt](receipts/directory.json) pins the source files and rendered bytes. A tool entry holds the argument count and tokens in the augmented JSON for that entry. The two numbers for ordered pairs count the pairs and the maximum JSON cost of two entries alone. The selective text form uses a separate measurement.

~~~sh
shasum -a 256 -c DIRECTORY-RESULT.sha256
python3 -B directory_cost.py "$REPLOID" "$TOKENIZER" | cmp - receipts/directory.json
python3 -B directory_cost.py "$REPLOID" "$TOKENIZER" help Find Grep
~~~
