# A function declaration beats turning on the specialist at the reply

**Supplying the declaration and letting unmodified Inkling complete the function solved 14/16. Turning the specialist on at the last prompt token and keeping it on solved 3/16.** The full-prompt specialist and four examples both solved all 16. These are the same development requests.

[Every activation interval](ONSET-TABLE.md) · [Decision rule](ONSET.md) · [Events](receipts/onset01.jsonl) · [Full control](VISITS-RESULT.md)

## What the paired histories show

All 16 outputs began with the same fn token in each of three conditions. Giving the base model just that token led to no correct programs. Giving it the declaration, 133 supplied tokens across the 16 cases, led to fourteen. Both used the same unmodified prompt states. The declaration comes from parsing the ordinary request and contains no part of the answer logic.

The third condition ran the specialist on the whole prompt, then disabled it immediately. Its stored history and chosen first token let the base model finish three programs correctly. Since its first token matched the literal condition, some information useful to the later unmodified calls survived in the edited history. This alone was insufficient for most answers.

The two delayed conditions shared the same edited final marker, logit vectors and complete prompt state. Every valid KV row before the marker and every surviving earlier convolution row matched the ordinary run. Half the requests now began with fn. Turning the program off immediately gave zero native successes. Continuing with it got three, or eight with translation. Retaining that prefix is numerically possible. It failed the quality requirement on this task. Neither comparison measures a full live chat.

## Where the ordinary control failed

The [declaration results](receipts/onset01_header.score.json) include two distinct misses.

* **cliff** gave the correct clamping logic with two unbraced return statements. After inspecting this output I added a [formatting diagnostic](onset_braces.py). It wraps all single-line conditional returns meeting the same rule. Only cliff changed. It then passed all 324 inputs.
* **star** returned the larger of nine and a squared sum. The request requires the smaller. It passed just 22 of 324. The [three constant-gain edits](AMPLITUDE-RESULT.md) also missed this function, with the same grid count. The scheduled full intervention passed every input.

The [formatted control](BRACES-TABLE.md) therefore reached 15/16 after generation. It was devised after inspecting the misses. Its generated score remains 14, below the predeclared 15. No formatted bytes were fed back to the model.

## Cost and limits

The CPU run took 838.27 seconds including checks and model setup. The complete stored prompt used 1,048 distinct nodes over two groups. The late treatment corrected 684 input positions including the markers. All 15 protected facts survived in every arm, and every removal restored the whole-model and factual logit digests. The facts test the first output only. No latency advantage, fresh test, deployment or rung change.

Check ONSET-RESULT.sha256. Use python3 -B onset_report.py onset01 and python3 -B onset_braces.py for the public tables. To reproduce the separate formatting diagnostic privately, supply the original header.predictions path and open ST14 data directory as two arguments to the latter script. Its frozen inputs are the original header grade and three files hashed there. The output must match [the formatting receipt](receipts/onset01_braces.json).
