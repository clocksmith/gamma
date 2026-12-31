# A replay of one reversible edit to Inkling's weights

**A 4,092-byte edit took Inkling from 0 to 8 right of 8 small functions in Hemlock, and taking it out restored every bit of the three matrices it changed.** It isn't a win over simpler methods: a LoRA trained to the same file size, four solved examples in the prompt, and a fixed translator run on the original model's answers each got 8 of 8 too.

Open [replay.html](replay.html) in a browser. It is one file, needs no network and runs no model. It replays records saved on 14 December 2026, then shows two more finished studies: a sine written into the weights as they are stored, and edits that act in one or two of Inkling's loops.

## Where the numbers come from

[build.py](build.py) reads them from the saved records and stops if they disagree with each other:

| Part of the page | Records |
| --- | --- |
| Function run | [functions-run](../inkling_warp_v12/generation/functions-run), [its log](../inkling_warp_v12/generation/functions-log.jsonl) and [the recount of the facts](../inkling_warp_v12/generation/audit.json) |
| Sine in the stored weights | [real.txt](../lora_function/lifting/real.txt) |
| Loops | [receipts](../inkling_warp_v15/receipts) of `loop01`, `split01`, `blend01`, `orders01`, `bits01`, `bits02` and `device01` |

**The answers' text.** The run saved each answer as its parsed form and a digest of its tokens, not as text. [recover.py](recover.py) writes the text back from the parsed form, turns it into tokens with Inkling's own tokenizer, and keeps it only if the digest equals the recorded one. All 16 answers on the page passed. They are in [texts.json](texts.json).

## What it doesn't show

- That a reversible edit beats a LoRA, examples in the prompt or ordinary code.
- A general skill. It's eight short functions, looked at during development, in one run on one processor.
- The eight answers after the undo. The run didn't ask for them again. It checked fingerprints and the scores on 16 factual questions.

## Check it

`bash verify.sh` checks the digests, rebuilds the page and compares it. Gamma's automatic checks run it on every push to main, through [test.mjs](test.mjs). `WITH_BROWSER=1 bash verify.sh` also opens it offline in Chrome, steps through all eight functions and compares each answer shown with texts.json. That needs Node with Playwright on `NODE_PATH`. To repeat the text check: `python3 recover.py ../inkling_warp_v12/generation/functions-run <Inkling's tokenizer.json> texts.json`.
