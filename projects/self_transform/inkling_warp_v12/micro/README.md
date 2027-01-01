# At 492 bytes none of the fits selected the language

The within-group turn, harmonic lifts and shift changed **14,141,066 FP32 words**. The inverse restored every one. It solved **0/8** complete Hemlock requests. Each of the 12 other independent fits, including the three compressed LoRAs, also scored zero. So did all three removals with the other parameters held fixed. The [comparison](PLAN.doc.jsonl) failed. All arms terminated, preserved the 15 previously correct factual decisions and produced answers from which the restricted translator recovered all eight functions. The translator worked on base too.

The first visible error on each request was already in [the opening token](ENTRY.doc.jsonl). The combined program began five answers with `def` and three with a parenthesis. The grammar requires `fn`. Seven complete sequences were identical to base. Every sequence matched the independently fitted block LoRA and both component removals. The combined fit predicted 247 of 280 training tokens under teacher forcing, which provides correct earlier tokens. Those hits do not establish free generation. The [4,092-byte program, two-bit LoRA and full public adapter](../generation/TABLES.doc.jsonl) each gave eight native answers on these same development cases. The two sizes have different parameterizations. Their comparison does not isolate the effect of storage alone.

The first-token measurement is a post hoc localization. It cannot tell whether **forcing** the opening token would fix the rest of a response. The unaltered scores are final. This test rules out a benefit for the tested versions of broad coefficient sharing at this budget. It cannot establish that all 492-byte representations fail.

## Accounting and verification

The [table](TABLES.doc.jsonl) separates fitting, exact outputs, factual probes, coverage, serving and closing checks. The 13 methods used the same eight training records and 24 updates, with an initial common gradient charged to each fit. Training used the full recurrent loop. Every final packet was fixed before free generation began. See the [ordered log](micro-log.jsonl) and [reader verdict](micro-judgment.json). These are known test cases for development. No fresh split was opened.

Each program takes 492 bytes including header and hash. The combined program used 22,344 temporary expanded bytes. The unmerged alternatives required 64,512 bytes in FP32 factors while active. Decoder, transient working space, model, host runtime, verification, training state and the common sine table are additional. The paired scalar implementation took 115.8 ms to install and 121.3 ms to clear in this run including checks. These are single observations. They provide no evidence of fast switching on a physical GPU. Every install and training step followed the same rule for omitting off-grid pairs. The [expanded-domain arithmetic](../residues/README.md) is a separate experiment.

Run `bash verify.sh` for the saved evidence or `WITH_TENSORS=1 bash verify.sh` to repeat the decoder and gradient tests. Start a model replay in a new [generation working directory](../generation/REPLAY.doc.jsonl) with the same six CPU threads, pinned weights, trained generation reference and no assessment records. Set STUDY to the directory containing inkling_warp_v12. Recompute the [stage lock](lock.sh) in this source directory and compare it to LOCK.sha256 before staging.

~~~sh
bash "$STUDY/inkling_warp_v12/micro/stage.sh"
bash micro/start.sh --fit
python3 -B "$STUDY/inkling_warp_v12/micro/entry_tokens.py" micro-run functions-run "$MODEL/tokenizer.json"
~~~

The full generation tokens remain on the inference host. The saved first-token summary is checked against each committed sequence digest, but verifying that a specific opening belongs to that digest requires access to the sequence or a replay. Generated text is parsed into bounded expressions, never run as host code.
