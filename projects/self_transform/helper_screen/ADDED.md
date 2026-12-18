# Arms added after the freeze

Added on 2026-12-18 before any output was graded. Inkling had answered 386 of the 480 requests. No key had been joined to any output.

## Why

The [plan](PLAN.md) left out Inkling's own thinking because the pinned CPU reader stops at 128 tokens and cannot generate. That was the builder's mistake. [`inkling_warp_v12/turns/incremental.py`](../inkling_warp_v12/turns/incremental.py) already decodes with a cache on CPU inside a 1,024-token window.

Every study on this track has run Inkling with the system line `Thinking effort level: 0`. The model's chat template writes `0.9` when no level is given.

## Arms

| Arm | System line | Thinking |
| --- | --- | --- |
| `inkling-t9` | `Thinking effort level: 0.9` | greedy, at most 400 tokens |
| `inkling-t2` | `Thinking effort level: 0.2` | greedy, at most 400 tokens |

Both use three passes, six CPU threads and the instruction text of the base arm.

The prompt ends at `<|message_model|>`. Inkling chooses its next token. If that token is `<|content_thinking|>`, the worker decodes until `<|end_message|>` or the 400-token limit and closes the message itself after a cut. Any other first token means no thinking for that request. The worker then appends `<|message_model|><|content_text|>Answer:` and reads the options as the base arm does.

The format comes from the copy of the Inkling template shipped with llama.cpp (SHA-256 `0aa1aa0c729d90176dcaa00c440c8faffca2957ffb2cc4b79456ee6d02bcf43b`). The official file pinned by [`generation.py`](../inkling_warp_v11/antiloop_generation/generation.py) was not available to this session.

## Rules

- The decision rule, the two locked sets and the lock order are those of the plan. An added arm's outputs are hashed and committed before they are graded.
- The result reports these arms separately and says they were added after the freeze.
- The worker is checked on the practice items first. They decide nothing.
- `inkling-t9` runs first. If its measured speed leaves no room for `inkling-t2`, that arm is dropped before any of its outputs exist.
