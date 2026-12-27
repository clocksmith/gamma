# Triangle 6C layout decision

**Stop this layout route after the digital screen.** Large-hole optimization took 31.9 times the CPU of one truth-free check. At that cost, exact optimization produced 8 useful reconstructions in 111 cases, while two cheaper trained controls each produced 33. Small-hole optimization took 4.1 times the CPU of one check and produced 33 useful reconstructions in 111 cases. The training analog produced 36, and a faster local predictor produced 32. The learned score ordered useful candidates poorly at both sizes. More search under this patch objective would preserve the objective maximum we already found.

The shared checkout makes this a **development comparison**. It tests whether a useful whole-answer workload creates room for rare reads. The evidence concerns digital reconstruction, with no physical or gate result. [Comparison report](layout_report.json) [Prior comparison](decision.md)

## Frozen comparison

A fitted add-one-smoothed frequencies of the 16 binary 2x2 patch patterns on 456 Python document crops. The objective sums the learned log weights of all 105 overlapping patches. Evaluation used non-space occupancy in 21 JavaScript and 90 Markdown crops, each with one 3x4 and one 5x8 rectangular hole. The scorer found zero exact train/evaluation crop overlaps and eight duplicate training rows. The two masks share each source crop, and different crops share source documents. The counts are descriptive for this split.

The manifest binds the scorer, tests, case source and generated data, controls and their fitted state, thresholds, model source and fitted state, and objective before candidate comparison. All predictors received observations only. Offline scoring defined a useful answer as valid, at least 85% accurate on hidden cells, and at least 75% balanced on hidden classes. Per-case balanced accuracy averages recall over classes present. The table uses pooled class recalls within each size. Exact reconstruction and a predeclared relaxed threshold of 75% accuracy and 70% balanced accuracy were tracked separately.

The development screen required at least 50% useful solves, a ten-percentage-point advantage over every cheap arm, and at least ten cases with both useful and useless candidates. It also required a within-case macro AUC of at least 0.80, highest-score capture of at least 90% when a useful arm was available, a tenfold mean CPU find/check ratio, and agreement with independent exact objective audits. [Frozen controls and scoring](layout_score.py) [Case generator](layout_cases.py)

## Reconstruction and verifier discrimination

Each cell below gives useful count, exact count, hidden accuracy and balanced accuracy, in that order. Each size has 111 cases. Observed-cell validity was 222/222 for every arm.

| Arm | Small | Large |
| --- | --- | --- |
| Blank | 3 / 3 · 35.4% / 50.0% | 0 / 0 · 34.1% / 50.0% |
| Filled | 12 / 12 · 64.6% / 50.0% | 1 / 1 · 65.9% / 50.0% |
| Neighbor | 7 / 3 · 65.8% / 59.0% | 3 / 0 · 65.5% / 60.5% |
| Translation copy | 28 / 12 · 79.7% / 77.7% | 24 / 0 · 73.0% / 70.4% |
| Trained local | 32 / 18 · 81.2% / 78.4% | 33 / 1 · 80.0% / 76.7% |
| Trained local, balanced cutoff | 32 / 18 · 81.2% / 78.4% | 32 / 1 · 80.5% / 76.7% |
| Training analog | 36 / 17 · 81.2% / 77.8% | 33 / 1 · 79.2% / 75.8% |
| Exact learned objective | 33 / 20 · 76.1% / 75.0% | 8 / 3 · 67.9% / 67.7% |

| Family and hole | Cases | Useful exact solver | Useful trained local | Useful training analog |
| --- | ---: | ---: | ---: | ---: |
| JavaScript small | 21 | 6 | 7 | 4 |
| Markdown small | 90 | 27 | 25 | 32 |
| JavaScript large | 21 | 1 | 7 | 7 |
| Markdown large | 90 | 7 | 26 | 26 |

At the relaxed threshold the solver reached 47 small and 16 large cases. Trained local reached 63 small and the training analog reached 63 large. The stricter exact measure favored the solver by two small and two large cases over the strongest cheap exact arm. Exact yield stayed at 20/111 small and 3/111 large.

The direct 2x2 sum agreed with every arm score. Independent full enumeration agreed with the small objective maximum on the first case of each family. An independent row-frontier computation agreed on the first large case of each family. Of the 199 valid nonexact solver outputs, all 199 scored higher than their offline answers under the learned objective. The solver's useful output was unique among the arms on one case, while a cheap arm offered a useful output on 66 cases that the solver missed.

