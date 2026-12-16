# One stored state reproduced four different next-token distributions

**The 13,876-byte output correction solved 15/16 functions and kept 15/15 original facts. Selecting it after the model processed the prompt reproduced every score bit of a run that used it from the beginning.** This CPU check covered three fixed prompts together and a second comparison after one forced continuation per prompt.

[Table](TAPE-TABLE.md) · [Procedure](TAPE.md) · [Full hashes](receipts/tape02.jsonl) · [Simplest program](receipts/tape02_now.bin) · [Its grades](receipts/tape02_now.score.json)

## What can be shared

The four programs were the unchanged model and three small external output corrections. All act after every write to the saved history. At each of two positions, four independent starts produced the same history and the same unmodified final vectors. The four possible next-token score tensors differed. Rebinding each program to each of the saved states reproduced the corresponding from-start scores exactly. The second position used the unchanged model's next token for all four runs.

The cache was 112,952,032 bytes across three prompts. The additional saved vectors cost 27,648 bytes in all, **9,216 bytes per conversation**. Each new distribution still needs the final vocabulary projection. The simplest program needs only the current vector. The code for this comparison also gathered recent expert outputs for the two longer methods. A conventional output-only adapter can use the same property.

Equality applies to the same observed tokens. A user who already received a different answer has a different history. This check neither rewrites those tokens nor measures a live Reploid switch. Cache eligibility still depends on the same owner, model, earlier interventions and history. No change to Reploid or Doppler is needed for this CPU result.

## Which program to keep

Adding the current expert mixture did not change the success set. Both short programs failed **star** on 55 of 324 examples. The longer program used two earlier mixtures as well. It had the lowest validation loss but failed the grammar for star and scale and lost keep-10 and keep-11. Drop the longer method. Keep the simplest as a candidate for a stability check. No improvement over the four demonstrations was possible on these known questions.

The shared capture took 90.12 seconds and 29,534,472 bytes. Fitting the shortest correction then took 25.95 seconds. The CPU run took 718.5 seconds and peaked at 21.62 GiB, excluding the [initial aborted capture](TAPE.md#capture-correction-before-training). That attempt stopped before any update. The corrected run retained the projection check. All model and probe digests returned exactly after removal. The test did not use a reserve, change checkpoint bytes or establish a serving advantage.

Run python3 -B tape_report.py tape02 to check the recorded table. The events contain the shared digests after the live cross-checks. Recomputing the distributions requires the pinned model and worker.
