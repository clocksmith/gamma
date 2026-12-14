# Replaying the public teacher screen

**bash verify.sh** checks the commits, inputs, counters, predicate outcomes and the final table. Set **WITH_TENSORS=1** for the independent FP64 checks on simulated routed inputs. The six built-in tests include negative cases. The executable acceptance semantics are in [semantics.py](semantics.py). Text from the deployed model is never sent to an external compiler or environment. Only numerical answers, hashes, arithmetic grammar trees and structured equality flags are shipped. The arithmetic fragment is deliberately narrower than the [Hemlock functions](https://github.com/hemlang/hemlock/blob/main/docs/language-guide/functions.md) and [control-flow](https://github.com/hemlang/hemlock/blob/main/docs/language-guide/control-flow.md) grammars. It has a signed 32-bit arithmetic bound, two inputs and no loops, side effects or calls. The post hoc [translation diagnostic](TRANSLATE.md) does not determine admission.

A receipt alone cannot validate parsing of withheld strings, the origin of an answer or agreement with another runtime. A numerical rerun recalculates those steps. Use the pinned [single CPU setup](../service/REPLAY.md), with STUDY, MODEL and BANK from that test, in a clean, private scratch directory. Provision the two authorized Hub adapters listed in [languages.json](languages.json) under the exact filenames in provision12.py. The named roots have separate model cards and terms. The release pins and SHA-256 values are mandatory. No repository source or pickle is imported. The optional data provisioner requires the user's prior authorization to fetch the public weights. The runtime expects those files in the folder shown below. Download the public development input from the [pinned commit](https://github.com/aag1091-alt/netconfig-slm/blob/1c50e1b57280392c93f0bfb3469ffedc2f725072/yang-learn/corpus/dev.jsonl) and set YANG to its absolute path. Do not use any live configuration or operational credentials.

~~~sh
umask 077
d="$STUDY/inkling_warp_v12"
bash "$d/service/stage.sh"
bash "$d/languages/stage.sh"
cp "$d"/languages/{translate.py,assess.py,semantics.py,judge_languages.py,language_tables.py} .
export LANG_FILES="$HOME/deco-scratch/iw12-language/tensors"
python3 -B "$d/languages/replay.py" --rerun > lang.log 2>&1
python3 -B assess.py --score languages-run "$MODEL/tokenizer.json" yang-development.jsonl
python3 -B translate.py --score languages-run "$MODEL/tokenizer.json"
python3 -B judge_languages.py languages-run . >language-qualification.json
python3 -B language_tables.py language-qualification.json
~~~

The first two scoring commands read only the local token files, emit short aggregate counts and write per-case digests and decisions. Keep the files ending in .private out of the public bundle. To audit exact replication, compare each prefix digest, output ID digest, gate and post-detachment digest with the published summary. A change of numerical backend may change the continuations. Compare timings only on the same hardware. The public development rows can have been seen during adapter training or pretraining. They are not blind evidence. Only the 16 arithmetic prompts were authored for this diagnostic.

The original run wrote [exit.json](languages-run/exit.json) and then [exited 1](exit-error.txt) when serializing a duplicate peak-memory field in its last log line. We retain its exact launch code, log and locks. The rerun wrapper changes only that event logger in the scratch directory, binds the new file hash, runs the original launch checks and restores both scratch files when the process returns. The receipt test exercises the corrected logger on the real exit record. We did not rerun the full model to obtain a zero exit status.
