# Prospective composition gate

Conditional on the SW05 decision qualification only. An independent author
has reserved 6 unseen pairs. Within each pair, only the source tag changes.
We trained the serializer on ordinary tensors and map source tags from four
binary decisions. No joint examples enter the edit. The task specification
gives everyone the same rule that ineligible records require NO. Eligible
records require the quoted inclusive range. The tag mapping must come
from evidence. No feedback from evaluation examples, no reranking.

* Compare base, joint resident SW05 plus LP04, input alias substitution
  alone, four chat examples of eligibility with prefix caching requested,
  and a deterministic policy lookup plus arithmetic. As a second strong
  comparator apply the existing resident strict-range LoRA with the same
  input aliases. It had a different offline preparation budget. Score
  that arm in place of joint in a second call to the same scorer.
* Measure complete responses and jointly correct pairs. Failure to gain
  three fully correct pairs over base, any issued answer on an ineligible
  record, loss relative to rewriting, or failure to restore every affected
  site closes this single-pass configuration. This exploratory threshold
  does not confer a novelty rung. Report a tie as a tie.
* Demand exact state recovery after clearing the earlier embedding edit
  while leaving the late serializer installed. Compare the surviving state
  with an independently installed serializer. Then restore the quantized
  starting state and repeat the first answer. For cached demonstrations,
  log actual prefix reuse and allocation. If unsupported, disclose the
  uncached run and claim no cached advantage. Time adapter preparation,
  activation and detachment. Report wall times without a throughput claim.
* The same model runtime, output cap, provider guard and hardware apply.
  Stop on interference. A failed runtime may resume by preserving all
  completed rows and validating prior hashes, without changing predictions.

Independent generation and scoring files are separate from the GPU inputs.
The question is whether the composed weights work on their own. The direct
policy rule has an exact solution. This design cannot show a new capability
or beat the direct rule on quality.

| Sealed file | SHA-256 |
| --- | --- |
| generate.py | 3c78bd83ecbd5ed6ccf876c757838d4dd94788b2a22cff9a9e94b2c997ae417d |
| prompts.json | d2123fbaef29f41bb4cef2212bd57e0740ebcc23b60219001f8fcce15a2d1c95 |
| gold.json | eccc7d1c4f3858139f908012d1e9961041f97af68acccb8f959e7e1bfc072af3 |

A second prespecified comparison gives both systems the same two-step
controller. Ask the separate decision question first. On exact YES only,
ask the original serializer question with the same input, otherwise
return the actual first response. Record a negative or malformed first
reply unchanged. No oracle routing. Compare both resident edits to text
substitution with no weights changed, and to the latter plus the fixed
first-two-number formatter. Charge every call. Score each pipeline in the
joint slot under the same gate. If the extra call wins, credit staging
only against the equally staged control. No revisions after unsealing.

Use an isolated instrumented generation context to checkpoint at the
common demonstration boundary, checking every token before reuse. The
direct four-example prompt teaches only policy. The adapter and LP04 use
their prior serializer fits. This is an asymmetric deployment comparison,
not an equal-search victory. No parameter tuning.
