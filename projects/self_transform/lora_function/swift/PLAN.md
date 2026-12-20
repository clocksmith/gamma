North-star link: GOALS asks for one working adapter turned into a small reversible function. This checks whether Swift is a working adapter for us before anything is fitted to it.
Headroom check: Stock Inkling gets 238 of 240 of these questions right, so answers cannot improve. It spends 38,380 decode steps, and [three plain ways to shorten its thinking failed](../../brief/RESULT.md), so there is room in cost.

# Does Swift think less and stay right?

**Frozen before any run.** Code is pinned in [FREEZE.sha256](FREEZE.sha256) and the adapter files, which match the hashes on Hugging Face, in [ADAPTERS.sha256](ADAPTERS.sha256). [Runner](teach.sh).

[Swift](https://huggingface.co/Cold-ServeLabs/Swift-Inkling-2-Mini-Unofficial-LoRA/tree/dd2c21b28ffae370cd8fe5c45d0b2529e392d688) is an adapter for shorter thinking. Another lab extracted it from a fully trained model. Its card says the rank-32 file holds 87.0% of the trained change and the rank-4 file 72.4%, and that only the query, key, value and output matrices of attention changed, in all 24 blocks.

| Arm | Adapter | Requests |
| --- | --- | ---: |
| stock | none | locked run, 240 |
| `r32` | rank 32, 25.5 MB | 240 |
| `r4` | rank 4, 3.2 MB | 240 |

The [requests](../../brief/evidence/requests.jsonl), prompt, thinking level 0.2, 400-token thought limit, decoder and stock answers come from the [brief-thinking run](../../brief/PLAN.md). Before and after the adapters, [the worker](teach.py) must reproduce the first 12 locked stock thoughts and choices exactly. [The installer](adapter.py) adds each update to a copy of the stock matrix and refuses a file holding any weight it would not apply. Removal puts the original tensors back.

**Rule.** An adapter qualifies as a teacher if it loses at most five more answers than it gains and spends at most 75% of stock's decode steps. Steps decide, because seconds depend on what else the machine is doing. Answers are hashed and committed before [grading](grade.py).

- **`r32` qualifies:** remove and restore its matrices by type and by block, to find which ones shorten the thought. The stored change is spread out: by squared size, output matrices hold 42%, queries 34%, values 15% and keys 9%, and no single matrix holds more than 4%. Block 23, where the card reports one dominant direction, holds 6% in all. Size does not say which matrices shorten the thought, so every type and block range gets tested.
- **Only `r4` qualifies:** the same steps on `r4`.
- **Neither qualifies:** Swift is set aside and the next adapter in the [ranking](../ADAPTER_RANKING.md) is checked.

A replacement function would then face stock and the full adapter on new requests from a separate author, against translation and a compressed adapter of the same size.

This is a development check. The builder drew the items, and ordinary code answers every one. It can show that Swift saves thinking here, not that the saving is useful elsewhere.
