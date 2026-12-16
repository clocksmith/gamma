# Six outer experts during generation

**Does the transfer saving survive a model that actually uses the smaller mixture?** Replaying the original choices [suggested a 15% reduction](MEMO-RESULT.md) for two specialist programs. Removing an expert can change every later choice, token and transfer. Now give the same option to both specialists and to the cached examples. This is an explicit change in computation on a research checkpoint, never an invisible placement change in Reploid.

## One change

Use [the warm trial](WARM.md), including its [entry convention](WARM-ENTRY.md), and require a successful ordinary full run before comparing. Keep all prompt processing and the first output distribution at width eight. Beginning with the first generated token as input, set the native Doppler router width to six in physical layers 0–5 and 18–23. Keep sigmoid scoring, selection bias, tie order, normalization to eight, expert address placement and all 36 core visits. The router writes six scores and indices and the existing kernels consume six. This removes 24 of 384 expert evaluations per generated input. It adds no learned numbers. One switch in the runtime controls the width. The descriptor, implementation and cache are real dependencies.

Each continuation must start with exactly the same prefix bytes and the same full first logits as the corresponding full-width execution. Count the actual router readback bytes and require exactly twelve six-wide groups per tail position. Every factual prompt here asks for one token. Those comparisons exercise full-width prefill and recovery, **not** protection of factual answers during longer generations.

## Stop

Use both mirrored orders of all 16 functions per program with no replacements. Require identical repeats, preservation of every native function (16 of 16 in both widths) and at least 10% fewer device upload bytes, both in total and per processed tail position including suffix prefill. The latter stops an arm that merely generates less text. The three policies are separate tests of feasibility. Prefer a passing ordinary policy. A gain available equally to all does not establish a benefit from editing. Do not infer latency from different sessions. A positive result needs fresh requests, multi-token retention, and interleaved trials against a tuned ordinary width schedule, optimized placement and the strongest comparable alternatives.

## Replay

Use a fresh copy of the verified warm tree named narrow/doppler without Git metadata. Build it with python3 -B gpu/narrow_build.py PATH/doppler and check gpu/NARROW.sha256. Only the disposable copy changes. Use narrow-guard.mjs under all original physical guard rules, one model, 13 GiB tracked GPU buffer ceiling, at most 90 minutes per run, no other research process of ours there. Run narrowcheck first and require all assertions. Run narrow01 for the comparison. Use [the same decoder and Mars scorer](WARM.md). No reserve inputs. Verify NARROW.sha256 and run python3 -B gpu/narrow_report.py LABEL warm01 from here. Retain failed attempts and all time costs.

Off-device checks before launch covered the 144 width choices across prompt, first and later positions, 288 invalid width or location combinations, 20 page-counter sizes, 40 bad counters, all 256 paired four-case pass patterns, and three mismatched warm inputs.
