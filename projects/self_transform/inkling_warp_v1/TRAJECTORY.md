# Inkling trajectory decision rule

Freeze before any Inkling trajectory generation. Earlier projection scores
on the two Reploid tasks are already known. Reusing these 24+8 prompts per
task can screen a method only. The tasks are related. No blind result,
independent-skill claim or promotion from this replay.

* Descriptive bar for every family on this replay, including the earlier
  families retrospectively: recover at least half of trained LoRA's net
  exact-answer gain on **each** task (10/24 strict and 10/24 tensor), with
  no previously correct unrelated answer broken on either and exact FP16
  restoration. Require a fresh independent confirmation before any win.
  If this gate fails, stop. No policy evolution. This bar postdates plane
  and spectral results, so it cannot be a prospective test of those arms.
* The adjacent rotation, LoRA-aligned plane and two-term spectral curve
  minimize weight error within their respective fixed families up to
  coefficient rounding. Expert scale changes have disjoint parameter
  support from attention-only LoRA. Their squared error is exactly target
  energy plus edit energy. The closest fit is identity, scored by the base.
  Drop expert scale search. Defer the separate expert intervention in
  EXPERT.md. No claim that fitting a matrix maximizes generated accuracy.
* Use the first four training examples per task. Record their native
  teacher-forced keys immediately before the attention output projections
  at physical layers 22 and 23. Use the first token, highest-loss interior
  token and closing token. The contrast is wanted minus strongest other
  unembedding row scaled by the final RMS gain and the immediate coefficient
  of that layer's post-attention convolution, including its residual.
  Normalize both directions per position and sum the twelve outer products
  per layer. Normalize to joint unit Frobenius norm. This uses a proxy
  through later operations. It is not a full Jacobian.
* Score only 0, ±0.25, ±1, ±4 joint norms on full-target mean training
  NLL, in that order, breaking ties by first occurrence. Reset state and run
  the full model at each setting. Round edited FP32 values to runtime FP16.
  Replay the winning program without using saved keys and verify exact
  hashes. Count the compressed demonstration text, edit code, layer IDs,
  scalar, fingerprint and integrity trailer. Require at most 512 bytes.
* Use exactly the pinned evaluation inputs, base, resident LoRA, chat
  template, greedy decoding and strict consumer. Report fixes and breaks,
  per-case generations, target losses and restoration. Restoring cached
  original FP16 bytes is a snapshot, not a mathematical inverse. Count it.
  No training, external calls or new weights.
