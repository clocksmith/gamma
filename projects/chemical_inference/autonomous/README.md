# Autonomous drafting on Orin

**On eight greedy Qwen continuations, one shared 64-ID prefill shortlist
limited even a perfect drafter to 1–3 committed tokens in the first round.**
In a separate synthetic test, keeping context helped, but a digital period
predictor used fewer rounds. Neither experiment establishes a physical advantage.

## Whole-answer reconstruction

**Optimizing the learned score produced fewer useful answers than a vote
among the seven most similar training examples.** We masked the same
111 document crops twice. A useful answer preserved all visible cells
and achieved at least 85% hidden-cell accuracy and 75% balanced accuracy
across the classes present in the gap.

| Hidden cells | Exact optimizer | Training-example vote | Local predictor |
| --- | ---: | ---: | ---: |
| 12 | 33/111 | 36/111 | 32/111 |
| 40 | 8/111 | 33/111 | 33/111 |

On the larger gaps, finding an optimum took about 701 µs on Orin.
Checking the visible cells and computing the score took about 22 µs.
Only the offline evaluator knew the missing cells. In all 199 cases
where the optimum differed from the original, the model scored the
optimum strictly higher. Faster search alone would still select a
wrong answer in those cases.

See the [decision and replay](layout_decision.doc.jsonl), [solver](layout_model.doc.jsonl),
[inputs](layout_cases.py), [scorer](layout_score.py) and [report](layout_report.json).
This development test evaluates a single learned patch model. Replays
on Orin with Python 3.12 and Mars with Python 3.13 reproduced the same
non-timing evidence digest. Timings varied by machine.

## Second experiment

**Longer simulated evolution found more correct answers with the same terminal
read budget, but the digital solver still won.** Across four inputs with 32
seeds each, the [population test](population_notes.doc.jsonl) rose from 63 to 96
optima in 128 attempts. Exact digital decoding returned 128. The population
used 172 modeled bits per attempt versus 49. Time, dollars and energy per
answer are unmeasured.

On ten new Qwen prompts, the [position-specific predictor](predictor_notes.doc.jsonl)
accepted 18 draft tokens in total. Pairwise scoring raised that to 21, all
three extra tokens on one prose prompt. Checking 64 slots instead of 32
added no accepted tokens for this method. Digital prompt lookup accepted 65,
of which 64 came from one repetition prompt. See the [decision and replay
commands](decision.doc.jsonl) and [per-prompt results](report.json).

These are development runs. The [prompt sets](prompts.json) use separate
inputs with shared templates. To regenerate [training](train.json) or
[evaluation](evaluation.json) traces, append `train` or `evaluation` to
the capture command below. The rest of this page describes the first pilot.

## What the shortlist rules out

[The interface](../PREFILL.doc.jsonl) emits the first greedy token, the anchor,
before asking for a draft. We took the 64 highest-probability IDs in that
same prefill row and allowed each draft position to use any of them. The
anchor earns no second credit. The diagnostic looks ahead at the recorded
target and grants every in-set prediction for free until the first missing ID.
It counts the target correction, or a bonus after a complete match, once.

| Raw completion prompts | Number | Shared set, K = 32 or 64 | Add every prompt ID, K = 32 | Add every prompt ID, K = 64 |
| --- | ---: | --- | --- | --- |
| Prose | 4 | 2, 1, 2, 2 | 2, 1, 2, 2 | 2, 1, 2, 2 |
| Code | 2 | 1, 3 | 1, 3 | 1, 3 |
| Counting and repeated words | 2 | 2, 1 | 33, 33 | 65, 65 |

The shared set averages 1.75 committed tokens. With a full-width check,
that is at most 1.75/33 = 5.30% or 1.75/65 = 2.69% of scored positions.
The prompt-copy variant spends additional vocabulary capacity and needs
access to the prompt IDs. Its last two examples make the 64-slot average
17.625, even though the six prose and code results stay unchanged.
Report the groups separately. Counts are ceilings on these traces only.

**Decision.** Stop tuning interactions inside this fixed set for the six
prose and code cases. No ordering can reach ten committed tokens on any of
them. A separate shortlist at each position, a learned decoder, or a larger
resident vocabulary can change the bound. None was tested. An apparent win
on repetitions needs a comparison against digital prompt lookup.

