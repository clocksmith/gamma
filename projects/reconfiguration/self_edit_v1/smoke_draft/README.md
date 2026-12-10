# Compatibility smoke: unrun draft

Status: **draft, not run, filed 2026-12-10.** An agent session supplied these two
files to the owner that day. They are kept here as received. Nothing in them has
run against a model, and filing them approves no run, download or spend. The
[plan](../README.md) owns this study. This folder is a starting point for its
stage 2; the files call that step "Stage 1".

## What is here

| File | What it is | SHA-256 as received |
| --- | --- | --- |
| `stage1_smoke_harness.py` | Python runner: five checks that stop at the first failure, and a self-test that needs no GPU | `e4b8fade0d2f1972e8bebe38c2796666417f8a4544f418d5b9ab00211459a6c3` |
| `stage1_doppler_bridge.mjs` | Node process meant to keep one Doppler session loaded and answer score and generate requests on standard input | `ff76a7ac228abf9c03b655a5f800f6b219a29283bc0c2da1a2bdcaa0ec382cd1` |

## The five checks, as coded

1. **Checkpoint identity.** Shard count, tensor count and hashes, and 48 `dt_bias`
   tensors stored as F32 in the layers where `layer % 4 != 3`.
2. **Reference parity.** Full-vocabulary logits from a PyTorch reference against
   Doppler on two one-sentence prompts. Mean KL under 1e-4 and the same top token
   at 99.5% of positions.
3. **State reset.** One loaded session scores the same prompt cold, after a
   1,536-token input and after a short generation. The log-probabilities may move
   by at most 1e-6.
4. **Patched reload.** Add 0.5 to every `dt_bias` tensor in copies of the shards,
   leaving the base files untouched, and load the copy in two new processes. The
   two must agree within 1e-6 and must differ from the base by more than 1e-3.
5. **Every cap from one run.** Generate once with a 32,768-token cap, then read
   off correct, finished-but-wrong or capped at 4,096, 8,192, 16,384 and 32,768
   by cutting the same output. Base against patched gives a 3-by-3 table per cap.
   Two items are generated again at 16,384 to check that a cut equals a real
   capped run.

## Worth keeping

- **The cut in check 5.** One long run gives the outcome at every cap, and the
  table separates answers that newly finish from finished answers that newly
  become right. That is the plan's finishing-versus-correctness question, and the
  paper publishes no such table.
- **The two-sided test in check 4.** A reload has to agree with itself and differ
  from the base, so a cached unpatched copy cannot pass.
- **The patcher.** It changes only the target bytes and proves the rest of each
  touched shard, and the base, are unchanged.

## Checked on 2026-12-10

| Check | Result |
| --- | --- |
| `python3 stage1_smoke_harness.py --selftest` (numpy 2.4.3) | Passes. It covers the patcher on a made-up shard, the drift check, the boxed-answer parser and the cut. It touches no model and no Doppler code |
| `node --check stage1_doppler_bridge.mjs` | Passes |
| `ruff check` with this repository's settings | Passes |
| Bridge started against Doppler `5c897c1e8` (`src/index.js`) with an empty model folder | Stops at startup: `Unsupported Doppler entrypoint exports` |

## Where it does not match Doppler `5c897c1e8`

- **No entry point.** The bridge accepts `createSession()` or `{ Rig, Run }`. That
  entry exports neither. Rig, Run and session are terms in Doppler's
  documentation, not exported objects with `prepare` and `open`.
- **Scoring.** The bridge sends token ids and asks for full logits
  (`returnFullLogits`, `logitsF32`). Doppler's target-sequence scoring takes the
  prompt and target as text, returns one log-probability per target token
  (`tokenLogProbs`), limits a target to 32 tokens and applies the chat template
  with thinking off. Checks 2 and 4 need full logits, which that contract does
  not return.
- **Names that do not occur in Doppler:** `applyOverlay`, `clearOverlay`,
  `dtypePolicy`, `preserveFp32Gates`.
- **Model.** Doppler has conversion settings for Qwen 3.5 at 0.8B, 2B and 9B, and
  for 27B at 3.6 and 3.8. It has none for Qwen 3.5 27B.
- **Loading.** The bridge passes a folder of Hugging Face shards as `modelPath`.
  Doppler's documented path prepares a signed capsule from a conversion setting.
  No entry that takes a shard folder was found; the search covered the exports
  and the README, not every module. A patch made by editing shard bytes would
  then have to pass through conversion, which the plan requires to be checked
  against a reference first.

## Not verified

- **The checkpoint facts in check 1:** 11 shards, 1,199 tensors, 48 F32 `dt_bias`
  tensors and the name `model.language_model.layers.N.linear_attn.dt_bias`. No
  Qwen 3.5 27B checkpoint was available to read, and the paper names neither the
  tensors nor a checkpoint revision.
- **Whether the PyTorch reference keeps `dt_bias` in F32.** The harness loads with
  `torch_dtype="auto"` and a comment says that keeps mixed precision. If the
  loader casts every tensor to one type, the reference rounds the tensors being
  edited.
- **The cost in the supplied note:** 4 to 5 H100 hours under a $20 cap. No
  measurement backs it, and the plan sets no cap yet. At the defaults the run is
  100 generations of up to 32,768 tokens and two more of up to 16,384.

## Defects found by reading

1. Check 4 starts both patched processes before closing either, so two copies of
   the 27B model are loaded at once.
2. Check 3 is evaluated after the patched copy is built, so a state-reset failure
   is reported only after that copy.
3. The supplied note describes four orders in check 3, with 97-token and 13-token
   inputs and an overlay reset. The code runs three, with a one-sentence probe
   and a 48-token generation. It never calls the overlay reset.
4. Check 2 scores two one-sentence prompts. With fewer than 200 scored tokens in
   a prompt, the 99.5% rule means every token must agree.
5. The cut test in check 5 samples at temperature 0.6. If generation does not
   repeat exactly, and the paper says reruns diverge, the test fails for that
   reason and not because of a cap fault. A greedy run would isolate the cap.
6. Check 5 accepts a base accuracy at 16,384 anywhere within 0.14 of 0.572, on 25
   problems. That cannot detect a baseline miss of the size the study is about,
   6.6 points.
7. A generation that stops short of its cap without an end token is graded as
   finished.
8. Answer matching falls back to exact text when the LaTeX parser cannot load (it
   needs `antlr4`) and records nothing. It could not load where the self-test ran.
9. `rollback.sh` quotes its path as JSON, which is not shell quoting.
10. The patcher reads each touched shard into memory more than once.

## Reading its output

The supplied note says the receipt gives a "mechanism verdict". At the defaults it
holds 25 problems with 2 answers each. The paper's gain is 6.6 points, about 3
answers in 50. This is a development look at whether the pipeline works. Under the
plan's [freeze rules](../README.md#freeze-rules) the unit is the problem and the
editor seed, and the margin comes from a measured noise pilot.

## Missing before it could run

- A Doppler entry that keeps a session loaded, scores by token id and returns
  full logits; or checks 2 and 4 rewritten to use per-token log-probabilities.
- Qwen 3.5 27B in Doppler, with its conversion checked against a reference.
- A way to load patched weights through that conversion.
- The checkpoint revision, with its shard, tensor and type facts read from the
  files.
- A problem file. Check 5 reads JSON lines of `id`, `problem` and `answer`; none
  is in this repository.
- The owner's approval for the model download and the compute.
