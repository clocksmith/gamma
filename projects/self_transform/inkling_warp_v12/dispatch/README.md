# Two instructions still permit an inexpensive external solution

A word and character classifier composed both requests correctly on **108/128 jobs**. The [veto](PLAN.doc.jsonl) was 64. A [follow-up](COMPACT.doc.jsonl) replaced that model with a 9,054-byte dictionary. It composed **107/128**. No new LoRA or internal edit was fitted. The 192 reserved jobs remain unscored.

| Outside procedure | First desk | Second desk | Both correct | Serialized data or array sizes |
|---|---:|---:|---:|---:|
| TF-IDF ridge | 115/128 | 120/128 | 108/128 | 2,181,551 B |
| Word counts | 115/128 | 119/128 | 107/128 | 9,054 B |

These are development jobs from 32 different CLINC150 intents outside the earlier panels. Every job used two different utterances. No pair of intents in either direction appears in both development and training. Each program emitted a code, a line break, a second code and termination. Decomposing the input at the marked boundary made such an answer inexpensive. Neither the number of intents nor the length of the generated output protected the task.

[Implementation and dataset attribution](PLAN.doc.jsonl) · [Stored predictions](lexical.json) · [Compact predictions](words.json) · [Second scorer](verify_desks.py)

Ridge counts both ordered feature name lists in UTF-8 JSON, IDF values, coefficients and bias, excluding library code. Its dense fitting design took 32,833,536 bytes. The word dictionary counts the complete file. Both need the shared algorithm and runtime in addition to these charges. Neither used Inkling. Single Mac runs, including preparation and inference clocks, are in the JSON records. No repeated speed comparison was attempted.

Run `bash verify.sh` here to rescore all output codes and check the compact packet. Supply the upstream training JSON from [the pinned source](../../inkling_warp_v11/bithead/SOURCE.doc.jsonl) as an argument to rebuild its counts and replay each prediction independently. For full reproduction set TRAIN to that file and TOKENIZER to the pinned Inkling tokenizer. Use an empty temporary directory for writes. In a clean environment with NumPy, SciPy, scikit-learn (recorded version in lexical.json) and tokenizers, use the following commands from this directory.

~~~sh
python3 -B two_desks.py "$TRAIN" "$TOKENIZER" | cmp - desk-layout.json
python3 -B outside_desks.py "$TRAIN" desk-layout.json > "$OUT/lexical.json"
python3 -B word_desks.py "$TRAIN" desk-layout.json "$OUT/words.bin" > "$OUT/words.json"
cmp words.bin "$OUT/words.bin"
~~~

Only timings are expected to vary on the same setup. The published public index links to training rows and labels. Reserve metadata consist of the count and a digest. No inference was run on those cases.
