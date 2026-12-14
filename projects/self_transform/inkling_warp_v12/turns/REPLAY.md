# Replaying the bounded next-turn comparison

Run **bash verify.sh** to reconstruct verdict.json from the redacted events, cross-check them against the clock log and repeat the scoring tests. The scorer uses standard Python only and reads no model or adapter code. To run the independent generated checks of the convolution and attention cache as well, use **WITH_TENSORS=1 bash verify.sh** with CPU PyTorch. The recorded checks are a sample of incremental logits. Neither the recorded hashes nor the scorer independently establish the underlying text. Repeating generation is necessary to recheck parsing.

For rerunning the full model, prepare the [same six-thread CPU environment](../../inkling_warp_v11/duel/REPLAY.md) and the [public adapter replay inputs](../teachers/REPLAY.md), including DATA, STUDY and MODEL. The common staging script copies the prior data for the manifest checks. No program-completion or repair labels enter the generation experiment. In a separate PUBLIC directory place the original [chat template](https://huggingface.co/thinkingmachines/Inkling-2-Mini/blob/5703cc202c340ac1bfcaa761345d5fd4cfc1d21c/chat_template.jinja) under template.txt and the [evaluation fixture](https://huggingface.co/Chris0105/Inkling-2-Mini-AntiLoop-LoRA/blob/a530cd43104fd80b6759d48cd582a4430c3810ee/evals/eval_tool_loops.py) as antiloop.txt. The numerical run needs Jinja2, the verified tokenizer and network access to the pinned public factor bytes. The extractor uses the literal input records only. No publisher code is imported and no generated action is executed.

In an empty working directory with the four absolute paths exported, run

~~~sh
bash "$STUDY/inkling_warp_v12/turns/stage.sh"
bash turns/start.sh --public-factors
python3 -B audit_turns.py episode . |cmp - verdict.json
~~~

The log records the sizes and resource cost of each batch. An external reproduction can compare digests, results and termination for every history in the two score files. Stored seconds and peak memory may vary. This experiment uses its own bounded-turn policy. It does not reproduce the publisher's reported success rate or score the separate synthetic histories reserved for another study.
