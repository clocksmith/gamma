# From prefill to a chemical surface and back to tokens

**Can one patterned exposure and one image buy enough verified continuation
tokens to beat a digital draft using the same prompt information?** This is a
proposed test. Only the arithmetic at the two boundaries has been exercised.

This extends the [owner's challenge](INTENT.md#need) to language generation.
It leaves [the Ising and selection protocol](PROTOCOL.md) and [G3](G3.md)
unchanged. The dimensions below are design choices. No material, timing,
accuracy or cost has been qualified. No laboratory work is part of this plan.

## One round

| Who | Retained state | Transfer |
| --- | --- | --- |
| Target LLM | Model, tokenizer, prompt, attention cache and sampling policy | 32 bytes of quantized activations to the writer |
| Surface | A fixed spatially coupled material with a known reset state | One image reduced at the sensor to 130 bytes |
| Readout | Frozen linear weights and a token numbering convention | Up to four ordered draft IDs to the target |
| Target verifier | Tentative cache rows and target decisions | Only a verified prefix and the next target decision become output |

Silicon processes the prompt once. Let `P` be the tokens already in the cache.
Take the last normalized hidden row `h(P)` immediately before the vocabulary
projection. The target already knows its first greedy token `a` from this row.
Emit it. Keep it outside the cache until verification. Stop on a terminal
token. The surface predicts what follows `a`, starting at generated position
two. It receives neither future tokens nor target scores for those positions.

This first design is a **draft accelerator**. The target still holds the
language model and verifies every block. A system that runs autonomously
for hours would need a different workload or much larger useful blocks.

## Write the prompt state

Select 64 distinct hidden coordinates once using training data. Freeze indices
`j[i]`, centers `m[i]` and positive spans `s[i]` with the target checkpoint.
For each coordinate independently, on the accelerator, compute

```text
x[i] = clamp((h(P)[j[i]] - m[i]) / s[i], -1, 1)
q[i] = 7 + round_to_nearest_even(7 * x[i])
plus[i] = q[i] / 14
minus[i] = (14 - q[i]) / 14
```

Pack two 4-bit codes per byte, earlier address high. Code 15 is invalid.
A spatial light modulator projects the two complementary intensities onto
adjacent regions of a light-responsive layer. Put pair i at row floor(i/8)
and columns 2(i mod 8) and 2(i mod 8)+1. Both spots receive half drive for
zero. For x = 0.5, the pair receives 11/14 and 3/14. Calibrate optical power
per spot. Count clipped inputs and actual transfers, including any host copy.

The fixed writer touches one coordinate per pair. A dense prompt encoder,
digital search for a good continuation, or an answer-dependent mask would
change the comparison. Keep the cache on silicon. The activation vector is
a lossy summary of its context.

## What happens on the surface

The hypothesis is a reversible change between two optical states. Light
sets local conversion rates. Neighboring regions interact during a fixed
write interval. Read the resulting spatial pattern after a fixed delay,
before a common dark state erases it. No digital feedback occurs between
write and read. Compare the transient with the steady state under maintained
illumination separately. A simple candidate model for site p is

```text
dz[p]/dt = k_on * I[p] * (1 - z[p]) - k_off * z[p]
           + D / pitch^2 * sum_over_neighbors(z[n] - z[p])
```

Here z is the local fraction in the colored state, I is normalized drive,
the rates are per second and D is an effective lateral diffusivity. Use
no-flux edges. This equation is an assumption for a possible medium with
mobile states. A stationary film may have D near zero. Include an uncoupled
control. Reject a proposed medium if it only copies the mask, washes the
pattern out or cannot be reset repeatably at the required cost.

[Light-written transmittance memory](https://www.nature.com/articles/s43246-024-00553-w)
and [chemical reservoir readout](https://www.nature.com/articles/s41586-024-07567-x)
are separate precedents. Neither establishes this combined device or language
prediction. Commodity materials, coupling, usable precision, probe disturbance,
response time, aging, noise and reset remain open. The limestone example in
Simulatte lacks this optical input and the trained readout.

## Read the reaction

Turn off the writing pattern. A separate uniform probe and a registered
camera capture the whole field once. Reduce the frame to one 8-bit value
per spot plus dark and clear references in the same exposure. This assumes
sensor-side reduction. Charge the full frame if the host receives pixels.
For each region use its calibrated transmitted intensity S. The proposed
forward model links that reading to the colored fraction at read time.

```text
optical_depth[p] = baseline[p] + contrast[p] * z[p]
S[p] = round(dark + (clear - dark) * exp(-optical_depth[p]) + sensor_error[p])
```

Baseline is the reference layer's optical depth at z = 0. Contrast is the
change at z = 1. Both are dimensionless calibration parameters. Test whether
the two-state model fits over the whole drive range. Reject saturated or
unregistered frames. Convert a valid image back to features as follows.

```text
T = (S - dark) / (clear - dark)
A = -ln(T)
f[i] = A[plus] - A[minus] = ln((S[minus] - dark) / (S[plus] - dark))
```

Require dark < S < clear. With dark 10, clear 210 and readings 60 and 110,
the feature is ln(2). The signal represents a change in local optical depth.
A change in concentration, path length or scattering can cause similar
values. Do not infer a unique chemical composition from it.

A second candidate could measure **local volume displacement** in addressed
chambers. Keep the same spatial addresses and substitute calibrated height
changes times known area. Density needs a known mass and volume per chamber.
Bulk volume or average density alone loses spatial identity. Two patterns
with plus and minus exchanged have the same mean and opposite features.
Any added channel needs its own calibration, cost and ablation.

## Recover an ordered draft

For a tokenizer with at most 262,144 contiguous IDs, write each ID as three
base-64 digits, least significant first. Fit one linear classifier per
position and digit. All twelve see the same 64 measured contrasts. There
is no read between positions.

```text
d[position, place] = argmax_class (W[position, place, class] dot f + b[position, place, class])
token[position] = d[position, 0] + 64*d[position, 1] + 4096*d[position, 2]
```

Break ties toward the lowest class. For example, digits (1, 2, 1) yield ID
4225. Only the pinned tokenizer supplies meaning. Abstain on any invalid or
forbidden ID. Truncate at the first stop or capacity limit. Four slots cost
49,152 multiply-accumulates plus biases and comparisons. This is an explicit
silicon cost. Independent digits can assemble an improbable token, and later
slots can disagree with earlier ones. Score the **contiguous accepted prefix**.

For training, record each prefix's taps and use the frozen greedy target to
produce the four labels after the anchor. Mask positions beyond termination.
Fit regularized multiclass cross-entropy on the paired observations and
labels. Select taps, scaling, timing and abstention threshold on training and
validation splits only. Freeze by model, tokenizer, material and sensor.
Evaluate on disjoint documents and actual rollout prefixes. Simulated and
physical observations must have separate records. A model trained on synthetic
images has no demonstrated transfer to a real surface.

## Verify and continue

Use Doppler's [greedy block verifier](https://github.com/clocksmith/doppler/blob/a39197964df17fdf01b7d8c9313c6c387d1e1cfa/src/inference/pipelines/text/generator/session/speculative-runtime.js)
as the reference for supported configurations. It scores the pending anchor
and the draft together. The following example uses synthetic IDs.

```text
cache before    P
already emitted a
draft           4225   7    8    9
verifier input  a      4225 7    8    9
target choices  4225   7    42   --   --
new output      4225   7    42
cache after     P      a    4225 7
next anchor     42
```

Retain only the three consumed input rows. Roll back or replay any other
state, including recurrent updates. Use the hidden row that predicted 42
for the next write. Never use the final rejected row. On four matches emit
the target's fifth decision as the next anchor. A stop or length limit takes
priority. On abstention or timeout advance by ordinary target decoding.
Bind the write and response to a request ID, round, cache cursor, checkpoint,
tokenizer, tap map, readout and calibration revision. Discard stale responses.

The current verifier materializes full float32 vocabulary rows. Five rows
at vocabulary size V cost 20V bytes if copied to the host. At V = 131,072
that is 2.5 MiB. A low-transfer implementation must select greedy IDs,
compare the prefix and gather the next taps on the accelerator. Count
synchronizations, bytes and cache replay separately. Those changes and
the hardware bridge are unimplemented.

The 32-byte write and 130-byte return are payloads. If draft IDs return from a controller
as four 32-bit integers, budget 16 more bytes. Count headers, calibration,
host staging, reset checks and retries on each link actually crossed.

### Sampling after the greedy test

One conservative extension works even when the chemical proposal probability
is unknown. Draw each target decision from the normal target sampler with
randomness independent of the surface. Accept a draft ID only on equality,
then emit the sampled target ID at the first mismatch. If all match, take
the bonus draw. Each reached position has exactly the prefix used for its
target distribution. Index random draws by committed output position and
discard unused rows. Matching can be rare. This extension needs a new
verifier since the cited path requires temperature zero.

The acceptance ratio in [speculative sampling](https://proceedings.mlr.press/v202/leviathan23a.html)
needs the actual proposal law and residual correction. A classifier score
on one noisy image cannot stand in for that law.

## Decide whether to continue

1. Before simulating or buying anything, price the write, dwell, read, reset,
   transfer, verification, replay, training and amortized equipment. With
   matched output quality and mean L committed tokens per round, the necessary
   serial latency condition is `T_round < L * T_baseline_per_token`. Even a
   perfect four-slot draft commits at most five new tokens per round. The
   already emitted anchor earns no second credit. If verification and reset
   alone exhaust that budget, stop the serial latency claim before optimizing
   the surface. For pipelined independent requests measure sustained
   throughput and queueing.
2. Compare ordinary target decoding, Doppler lookup drafts, a strong digital
   drafter and the identical readout trained on the 64 quantized inputs
   directly. Also compare a digital approximation to the surface, a blank
   surface, shuffled input pairings and zero coupling. Give each learned
   control its own training fit and the same split. A win over a weak linear
   baseline alone does not establish a physical advantage.
3. Require identical greedy output through cancellation, partial rejection,
   stops and context limits. Report prefix lengths 0 through 4, abstentions,
   useful tokens per read, bytes per token, latency distribution, energy and
   total cost per verified token. Count failures. Follow the project's
   [independence and freeze rules](INTENT.md#invariants) before claiming any win.

[Reference arithmetic](interface/surface.py) and [synthetic cases](interface/test_surface.py)
cover packing, image contrasts, digit decoding and prefix settlement. Run
`python3 run_checks.py`. They deliberately leave the material response between
write and read unfilled. No model inference or physical performance is claimed.