## What retaining state buys

The [CPU pilot](pilot.py) scores three repeating cycles and a pseudorandom
control. Each starts with 16 prompt symbols and emits 80 more. It crosses
three payload widths (4, 8, 16 four-bit symbols) with K = 4, 16, 64. The
four-slot case is a control. For each setting the verifier checks the
complete output against exact replay, including after rejection. All 936
development runs matched. The table sums 36 runs and 2,880 committed
symbols per row, with noise off.

| Method | Ticks | Rounds | Bits exchanged | Target positions charged |
| --- | ---: | ---: | ---: | ---: |
| Reset, vote over lags | 1 | 2,154 | 326,102 | 61,350 |
| Persistent, vote over lags | 1 | 958 | 137,274 | 24,542 |
| Persistent, vote over lags | 1,024 | 958 | 137,274 | 24,542 |
| Digital period predictor, reset | — | 1,506 | 218,506 | 41,442 |
| Digital period predictor, persistent | — | 872 | 123,618 | 22,024 |

[The surrogate](dynamics.py) has no trained weights. It votes on lags up to
16 over at most 32 symbols. After 31 ticks there are no more symbol pairs
to inspect. Later ticks can only change the noise term. The noisy arm
replays the same seeded perturbations each round. This checks code paths,
not sensor calibration or uncertainty across devices. The digital comparator
gets the same history cap, message widths and verified feedback.

Each round charges three transfers, one input, one proposal, one feedback.
Feedback encodes the accepted length and one four-bit correction or bonus
slot. The draft is tentative. Only verified symbols leaving the payload
window enter persistent history. The next round supplies the suffix once.
The framing is held fixed even at the output cap. Bits exclude link framing,
initialization and target compute. A real implementation might combine
feedback with the next write. The digital comparator is charged the same
logical messages for comparison even if co-location would eliminate transfers.

## Cost and the next comparison

[Analytic controls](bounds.py) account for conditional prefix survival,
duplicate tree paths, corrections, bonus tokens and break-even cost against
two digital alternatives. A tree pays for all scored nodes. For a single
path of K drafts, the full-width accounting here charges K + 1 target
positions. At K = 64 and ten committed tokens this is 6.5 positions per
token. Position count alone cannot predict GPU runtime. Measure elapsed time,
energy and verification cost at matched concurrency, including a saturated
offline baseline and a strong digital drafter. Keep the target cache intact.

[Storage arithmetic](passage.py) counts a separate dense FP16 table for
each unordered position pair, or a rank-r embedding per position and ID
plus an r by r matrix per pair. For K = 32 and the 248,320 logits returned
by this runtime, dense storage would take 61,169,519,820,800 bytes. Rank 16
would take 254,533,632 bytes before activations or training state. Neither
allocation was made. Count reachable IDs separately from padded logits
when sizing a trained model.

For a new development run, measure coverage of position-specific shortlists
before fitting pairwise scores. Compare unary-only proposals with fixed
low-rank interactions on the same candidates. Only if clean interactions
improve verified work should a frozen-noise sweep follow. Account for
correlated errors, transfer cost and resynchronization. A gate requires
independent cases, a frozen scorer and thresholds. This pilot uses open
examples and does not change G1, G2 or G3.

## Reproduce

From `projects/chemical_inference` with Python 3.12 or later, run

```sh
python3 autonomous/passage.py
python3 autonomous/pilot.py > /tmp/tri6-pilot.json
python3 run_checks.py
```

The [eight raw traces](traces.json) include the prompts, input IDs, anchor,
prefill shortlist and 65 subsequent greedy IDs. Orin used the existing
Qwen3.5-0.8B Q4_0 GGUF with node-llama-cpp 3.22.5, CPU only, no chat
template. The model digest is in the trace. The first and last cases
also matched uninterrupted greedy generation for all 66 tokens including
the anchor. To recapture with an existing local installation, use

```sh
node autonomous/capture.mjs /path/to/model.gguf /path/to/directory-with-node_modules > /tmp/tri6-recapture.json
```

The capture needs the matching model and runtime. Different numeric kernels
can change greedy tokens. Keep recaptures separate from the reference file.
