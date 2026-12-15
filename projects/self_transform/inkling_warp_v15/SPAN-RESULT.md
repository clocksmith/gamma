# A third-pass decision can be unreachable from the two earlier states

**At least 175 of 748 correct word tags cannot be retained by any real mixture of the two previous endpoints with the same classifier and a norm of at most 48.** This remains true if a different oracle selects the best coefficients for each word. The data were 959 validation words in 64 English EWT sentences. Both loss thresholds in the [preregistered check](SPAN.md) at d4e402a were crossed.

[Recount](SPAN-TABLE.md) · [Integer certificates](receipts/span01.json) · [Independent replay](span_replay.py)

## How a decision becomes impossible

Each word gives a plane in the 2,304-dimensional input space. Consider the classifier's score for its third-pass answer on that word. For 276 words we found a fixed average of other classes whose score remains higher at **every** point in the allowed disk. At least one competitor must then beat the desired answer anywhere in the disk. Six proofs used a single competitor, 46 used two, and 224 used three. No particular competitor has to win everywhere.

The exclusions include 175 of the previously correct predictions. Thus at most 573 of 748 successes can be retained. The most generous total at this stage is 784 of 959, allowing every original mistake to be fixed and treating every uncertified case as reachable. That ceiling alone leaves open whether total correct answers could exceed the original 748.

A crucial competing option is simply to change the classifier. The frozen head scored 310/959 on pass two. The existing independently fitted pass-two classifier got 624/959. These bounds apply to the supplied head only. They also leave open transformations that use more states, new directions, adjacent words or subsequent nonlinear layers. In particular the [Hemlock shortcut](SHORTCUT.md) has two states per visit and six more layers.

## Checks

Two independent invocations of the search emitted identical JSON. The search used approximate geometry only to find candidate mixtures. Each proof checks a strictly greater than 1/1024 logit gap using integers. The separate reader reconstructed the rounded classifier weights, input projections, exact normalized decisions, witness statistics and validation labels. All 276 checks and all three pass counts matched. Search wall times were 3.13 and 9.83 seconds. The independent reread took 8.09 seconds. Maximum observed RSS across these single-thread CPU processes was 120,815,616 bytes. No model ran, no classifier was refitted and no blind cases were used.

The receipt-only check trusts the recorded projections. A numerical replay needs the original forward capture and the two validation files verified against their digests. Set ROOT to their parent, containing `words01/forward.f32`, `words/validation-prompts.json` and `words/validation-keys.json`.

~~~sh
shasum -a 256 -c --quiet SPAN.sha256 SPAN-RESULT.sha256
python3 -B span_report.py | cmp - SPAN-TABLE.md
python3 -B span_replay.py "$ROOT"
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 python3 -B span.py "$ROOT" | cmp - receipts/span01.json
~~~

The last command reruns the floating-point candidate search used here with NumPy 2.4.3. A different library may propose different rational witnesses. Their validity can be tested without that search by the first two Python commands.
