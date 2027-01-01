# Turns in the output weights recover the whole classifier and their own starting state

The selected **Triple** program routed **990 of 1,024** known requests. It needed 18,496 bytes for installation and no separate numerical payload to remain installed. A four-bit LoRA in 17,944 bytes got 873. The much larger trained FP32 rank-64 LoRA got 981. An external classifier in 18,496 bytes got **996**. All comparisons used the same Inkling 2 Mini features. Only the seven new classifiers and the native switch experiments were rerun here. The other results are aligned, archived predictions from the same source. This is development evidence.

[All 34 methods and costs](TABLES.doc.jsonl) · [Test specified before execution](PLAN.doc.jsonl) · [First failure](first-exit.txt) · [Repeat check](agreement.json) · [Reproduce](REPLAY.doc.jsonl)

## What training changed

Each program maps 64 existing BF16 vocabulary rows to ordinary BF16 weights. It selects the winning row for each request. One command uses a power of i to choose a magnitude and sign placement for each pair. Triple uses rotations and signs across eight coordinates at the same one-bit rate. Both use the same amount of space for preserving the old words. The initial fit corrects for correlations between hidden features. It then optimizes the actual discrete program twice using the gradient of the squared training response and the exact cost of replacing each candidate block. This trains the output weights with the rest of the model fixed. It does not change the information reaching the readout.

Triple won selection by one request, 247 against 246. The pair rotations did better on the later development rows, 993 against 990. Keep Triple for the [separately specified source](../phase_transfer/PLAN.doc.jsonl). Replacing its tiny stored coordinates by numerical zeros changed no choices here. An external table using the full decoded weights reproduced every logit. Axes, the highest-scoring equal-budget method, also ran faster on cached features. Complex arithmetic need not be present in the runtime. These results cannot separate the algorithm from an equivalent permutation.

## What was restored

After installation the inverse recovered every old BF16 word and the exact serialized classifier through the active weights. It used the public decoder and row binding. Integrity hashes verified the results. The driver could discard the installation packet. A separately implemented inverse checked every deployed native program. The model repeated the selected scores through all 48 steps. Each of 100 changes checked the destination, with ten installs and ten reversals per native family. All 16 unrestricted first-token winners were preserved, including the one starting mistake. The first run took 15.77 ms median and 17.43 ms maximum for these one-way changes. Costs include reading the program on installation. They exclude the model and activation cache. The [earlier Q16 projection clock](../../inkling_warp_v9/switch/README.md) measured a different algorithm.

## Why we ran twice

The first driver printed the name of the last control on its final event. The original judge rejected it. [The investigation](LOGGER.doc.jsonl) identified one logging assignment. We retained the complete failure and repeated from initialization with the [single logging change](repeat.sh). The original scorer passed on the second attempt. The seven binaries, 7,168 choices, recorded scores and all weight and recovery hashes matched. This repeat costs a second session and gives no fresh observations about the method's accuracy.

The local agreement script initially resolved the sibling benchmark paths inside the current directory and stopped before reading the comparison. Resolving the directory first fixed that path. The tests and exclusions in the script are unchanged. The repeated deployment took 1,631.31 seconds. All 93 events agree after the specified clock and memory exceptions, per-run integrity checks and final logger correction.
