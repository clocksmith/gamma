# Public teachers on two multi-token workloads

Only [Hemlock](https://huggingface.co/hemlang/Hemlock-Inkling2-Mini-LoRA) qualified for the next development screen. It produced 16 of 16 correct native functions. Unedited Inkling produced zero. But a restricted external translator recovered 15 of the same 16 functions from Inkling's original output. That check was added after inspecting the first eight outputs. The principal change here was the programming language used to express the answer.

[NetConfig](https://huggingface.co/aag1091/netconfig-yang-inkling-2-mini) matched all 15 typed development records. The base matched none. It also lost two previously correct factual probes, exceeding the one-loss limit. This test compared inert records by structural equality. Public records can overlap with material seen in training. No operational configuration was deployed.

These results concern the complete public adapters. Their active factors occupied 4,181,139,456 and 1,484,464,128 bytes respectively. We kept the expert and head updates. One six-thread CPU process served all arms from the same checkpoint. The startup digest over all 822 tensors and the full factual logit digest recurred after removing each adapter. The final event failed to print after the closing record was written. [Replay](REPLAY.doc.jsonl) documents that exit, the logger repair and independent verification.

The [rules](PLAN.doc.jsonl), [results](TABLES.doc.jsonl), [decisions](language-qualification.json) and [full event stream up to the logging failure](language-feedback.jsonl) cover development only. [The next screen](../generation/PLAN.doc.jsonl) tests fitted edits on new requests and compares them with the external translator and ordinary prompting.
