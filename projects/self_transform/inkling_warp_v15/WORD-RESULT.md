# Reversing one pass did not beat shuffled reading

**Five complete sentences versus six for a shuffled pass** rules out the predeclared eight-sentence advantage on the 80-document development panel. Forward reading got two. The flipped pass rescued four forward errors and broke one forward success. The shuffled pass beat it on three and lost on two. Even an oracle choosing a whole answer from any of the nine readers would get only 16 of 80. A better selector alone cannot fix the other 64.

[The table](WORDS-TABLE.md) includes every method, both gates and measured costs. Whole sentences were the primary endpoint. The two-read control led on individual words with 987 of 1,182, compared to 957 for mirror and 952 for forward. All nine validation choices used the third pass. All got zero or one perfect sentence out of 64 during selection. Thus the exact criterion was sparse. The test cannot establish whether the limiting factor was the readout, the frozen network, the amount of supervision, or an interaction.

## What this settles

The switched pathways carried different signals. Forward, mirror, shuffled and second-pass bidirectional reading shared the same first-pass feature hash. The four hashes diverged after the switch. Every encoder left the full model and factual logit hashes unchanged after return. Exposing later words does change computation, but these results give no reason to favor reversing words during one pass. Stop this route. No confirmatory evaluation or reserve access.

The [rule and classifier](WORDS.md) were frozen at 51dfe4317. The 400 fit, selection and development sentences produced 5,996 word states at each of four readout sites per stream. All seven feature files together occupied 1,547,255,808 bytes on Jupiter, with peak reported process RSS of 21,040,660 KiB. The two other readers reused those files. Encoding took 2,528.43 s total. These are study costs. Parts overlapped the GPU study, so the clocks do not establish relative throughput. The distinct classifier files include all coefficients, scales, biases and selection metadata. The model and the code implementing each graph are shared dependencies.

## Replay

From this directory check the printed results without any private inputs.

~~~sh
shasum -a 256 -c --quiet WORDS.sha256 WORD-RESULT.sha256
python3 -B words_report.py | cmp - WORDS-TABLE.md
~~~

This checks the feature ledger, selection, packet hashes, original scorer and paired decisions. The raw inputs and seed remain private under the [independent author's split protocol](words/REPRODUCE.md). Public receipts suffice for recounting and auditing the recorded scores. Exact rescoring requires the corresponding development inputs and labels. Data source is the [Universal Dependencies English Web Treebank](https://github.com/UniversalDependencies/UD_English-EWT).

For a provisioned replay, use [the pinned CPU environment](../inkling_warp_v14/REPLAY.md) and the five files named in flow.py and tag.py in a sibling words directory. On the worker verify the public source and data manifests and allow only train and validation keys. Keep the grader on Mars. Use new directories per run.

~~~sh
set -e
umask 077
source ../inkling_warp_v14/cpu.sh
mkdir ../reader ../classifier
nice -n 10 "$PYTHON_BIN" -Bu flow.py ../reader forward mirror shuffle open allopen echo backward > ../reader/events.jsonl
nice -n 10 "$PYTHON_BIN" -Bu tag.py ../reader ../classifier forward mirror shuffle open allopen echo backward lookahead twoway > ../classifier/events.jsonl
~~~

Once the worker has pinned the outputs, run `python3 -B score_words.py ../words/dev-prompts.json ../words/dev-keys.json FILE.predictions` on the grader for each arm. Compare all independent decisions and hashes. The reserve is unnecessary.