The learned check validates shape and observed cells, then computes one objective score. Among cases with both labels in their actual arm outputs, the macro AUC was 0.719 small and 0.479 large. The highest score recovered 33 of 53 available useful cases small and 8 of 54 large. Adding distinct one-bit and four-bit perturbations raised the AUC to 0.801 and 0.622. The actual-arm challenge better reflects the choice among credible proposals.

Reading the top four scored outputs would have included a useful candidate in 48 small and 40 large cases. Four uniformly random reads from the same distinct arm pools would have yielded expected counts of 47.3 and 43.5. The top-four counts use the offline answer key to recognize a useful candidate in the batch. Returning the highest score still gives the top-one results. [Per-case scores and read-cap diagnostics](layout_report.json)

## CPU, interface and retries

| Hole | Mean find CPU | Mean check CPU | Find/check CPU, first and replay | Solver candidates / comparisons | Trained local / analog find CPU |
| --- | ---: | ---: | ---: | ---: | ---: |
| Small | 93.1 µs | 22.9 µs | 4.07 / 4.07 | 238 / 119 | 64.1 / 155.0 µs |
| Large | 700.8 µs | 21.9 µs | 31.94 / 31.72 | 3,822 / 1,911 | 203.2 / 197.5 µs |

These are group means of per-case repeat medians on Orin, using one Python 3.12 process with no accelerators. One check compares 116 or 88 observed positions and scores the 105 factors with 35 block lookups. Solve charged 406 or 4,958 factor additions and returned an exact objective maximum. The measured wall-time ratios were about 4.0 and 31.1. The model fit and table construction took 14.0 ms CPU and the two trained control families took 94.6 ms combined. The binary training payload was 58,368 bits. Sixteen signed 32-bit patch weights would carry another 512 bits if transmitted once and used to rebuild the caches.

| Hole | Write once, agreed mask | Write plus one / four full reads | Write plus one / four hidden-only reads | Four full CPU checks |
| --- | ---: | ---: | ---: | ---: |
| Small | 116 bits | 244 / 628 bits | 128 / 164 bits | 91 µs |
| Large | 88 bits | 216 / 600 bits | 128 / 248 bits | 88 µs |

These are logical payloads. If the size varies across a common interface, add a mode bit for the two predefined masks. An explicit mask bitmap adds 128 bits. Hidden-only reads reuse the known cells in silicon. Four full reads require five record crossings, or two boundary phases if reads arrive in a single batch. A colocated digital solver can avoid that interface. The report records CPU checks and charges training over 1, 100 and 10,000 requests. Framing, transfer rates, initialization, internal selection, energy and prices remain unmeasured.

Re-running a deterministic arm on the same input returns the same answer. In a hypothetical independent-attempt ledger, the observed useful rates would imply 3.36 attempts per useful small solve and 13.88 per useful large solve, of which 2.36 and 12.88 are retries. The large trained local rate would imply 3.36 attempts with about 225 µs of find and check CPU per attempt, versus about 723 µs for the exact solver. This screen leaves no matched-usefulness break-even envelope for an autonomous search under the tested objective. [Cost ledger](layout_report.json)

## Reproduce

From `projects/chemical_inference`:

```sh
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
export CUDA_VISIBLE_DEVICES='' HIP_VISIBLE_DEVICES='' ROCR_VISIBLE_DEVICES=''
PYTHON_BIN=~/.local/share/uv/python/cpython-3.12-linux-aarch64-gnu/bin/python3.12
"$PYTHON_BIN" -B -m unittest discover -s autonomous -p test_layout_score.py
"$PYTHON_BIN" -B -m autonomous.layout_score freeze
"$PYTHON_BIN" -B -m autonomous.layout_score score \
  --expect 631263d697d01232b89ed4f69b1343eec98b18e3a555cdf7064ab8c60b61bd5f
```

Twelve scoped checks passed. An incorrect expected hash was rejected before comparison. The independent replay matched deterministic evidence SHA-256 `596d266a55f3495ff44e80f16b21673a0d6d6fdd8908f6e554ff69f0d4fcf704` and the decision at both sizes. Timings may vary. The saved report has SHA-256 `7eba9f053ce06268df2520ec71fcab7430ea49a37685b10fe0952198706b1f74`. A separate replay of the training counts reproduced the 16 patch weights and checked the objective scores and useful labels for all 1,776 outputs. [Scorer tests](test_layout_score.py) [Saved measurements](layout_report.json)
