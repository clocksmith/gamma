# Fitted on twenty teaching jobs

**Inkling and Qwen each got 112 of the 144 routing examples right. Switching to Qwen on all of them would repair 18 mistakes and spoil 18 correct answers.** The first eight jobs (96 other decisions) fitted the local calibration, three binary projections and two block shifts. The next 12 supplied 36 disagreements for adoption training and 144 complete outcomes for consultation training.

These are **in-sample** results, recorded before running on the other 20 jobs. Each strategy could select three of 12 requests per round. The selection never reads the reply first. The counts below compare the final outcome with answering locally.

| Method | Calls | Repairs | Losses | Correct /144 |
| --- | ---: | ---: | ---: | ---: |
| Plain local | 0 | 0 | 0 | 112 |
| A, always accept | 36 | 6 | 7 | 111 |
| A, learned adoption | 36 | 2 | 0 | 114 |
| F0, learned adoption | 36 | 4 | 1 | 115 |
| FC, always accept | 36 | 8 | 2 | 118 |
| FC, learned adoption | 36 | 8 | 1 | 119 |

The calibrated local rival scored 109. In hindsight, 130 was possible under this batch cap. The feasible FC rule gained seven over local and four over F0 on its own training data. Omitting any job kept the latter lead positive. Generalization remains open. [All arms and paired counts](evidence/teaching.json) · [Fitted parameters](evidence/model.json) · [Projection digests](evidence/lenses.json)

## Cost before evaluation

The [complete teaching run](evidence/teach-costs.json) took 1,863.43 seconds on a six-thread CPU. It includes verification, setup, the two models, all branches, feedback collection from the helper on **all 240 items** and the readout fits. The original local rendering and computation took 780.10 seconds. Helper calls took 135.64 seconds for 16,790 input tokens and 70,815 prompt bytes over a private socket. Running two extra Coda branches on all 240 prompts took 524.35 seconds. The shifted branches took 316.70 seconds on the last 144. Fitting C and E, including their input preparation, took 48.55 ms. Fitting the routing and adoption rules on the scoring host cost a further 69.26 ms including process startup and I/O. Case authoring and independent judgment are [separate costs](PRACTICE.md).

On the 144 routing items alone the original local path took 471.84 seconds. FC's three affine projections added 19.85 ms in total. Its 36 selected calls accounted for 21.15 seconds of helper time and 10,800 bytes of context. A's 36 calls accounted for 20.56 seconds and 10,722 bytes. These sums of separately observed components omit combined serving overhead. They are not simultaneous service measurements.

The [independent QR fit](crosscheck.mjs) reproduced all 79 calibration, selection and adoption coefficients within 0.000000000001. The three parity checks passed. With the [locked hashes](FITTED.sha256), run `python3 -B verify.py teach` in this directory. Use the [unchanged test criterion](PLAN.md#decision-and-accounting).
