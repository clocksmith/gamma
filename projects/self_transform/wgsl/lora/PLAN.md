North-star link: [G4, replace one specialist](../../GOALS.md#replace-one-specialist) starts from a LoRA that fixes real mistakes. A win gives us one on a task where examples do not already solve everything.
Headroom check: without a thought Inkling repairs [6 of 24](../RESULT.md#without-a-thought) tasks, 10 with notes. Thinking repairs 15 for about 1,071 extra tokens a request.

# Train a LoRA to repair WGSL without thinking

[train.py](train.py) fits an ordinary rank-8 LoRA to all 72 query, key and value matrices of stock Inkling 2 Mini. It sees the exact no-thought prompt and learns the correct helper.

- **Data.** [299 broken versions of 90 helpers](../repairs/fit.jsonl). Ten helpers, 33 versions, are held out of training by a hash of their names. The other 266 are used once, two per update, 133 updates.
- **Settings.** FP32, scale 1, Adam at 0.001 with a ten-step warm-up and cosine decay, gradient norm clipped to 1, seed 2026. One run, no search.
- **Choice of checkpoint.** Save every 33 updates and at the end. The lowest loss on the 33 held-out versions wins. The 24 tasks play no part in the choice.
- **Score.** [serve.py](serve.py) adds the chosen LoRA to the weights and runs the frozen no-thought worker on the 24 [tasks](../tasks.mjs), with and without the notes. Outputs are hashed and committed before grading.

**The LoRA becomes the source specialist** if it solves at least 14 of 24 without notes and keeps at least 14 of the 15 factual answers. That is four above the notes and within one of thinking. Report repairs and losses against the no-thought arm, adapter size, fitting time and serving time either way.

**What this cannot show.** The session that wrote the repair examples also wrote the 24 tasks and had seen Inkling's mistakes on them. This is a development score. If the LoRA passes, a separate author writes fresh tasks before any claim, and only then do we fit functions to replace it.

**Change before any training.** The first version would have crashed at its first checkpoint: it passed `sha` twice. The adapter hash is now `adapter`. [test_train.py](test_train.py) runs the whole loop on a tiny stand-in model. Data, settings and the acceptance rule did not change.
