# Changing the expert mixture learned the syntax in 3,160 bytes

**One 3,160-byte intervention on the expert scores solved 15 of 16 Hemlock functions and preserved all 15 factual answers.** It matched the success set of the original attention specialist without changing its projections. The three separate attention fits scored 16, 16 and 14. The observed second intervention family needs [two further training orders](ORDERS.md) before it can support a compiler study. Four examples already solve all 16. This remains Rung 2.

[Precommitted paths and calibration](BLEND.md) · [All scores](BLEND-TABLE.md) · [Worker log](receipts/blend01.jsonl) · [Selected program](receipts/blend01_calibrated.bin) · [Independent grade](receipts/blend01_calibrated.score.json)

## Two interventions on the same logits

The original control changes logits **before** the sigmoid on the 24 core calls that receive feedback. At unit gain it reproduced all original token outputs, factual logits and ordered selections for 6,096 calls, reaching 11/16. We then let the same offsets affect the top eight selection alone, or just the relative contribution of the eight normally selected experts. Each isolated effect produced zero native parses. Each preserved the 15 factual answers. The paired intervention rescued 11 complete functions over either alone. That dependence is specific to this fitted table and unit gain. Neither isolated arm was separately retrained.

Quantizing each row to signed bytes with a power-of-two scale preserved the 11 successes and the complete prediction digest. It changed the ordered-expert digest. Selection on four validation functions chose a factor of 1.5 on both paths from eight options. This repaired all four syntax failures, boulder, cliff, signal and wagon. The remaining error, star, parsed correctly but passed only 22/324 inputs. A pass required every input.

## What this costs and what it cannot guarantee

The byte version carries 3,072 coefficients, 48 bytes of exponents, 8 bytes of framing and 32 bytes of integrity data. The expanded FP32 table alone is 12,288 B. The offset changes which experts participate and their relative weights. At the stronger setting it changed local membership on 97.54% of measured rows, including factual probes. While active the factual logits moved by RMS 2.240 even though the original answers survived. A selection-only certificate cannot protect these states. Require independent cache checks.

This is a reversible **binding** on a fixed checkpoint. Dropping the binding and private history reproduced the original whole-model and probe digests after each intervention. No inverse weight mutation was needed. Synthesis, the eight validation runs and active arithmetic all have a cost. The method has no demonstrated quality or speed advantage over ordinary adapters, and one training order does not establish repeatability.

Verify BLEND-RESULT.sha256 and dependencies. Recount with `python3 -B blend_report.py blend01`. The first replication protocol pinned three of these outputs before this complete result bundle landed. All five scores were computed on Mars on the original open development functions.
