North-star link: Measure how 16 corrections change the next two decisions in each of 20 interleaved jobs, what memory those improvements require and whether each job can be removed safely in a continuing chat.
Headroom check: The best original text control got 17/160 joint decisions, adding a class-normalized control reached 31 and even the best constant choice in hindsight got 45. Planning for eight extra correct requests over 45 gives 53/160 (33.125%), strictly below 100%. Even an as-yet unmeasured 90% rival would leave room (144 + 8 = 152). Check again against stronger controls. If one reaches 152, stop chasing this margin on quality.

# Twenty jobs on one resident assistant

**Test a portable, correction-driven decision layer against the simpler ways to remember feedback.** This is open development. The [standing standard](../INTENT.md) requires separate blinded evaluation and independent physical replay for a promotion. No prior reserve is used. No external actions, user data or deployments.

## What changes on the next request?

Each [job](jobs.json) has two decisions. Use the [fixed 480-request order](ORDER.md). The [independent scorer](score.py) gets predictions for all 480. The last eight requests in each job (160 in all) score without further feedback. In the first 16 rounds reveal feedback only after a committed answer. Use the same original 3,000-token private Reploid thread and one scheduler per process. The user selects the task explicitly. Evaluate advice in temporary branches. Do not append it to the base thread. This does not cover arbitrary generated replies retained in the chat or automatic task discovery.

The author and judge agreed on every initial decision. The judge flagged two ambiguous readings. A third reader without either key changed those two examples in job 04. Both are in the corrections. Use that resolution for every method and flag the ambiguity. The [balance diagnostic](BALANCE.md) documents why a frequency baseline is weak here. Keep a simple application implementation separate from the text index.

## Physical screen

The [worker](stream.mjs) uses the actual pinned scheduler, Doppler WebGPU, the original 48 visits and the same calibrated expert bank on Jupiter. Use one private research copy with no duplication across skills and no calls to the live service. Keep that service up. Track host memory, GPU allocations and provider activity. Max 225 minutes per run, 13 GiB tracked GPU allocations for Inkling as in the earlier tests, 32 GiB headroom left on the host and 12 GiB GTT left. For the cross-model comparison count every resident component and distinguish shared and host allocations before making a resource-matched claim.

1. On six examples from the feedback region test live attachment, correction, interleaving, removal, return to the starting thread and exact repeat on the last two items. Exclude all smoke timing. A fault stops that build. No accuracy tuning on this check.
2. On the full stream read each new item under a common instruction. Ask two binary questions. The second receives the original first decision. Read six vectors at the last position of each question. Use the same model scores for the base and for every readout. Keep corrected answers out of subsequent model history. Charge capture, recording, fitting and validation. Give ordinary base and calibration an additional comparison with observation costs removed when available. Do not claim an isolated speed advantage from a shared run.
3. Give caching a strong implementation. Each task grows one private cache by its true feedback, keeping the item read for the first question. Restore at the unanswered boundary and write the corrected continuation. Record storage for all active roles, common prefix and working copies. The retrieval control prepends up to four matching earlier demonstrations for the requested job. Both see the same cases, full two questions, grammar and prior decisions. Measure the actual costs of serving all 480. Include calibration and post-context readouts on these traces as separate secondary comparisons.
4. Run the larger generic peer with and without the personal examples. Compare ordinary trained and post-context adapters, including a closed-form trained output direction with the same feedback. Distinguish a restricted binary readout from an internal LoRA. A missing, weaker or unmeasured control cannot establish a lead. Score the strongest applicable code, retrieval, cache, adapter and larger model, regardless of whether they win.

## Learning rule and limits

The [portable file](memory.mjs) stores one question's confirmed answers, original score gaps and compressed observation vectors. Compression is independent of all labels. Normalize each state, keep the first and take consecutive differences, apply fixed signed Walsh-Hadamard mixing, truncate and quantize each retained observation to signed bytes. This is a sketch of a recorded response, not a transform of model weights. Solve ridge regression on centered similarities and a correction to the original score at request time. The prior is tanh of the score gap divided by three. Use the same system with no vectors for calibration and with just the normalized terminal state as the simple trained readout. Keep the penalty at two. Never retune it on these outcomes.

| Both files for one job, after 16 corrections | Dimensions per judgment | Serialized bytes |
|---|---:|---:|
| Confidence only | 0 | 544 |
| Small | 448 | 14,880 |
| Medium, primary | 1,920 | 61,984 |
| Terminal control | 2,304 | 74,272 |
| Large | 7,936 | 254,496 |

All five learn on the stream itself. One shared file format binds model, task, field, role and integrity. A checksum is no authority to load a file. Hold approval digests outside the file. Count both files together plus the shared runtime, job definitions, working state, approval table and model dependencies. Retained observations can encode private information. Keep them local.

The primary learning comparison is the middle size against the unmodified answer on the same items. Report each size without using the final answers to choose one. For every variant measure feedback updates, loaded bytes, binding and inference. The extra learning budget is 60 s per job in total over 16 observations, in addition to the cost of answering. Also report all-in time including those 16 answers. Count a slow method instead of silently dropping it. Require one job's two files together to fit its declared tier. A mismatch at any size blocks advancement. Other methods can use different representations. Actual accuracy, storage, preparation, switching and total cost determine the tradeoff.

## Recovery and decision

Require successful settlement of every attempt. Every question must produce the same corrected score when the other is absent. Validate independent file restoration and removal for every job. Repeat the first feedback-free round after the full stream, with exact full score hashes, state digests and decisions. Recheck the original history, two earlier fact choices and their full hashes after learning and after the last request. Rehash the resident bank. Distinguish this limited check from broad retention. The hardware comparison includes setup, cache materialization, feedback, verification, repeat, cancellation when tested and repair. No answer-conditioned restarts or timing exclusions.

Report the 20 per-job changes, first use, early and late feedback, final joint decisions, correct checks, gained and spoiled requests, and observed costs. Only evidence of useful transfer over strong alternatives warrants a fresh evaluation. A development gain of eight joint decisions would be worth investigating, as would a reproducible cost advantage at preserved quality. Inspect the whole frontier, including cases where cheaper ordinary tools dominate. Do not change the outcome of any previous test. Stop a losing implementation and re-examine the regime after two misses. No result on these familiar requests can be called Rung 3.
