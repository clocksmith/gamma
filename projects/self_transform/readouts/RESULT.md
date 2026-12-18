# Tuned readouts tied simple routing

**The primary learned policy and ordinary confidence routing both got 167 of 240 unfamiliar requests right with 60 consultations.** They gave different final answers 40 times. Each was right on 20 of those differences. The [registered test](PLAN.md#decision-and-accounting) failed. Self-Transform remains at Rung 2.

The strongest secondary result came from using Inkling's own final six layers, the Coda, to interpret the earlier passes. Its learned policy scored 172. The extra computation took 519 seconds. Qwen alone scored 178 and used less measured CPU wall time on this setup, at the cost of sharing every request. Keep simple confidence routing as the comparison for a restricted call budget. No new policy earns adoption.

[Inspect individual requests](view/README.md) · [Paired scores](evidence/report.json) · [Costs](evidence/test-costs.json) · [Replay](REPLAY.md)

## What changed

One author created 40 fictional jobs with 12 binary decisions each. An independent judge agreed on all 480 labels. The [teaching split](TEACHING.md) used eight jobs for the readouts and local calibration, then 12 for deciding when to consult Qwen and when to accept its answers. All methods faced 20 different jobs at evaluation. Each of 12 rounds contained one item per job. Each method selected five before receiving any reply.

Plain Inkling got 162 right. Calibration gave 163. Qwen could repair 42 of Inkling's 78 errors and would spoil 26 correct answers if always used. Both missed 36. Even with hindsight, the five-call cap would lose one available repair, putting the ceiling at 203. This ceiling is not a policy.

| Signal used to request help | Local errors found /78 | Fixes offered | Losses risked | Always accept /240 | Fixes accepted | Spoiled | Learned adoption /240 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A · Final confidence | 32 | 18 | 13 | **167** | 3 | 2 | 163 |
| B · Raw disagreement | 11 | 6 | 1 | 167 | 6 | 1 | 167 |
| C · Tuned disagreement | 13 | 4 | 8 | 158 | 1 | 3 | 160 |
| D · Coda disagreement | 13 | 6 | 3 | 165 | 5 | 3 | 164 |
| E · Shifted Coda disagreement | 7 | 4 | 4 | 162 | 3 | 2 | 163 |
| F0 · Learned from final output | 9 | 5 | 1 | 166 | 5 | 1 | 166 |
| FB · Learned with raw passes | 13 | 8 | 5 | 165 | 7 | 3 | 166 |
| FC · Learned with tuned passes | 23 | 13 | 7 | 168 | 11 | 6 | **167** |
| FD · Learned with Coda | 25 | 13 | 3 | 172 | 11 | 1 | 172 |
| FE · Learned with shifted Coda | 20 | 10 | 3 | 169 | 9 | 1 | 170 |

The primary FC rule needed at least four more correct answers than every registered rival and a positive lead after removing any one job. It gained five over plain Inkling, four over calibrated local, four over A with learned adoption, **zero** over A with automatic adoption, and **one** over F0. The latter two differences both ranged from -2 to +3 after removing one job. On its own training data FC had led F0 by four.

### Detecting an error, asking for help and accepting a reply

- **Detection.** A found 32 errors, warned on 28 correct answers and missed 46 errors. Every other method caught fewer. Raw disagreement found 11. Randomly choosing five per round would find 19.5 in expectation.
- **Consultation.** A and FC selected only 11 of the same requests. On the 49 unique to each policy, each gained five correct answers net. On their shared calls both broke even. FC found fewer possible repairs than A, but also put fewer right answers at risk.
- **Adoption.** On A's identical 60 replies, accepting every answer scored 167. The five gates using final, raw, tuned, Coda and shifted Coda features got 163, 164, 160, 162 and 162. A's own gate prevented 11 losses but threw away 15 repairs. On FD's own list, its gate prevented two losses and discarded two repairs. The higher FD score was already present before gating.
- **Cost awareness.** Dropping requests with nonpositive predicted gains saved **zero** calls for every learned method. Every selected score was positive. There is no evidence here that these policies reduce reliance on assistance over time.

The [exact random baseline](evidence/diagnostics.json) averages 10.5 repairs and 6.5 losses under automatic adoption. The central 95 percent of random net changes on these particular items runs from -3 to +11. The best observed +10 fits inside that range. This is descriptive, with no confidence interval for new jobs and no adjustment for choosing among secondary results.

### How much depended on Inkling's Yes or No?

On the 127 local No answers, Qwen offered 22 repairs and risked eight losses. On the 113 Yes answers it offered 20 repairs and risked 18 losses. Inkling's error rates were similar (41/127 and 37/113). How much a call could help depended on which way Inkling answered.

After scoring, we [counted all possible random selections](polarity.py) that keep each method's exact number of Yes and No referrals in each round. This isolates selection before adoption. The table assumes every reply is accepted. The range contains the 2.5th and 97.5th percentiles of net gains under that random selection rule.

| Method | Calls on No / Yes | Errors found / random mean | Net gain / random mean | Random range |
| --- | ---: | ---: | ---: | ---: |
| A | 22 / 38 | 32 / 20.66 | +5 / +3.64 | -3 to +10 |
| B | 60 / 0 | 11 / 19.30 | +5 / +6.82 | +2 to +12 |
| C | 0 / 60 | 13 / 19.96 | -4 / +1.26 | -5 to +7 |
| D | 60 / 0 | 13 / 19.30 | +3 / +6.82 | +2 to +12 |
| E | 28 / 32 | 7 / 20.18 | 0 / +4.17 | -3 to +11 |
| F0 | 60 / 0 | 9 / 19.30 | +4 / +6.82 | +2 to +12 |
| FB | 50 / 10 | 13 / 18.87 | +3 / +5.25 | -1 to +11 |
| FC | 51 / 9 | 23 / 19.76 | +6 / +6.19 | 0 to +12 |
| FD | 53 / 7 | 25 / 20.00 | +10 / +6.82 | +1 to +13 |
| FE | 59 / 1 | 20 / 19.04 | +7 / +6.50 | +1 to +12 |

Only A caught more errors than the upper end of its [matched random range](evidence/polarity.json). **All ten net gains fell inside their respective ranges.** Even the Coda learner spent 53 of 60 calls on No. This exploratory comparison on fixed outcomes cannot establish how the policies would perform on new jobs. A fresh test should vary which answer means success and track both switch directions.

## Where the intermediate information became readable

After pass two, the shifted Coda reproduced the final decision on 181 items compared with 123 using the raw output head. Its disagreement still found only seven errors. The fitted affine projections were much cheaper. Predicting what Inkling will say and predicting whether a second model will help gave different answers.

| Reader | Same as final, passes 1 / 2 / 3 | Correct, passes 1 / 2 / 3 | Mean absolute error in Yes minus No gap |
| --- | ---: | ---: | ---: |
| Raw | 113 / 123 / 208 | 117 / 125 / 166 | 4.52 / 3.52 / 2.37 |
| Tuned | 127 / 150 / 236 | 123 / 138 / 162 | 3.24 / 2.74 / 0.61 |
| Coda | 113 / 135 / 240 | 117 / 137 / 162 | 3.56 / 3.25 / 0 |
| Shifted Coda | 143 / 181 / 240 | 115 / 147 / 162 | 3.14 / 2.61 / 0 |

Both Coda methods use the actual final answer for pass three. The earlier branches run all six layers on all positions. The shifted version adds a training-set mean offset to each of two block sums. It can change answer content. This experiment cannot isolate a pass counter. The fitted projections target a binary score, not the full vocabulary.

### Was the expected benefit reliable?

Each learned rule predicts the gain from taking a reply unconditionally, before consulting. The target is +1 for a repair, -1 for a loss and zero otherwise. Both models got 112 of the 144 training requests right, so the training average was zero. On the new jobs **predicting zero on every request had less squared error than any learned predictor**. A router can identify some good calls without estimating their value reliably.

| Forecast | Predicted / actual net on 60 selections | Predicted / actual net on 180 skipped | Mean squared error on all 240 |
| --- | ---: | ---: | ---: |
| Zero everywhere | | | **0.2833** |
| F0 | +3.86 / +4 | -4.36 / +12 | 0.2891 |
| FB | +7.24 / +3 | -7.52 / +13 | 0.2982 |
| FC | +8.07 / +6 | -8.54 / +10 | 0.3051 |
| FD | +6.90 / +10 | -9.53 / +6 | 0.3000 |
| FE | +6.27 / +7 | -7.24 / +9 | 0.2975 |

[Forecast sums and errors](evidence/forecast.json) use all 240 replies. The skipped groups differ across policies. No skipped answer influenced an action.

## What the computation cost

The [CPU ledger](evidence/test-costs.json) below adds timed components recorded in separate processes. Each selective policy pays for 240 local requests and 60 calls, even when a gate rejects the reply. Local time includes prompt construction. The branch column includes measurements on **every** evaluation request. Actual elapsed times for the complete study include much more work.

| Path | Extra reading s | Helper calls | Context sent, tokens / bytes | Helper s | Component sum s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Local only | 0 | 0 | 0 / 0 | 0 | 772.97 |
| Qwen only | 0 | 240 | 16,854 / 70,346 | 135.34 | 135.34 |
| A | 0 | 60 | 4,197 / 17,649 | 33.70 | 806.67 |
| B | 0.015 | 60 | 4,112 / 17,386 | 33.26 | 806.25 |
| C | 0.033 | 60 | 4,347 / 17,627 | 34.62 | 807.63 |
| D | 519.13 | 60 | 4,214 / 17,316 | 33.84 | 1,325.94 |
| E | 519.00 | 60 | 4,298 / 17,544 | 34.30 | 1,326.27 |
| F0 | 0 | 60 | 4,142 / 17,397 | 33.42 | 806.39 |
| FB | 0.015 | 60 | 4,205 / 17,592 | 33.85 | 806.83 |
| FC | 0.033 | 60 | 4,256 / 17,518 | 33.99 | 807.00 |
| FD | 519.13 | 60 | 4,162 / 17,567 | 33.55 | 1,325.64 |
| FE | 519.00 | 60 | 4,246 / 17,504 | 34.04 | 1,326.01 |

Two extra Coda traversals increased layer applications by 25 percent but added **67.2 percent** to the measured 772.84 seconds of local forward time. The component sums include neither separate startup nor the host-side policy work. Differences below a second across policies using different prompts do not establish a speed advantage.

The training and evaluation workers took 1,863.43 and 2,044.88 seconds respectively, including all 480 local prefills, 480 peer calls, branch measurements, parity checks, loading and verification. The scoring host used a further 69.26 ms to fit, 67.34 ms to select and 73.23 ms to decide across all methods. Initial grading with the separate scorer took 0.114 s. [Case preparation and practice](PRACTICE.md) are separate. The two evaluation processes peaked at 20.94 GB for Inkling and 20.22 GB for Qwen. The early block sums retained up to 3,280,896 bytes per request. The affine and shift arrays contain 55,320 and 36,864 numerical bytes, respectively. All policy coefficients together use 1,293 serialized bytes.

The helper ran on the same CPU through a private Unix socket. No network inference or paid credits were used. No energy or remote latency was measured. The reference Inkling implementation and optimized quantized Qwen runtime differ. This is a comparison of the available systems, not a general speed claim about the models. Each question carried its own rule. No task-specific code, cached examples, LoRA, live user feedback or external service was tested.

The [two-model replay](live/RESULT.md) then ran A, F0 and FC on the same first 60 requests with both models resident. All 180 local answers, 45 actual consultations, adoption decisions and 180 final answers matched the locked records. Total batch times were 204.44, 203.62 and 203.70 seconds respectively. This adds a measured serving check on repeated cases, with no evidence of a speed advantage.

## Reproduce and decide

The [plan](PLAN.md) and [cases](CASES.json) were frozen at `98b872713`. The [fitted coefficients](FITTED.sha256) were locked at `b14367782` before evaluation. The [selections](SELECTED.sha256) were published at `4ce66e445` before test peer inference and the [adoptions](DECIDED.sha256) at `a1a864d96` before opening the evaluation key. Run `python3 -B verify.py test` for the two separate model panels. The [replay guide](REPLAY.md) describes each check. A second implementation recovered all 79 coefficients within 0.000000000001, all 2,400 priorities and selection decisions, 600 learned acceptances or refusals and 300 shared-list decisions.

The prior routing cases remain closed. Freeze any new proposal on different jobs. A useful next comparison would test whether the Coda-based learner's low rate of harmful switches transfers at lower cost. It made 11 repairs, just like FC, while spoiling one correct answer instead of six. The 172 result was secondary. It requires independent confirmation and a full cost comparison before adoption.
