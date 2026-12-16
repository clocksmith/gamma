# Can the compact CPU instructions transfer to free generation on Doppler?

**An attention specialist that works on the CPU should still produce correct programs using Inkling's GPU arithmetic and its own generated history.** Restrict this question to development and a single physical peer. A successful trace with forced tokens cannot answer it.

## Entry

Require the two and 32 position [continuous pipeline checks](PAGED.md) with exact logits first. Then use one fresh load with the same Doppler, device, reserved margin, Node runtime, monitored services, paged outer expert banks, 13 GiB tracked buffer limit and strict input checks. Probe the same 16 factual prompts, of which the base CPU gets 15 correct. Tokenization identifies the third as the existing miss. Require the same base decisions on GPU to use this fixed reference. If they differ, fail strict transfer and report both retention denominators as diagnostics. The probes take the full-vocabulary argmax and compare to YES and NO, token IDs 146946 and 145914 on this checkpoint.

## Three fixed arms

* Fresh uses the [first attention fit](SMALLFIT.md), independently of which seed won. Its signed byte vectors and 72 continuous gains occupy 12,360 bytes. Hash 5c8c0ffad2126ab50859d0e3be44638e42784cbef8c967512666d34b549f9707.
* Timed uses the earlier 15,944-byte file with Q, K and V active on the outer layers and on the first and third core visits at the previous [e101 strength](VISITS-RESULT.md). The two repeated visits share a uniform. No router intervention. Both active arms decode coefficients into 48,512 device bytes, including padding for 24 four-float uniforms.
* Shots uses the original four ordinary examples, adding 430 tokens per request. The factual task uses the untouched model. Do not load a separate teacher or change the underlying weights.

Score all 16 Hemlock functions independently under each condition in the original order, clearing all histories and paging tags per request. Start from the exact training-harness token IDs. Use ordinary causal chunking and greedy argmax across the full raw output vector. Record the end of message as completion. Send the runtime a terminal signal on that decision if the model's configured EOS differs. The raw choice is kept. Other early stops or hitting the 96-token limit without completion fail. Grade by executing the trusted grammar on all 324 grid points on Mars. Keep the separate translator score descriptive. All development keys stay on Mars. No reserve access.

Keep a private copy of the outer eight-way selections for the 48 code requests. Use one unsigned byte per expert ID and an unsigned 16-bit little-endian count per GPU call. Log the hash and check it against the existing 32-bit order digest. This adds instrumentation and file writes outside the query timer. The collector performs no lookahead or intervention. Discard factual selections after hashing.

Record every prompted and generated token sequence digest, the ordered output score digest, outer routing digest, number of executed corrections, transfer traffic, tracked bytes, process footprint and peer activity. Measure elapsed query wall time including the checks, time to first logits, attach and detach, load and separate verification work. Require all base factual logits bit-identical after each switch and check the source and host-bank hashes. The model buffers remain read-only. This checks detachment of a sidecar. It does not exercise mutation or certify every device weight bit.

Compare individual grades and text hashes with the corresponding CPU runs. Strict transfer means retaining the CPU successes and all 15 original facts. Report losses, including ones concealed by gains elsewhere. Require at least 15 correct functions and 15 retained answers for any partial transfer designation. If the strict comparison fails, do not use that packet as a solved GPU specialist. All these arms have already been studied on CPU. No new test labels, randomized timing inference, cache-reuse claim, efficiency promotion or Rung claim here.

## Procedure

Prepare the isolated Doppler archive as in PAGED.md. From this folder run `python3 -B gpu/free.py PATH/doppler` and compare with gpu/CODE.sha256. From the pinned CPU environment run `python3 -B gpu/code_inputs.py NEW_DIRECTORY make`. This creates token IDs and checks the previous retention reference without loading model weights. Use the same two service monitors with `node code-guard.mjs LABEL code PID1 PID2` in PATH/doppler. Require the service preflights, successful exit and device lease release. Cap 90 minutes, no other study, 8 MiB new results. Decode and check the logged identities with `python3 -B gpu/code_inputs.py NEW_DIRECTORY fresh timed shots`. Preserve its decoded lines with guard, status and events. Grade only on Mars, then run `python3 -B gpu/code_report.py LABEL TRACE_LABEL` against the pinned control runs.
