# Numeric trace

The v1 source archive and PDF remain frozen in Gamma's
[release slot](../../../docs/papers/self-transform-matched-state). The draft
builder reads that archive without editing it. All inherited exhibits,
confidence intervals and citations retain their v1 scope. For the original
verification run the archive's anc/verify_all.py per the release. The draft
is an integration revision. It has no independent publication verdict.

| New or repeated claim | Input | Cross-check |
| --- | --- | --- |
| Stopping, matched identity and frozen proposer | v1 anc/digits and anc/digits_three_arm independent-score.json | source.py recomputes medians from paired per_seed_nll and checks the reported values. |
| Historical FP16, integer and prompting results | inkling_warp_v2 inverse-summary.json, diagnose-summary.json and fresh answers | inkling_warp_v3/verify-reference.sh, then verify.sh in v3 |
| Replay answers, endpoint fixes and backup size | inkling_warp_v3/summary.json, v2 FP16 weight dimensions | v3 audit.py with v1 scorer and v2 raw answers |
| Time waiting for support scoring | inkling_warp_v4/profile2.jsonl | Verify timestamps and the final profile record against the sum of measured components. |
| Movement, token losses, stack order | inkling_warp_v4/dev.jsonl | Recalculate four-support averages and compare every intermediate hash in audit.py. Hardware replay required for fresh movement measurements. |
| Fresh exact, retention, fixed and lost answers | inkling_warp_v4/fresh/score.json and summary.json | Rebuild blind prompts and score raw predictions with the independent score.py. Compare to audit.py. |
| Switch time and process RSS | inkling_warp_v4/fresh/blind1.jsonl | Check verifiedMs and command timing against timestamps. A new timing requires device replay. |
| Decision and selection | inkling_warp_v4/decision-summary.json | Recompute from the recorded labels and complete responses using decision_audit.py. |

The tests use a common model and fixed prompt contract. No new method
claim relies on an advantage over an adapter with an unmatched budget.

The [v5 verifier](../inkling_warp_v5/verify.sh) recounts both IQ03 sets
from the task inputs and checks the first-two-number formatter. It also
checks the original decision inputs, complete-pair scores, arithmetic,
reverse collision, installation and inverse digests in alias.json and the
separately authored composition cases against the locked GPU outputs.
A correct pair requires an exact refusal and an exact quoted payload.
The six pairs are the units, even when two model calls produced one reply.

The scope of the model's actions is defined in DISPATCH.md and CHOICE.md.
The mechanical check in dispatch_score.py reads each emitted instruction,
checks any emitted SW05 packet against its four argument IDs, and tests the
hashes of all touched rows. Non-execution is distinct from reversing an edit.
The cache comparison uses raw strings and recorded hits in cached_score.py.
In the original logs the capability check used a raw-handle property and
skipped the cache. Only the separate scoped-session replay measures reuse.

The mixed development stream in STREAM.md tests six predefined actions.
stream_score.py checks the maximum conditional log probability, both
embedded token mappings, installed projection digest, each removal and
every complete response. The primary new paired cases were separate.
The same fixed formatter applied to single-call controls after scoring
is explicitly exploratory. direct_cost.py measures a twelve-request
batch of the deterministic reference after inference has finished.

## The decision fork

The [v6 protocol](../inkling_warp_v6/PROTOCOL.md) was committed before the
independent agent's prompts entered the experiment. The hidden readout
vectors and two alternating policy fits are sufficient for an offline refit.
The evaluation labels were withheld until all 384 predictions were frozen.
After scoring, a separate development screen rejected the original support sample at 45/48 correct. This retrospective check changes no evaluation record.
The independent scorer operates on labels and decisions, separately from
the controller. The loader compares every switched answer with the native
GPU result. The timing report for nonempty writes excludes identity masks.
Every program is 332 bytes, including the model pin and digest.

The [menu analysis](../inkling_warp_v6/MENU.md) was added after fitting,
before labels. The signed-sum calculation covers all nine candidates.
Only the two selected arms were replayed on the device. The ceiling
after unsealing uses the labels and cannot be credited to any selector.
The [distance check](../inkling_warp_v6/BOUND.md) asks about a separate
mask for each individual query. Neither analysis uses the test set to fit
or choose a new strategy.

## Internal coupled projection

The [operator](../inkling_warp_v7/OPERATOR.md) uses the ordered finite
binary16 grid. The starting projection digest equals the archived
layer-23 digest from the earlier development tests. The inverse restores
both signs of zero. No guarantee is made for paths leaving the grid.
The [development screens](../inkling_warp_v7/DEVELOP.md) came from the
builder. Enrollment was conditional on mistakes in at least six pairs.

The [primary device log](../inkling_warp_v7/e1.jsonl) contains every
installed digest, the CPU prediction of that digest and every restored
digest. run.sha256 and replay_packets.mjs bind the site and discrete
coefficients. report.py derives both polarity choices and all decision
counts from native logits. The support criterion was independent of
the 16 evaluation labels. The controls are separate exploratory
diagnostics. The alternative runner's first record names the wrong
entry-point hash. control_score.py requires a separate runtime pin and
launch-time strict validation evidence, documented in REPLAY.md.
The decision gate failed. The take-away concerns the measured ability
of one projection to influence a score without improving a decision.

The ordering diagnostic needs no refit. Subtract the NO score from the
YES score for each answer in a pair. If the margin on the late item
is no higher, a common threshold cannot put the late item alone above
it. The oriented counts in decision-check.json bound the number of
complete pairs. The [independent scorer](../inkling_warp_v7/v7judge.py)
recomputed the primary development verdict from the same logs.

[Prefix replay](../inkling_warp_v7/CACHE.md) compares the raw generated
tokens under two cache policies and the binary forced choices from the
earlier retrieval trial. Elapsed totals sum timed generation calls
only. The timed API calls exclude shared preparation and model loading.

## CL01 development comparison

Sections B.3 and B.4 draw on [v8](../inkling_warp_v8/README.md). The
predeclared headroom screen stopped the sealed comparison. The
development scorer verifies sign selection and answers. The oracle
calculation bounds even per-record choices among the fitted single
programs. The independent derivative calculation was retrospective.
The two timing studies used distinct processes and different numbers
of service checks. Both had to restore all SHA-256 digests and meet
the maximum, including the slowest request.

## Which columns supplied the evidence?

Sections B.5–B.6 use the [adapter reconstruction](../inkling_warp_v9/audit.json),
[paired screen](../inkling_warp_v9/screen.json) and
[exploratory calibration](../inkling_warp_v9/calibration.json).
The projection restriction and complementary directions use one CPU
prompt after reading its archived label. They diagnose the earlier
difference. V8 missing-5-1 also had a correct retrieval answer.

The [timing study](../inkling_warp_v9/switch/README.md) used one
sparse projection in isolation. Device and CPU computed the same
framed tree. The initial and final full byte digests are separate
checks. The prior 100-switch runs on section B.4 remain as measured.

The [dictionary test](../inkling_warp_v9/basis/README.md) uses only
v8 fitting inputs. The output vector is a local derivative conditioned
on an input direction. The product formula is exact for the two
selected spans and does not bound another search. The
[four-way screen](../inkling_warp_v9/quads/PLAN.md) uses new
developer cases, with a separate external scorer. No author-sealed
confirmatory questions were used.

## Recurrent sites and decision thresholds (section C.1)

[Training trace](../inkling_warp_v10/mapped.jsonl), [predictions](../inkling_warp_v10/predictions.jsonl),
[recount](../inkling_warp_v10/verdict.json) and [threshold bounds](../inkling_warp_v10/ordering.json)
are one CPU development study. The threshold calculation is post hoc and uses
validation labels only to bound the number of simultaneous corrections. No
decision is scored with a threshold selected on those labels. The representation
and bias controls in the [second screen](../inkling_warp_v10/cp01/TABLES.md)
use different inputs. Their offset is fitted on support scores alone. Neither
the compressed token test nor small recurrent unit test is a full checkpoint
specialist. The [blind hashes](../inkling_warp_v10/cp01/SEALED.sha256) record
the separate author files, which were never supplied to either runner.

## Ordering and reading the facts (sections C.1–C.3)

The [saved-state audit](../inkling_warp_v11/archive/summary.json) scores the
three v10 adapters after their last update on their own eight fitting records.
The later [enrollment](../inkling_warp_v11/verdict.json) uses 64 new
development pairs and four policies. Its [indicator bounds](../inkling_warp_v11/geometry/README.md)
describe additive scores supplied with perfect facts. They do not constrain
the model's logits. The [factual reader](../inkling_warp_v11/facts/PLAN.md)
asks multiple questions about each report and applies each rule externally.
The [independent recount](../inkling_warp_v11/facts/verdict.json) checks the
intermediate predictions as well as the answers. Neither this control nor
the adapter rescore opens the sealed evaluation.

The [second development panel](../inkling_warp_v11/binding/PLAN.md) kept
all four policies while changing which subject each question referred to.
The [role comparison](../inkling_warp_v11/binding/focus/TABLES.md) provides
both model results and the contrast classifier, which has 48 fitting labels
and pair membership per task. The name inventory is known. Its budget differs
from the unprompted model. The tag change corrected and broke three model
decisions each. Permission alone precluded testing the proposed gain. The
two independent panels have separate file commitments.

## What binary answers preserve (section C.4)

The [signature analysis](../inkling_warp_v11/ceilings/README.md) is retrospective.
For fixed factual answers, each policy supplies a graph on the signatures.
The maximum directed cut bounds complete pairs for any rule on those bits.
The maximum number of forward edges bounds orderings. A separate subset checker
verifies those maxima. The score on margins was already part of the initial
factual-control scorer. It uses more of the model output and requires no new
factual questions. The four separately chosen hindsight thresholds do require
the development labels and cannot establish a practical gain.

### Restoring the original binary16 projection

[native_numbers.py](native_numbers.py) checks the exhaustive enumeration
and two calculations of the installed and recovered hashes against the
[raw comparison](../inkling_warp_v11/native/RECEIPT.sha256). The relative
error is the norm of the difference between realized and requested
displacements divided by the norm of the requested displacement.
The three tasks use the original three-step adapters. Each merge starts
from its own unedited projection. No inference was scored in this check.

### Continuing the recurrent fits

[optimization_numbers.py](optimization_numbers.py) uses the [revisit](../inkling_warp_v11/revisit/RECEIPT.sha256)
and [loss split](../inkling_warp_v11/attribution/RECEIPT.sha256) with two independently computed
series of fitting losses. Fixes and losses are relative to the exact
three-step adapter on the same 64 known records. The adjustment is one
intercept for each training table. None of the 216 independent cases
from either narrative panel contributes to these counts.

The [uniform approximation calculation](../inkling_warp_v11/extent/)
uses the same layer 23 base hash as the development comparison.
`extent_numbers.py` checks the bounds against two calculations of the
integer moments. All displayed error percentages round down. The
ordinary manuscript build checks the arithmetic without reading weights.
Rebuilding the moments requires the separately pinned Inkling shards.

[fold_numbers.py](fold_numbers.py) checks the [constructed map](../inkling_warp_v11/fold/RECEIPT.sha256)
against an independent read of the 64 BF16 rows and a rational
verification of eigenvalue enclosures. The basic norm test preceded the
experiment. The Gram verification was added after observing its result.
This is a score approximation metric before the logit cap.

[readout_numbers.py](readout_numbers.py) recomputes decisions for all
27 methods from the [sign](../inkling_warp_v11/bithead/RECEIPT.sha256)
and [lattice](../inkling_warp_v11/route/RECEIPT.sha256) records. The
independent scorer checks the joint 16-test correction. A [retrospective analysis](../inkling_warp_v11/domains/RECEIPT.sha256)
uses the ten source domains. The 64
development intents supply the units, with the same assignments and
same 16 assessment examples for each method.

[decision_rank_numbers.py](decision_rank_numbers.py) joins the
[exact witness](../inkling_warp_v11/decision_rank/RECEIPT.sha256)
to [finite arithmetic](../inkling_warp_v11/finite_rank/RECEIPT.sha256)
on the fitting states. Checkpoint-free verification can confirm
independence of the input rows and the consequences of each supplied
score triple. Recomputing those scores requires the same checkpoint.
The [storage experiment](../inkling_warp_v11/lanes/RECEIPT.sha256)
compares readout coefficients only. Its costs do not measure a change
to a pair of recurrent selectors.

## Public adapters and two realizations of a rotation

The builder uses [public_numbers.py](public_numbers.py) to compare the
[start and end digests, projection identities and case outputs](../inkling_warp_v11/peft_live/receipts/),
rescore [three-token responses](../inkling_warp_v11/complex_turn/observed/)
from the structured event annotations, and reconstruct every column mean
from measured sums of squares. The [gradient fit](../inkling_warp_v11/complex_lora/verdict.json)
and [finite code fit](../inkling_warp_v11/complex_budget/verdict.json)
use identical projection targets on 17 and 23. Only the second fit
addresses layer 11. This is transfer within known public adapters.
The cost results cover distinct protocols. Short switching times for
individual sites do not extend to entire public adapters.

## Changing attention and distinguishing two people

[binding_numbers.py](binding_numbers.py) uses the [manifest](../inkling_warp_v11/duel/manifest.json)
to pair decisions, recomputes the [joint and unedited outcomes](../inkling_warp_v11/split17/records/eval.jsonl)
and partitions squared movement exactly using rational numbers. The
[query comparison](../inkling_warp_v11/query17/README.md) supplies the
unsplit fits. The [local interventions](../inkling_warp_v11/split17/records/local.jsonl)
measure distribution changes for the initial query step on fitting
items. Full forward decisions on development reports are a separate
measurement.

## Fit to input responses

[response_numbers.py](response_numbers.py) reconstructs the choice on
the earlier layers from the [fitting data](../inkling_warp_v11/phase_response/measured/fit/).
It verifies the packet, integer application and inverse digests
against the [transfer records](../inkling_warp_v11/phase_response/measured/transfer/)
and recomputes the pooled weight and response errors. The equal-size
comparison allows seven controls per release, then weights each publisher
equally after averaging the log ratios of its releases. The direct
full-precision merge has a different storage budget and is displayed
separately.

## Expressivity versus fitting

[constraint_numbers.py](constraint_numbers.py) recounts both comparisons.
The exact rank calculation uses the same [aggregates](../inkling_warp_v11/response_rank/measured/)
for the original support grid and a [separate extra direction](../inkling_warp_v11/response_rank/confirm_extra.json).
The latter certifies a rank-33 witness on Blender after the first
calculation gave an interval of 33 to 34. No decision at rank 32 changed.
The [radial bound](../inkling_warp_v11/radius/BOUND.md) concerns a different
target, the direct integer merge. For every release we pool only the
thirteen projection sites absent from the earlier response experiment.
Total inverse counts include all twenty sites.

## Integer optima and learned paths

[finite_numbers.py](finite_numbers.py) checks the exact integer witnesses against the
direct merges in the [common matrix study](../inkling_warp_v11/radius/README.md).
Each of the four pooled comparisons remaining after the radius bound covers
thirteen projections. The layer exception counts are descriptive.
The [training comparison](../inkling_warp_v11/phase_path/PLAN.md) fixes the
selected function on generated inputs and compares it with the strongest
of the compact alternatives separately for each real adapter. The three
related releases count as a single publisher in its geometric ratios.

## A dense plane

[plane_numbers.py](plane_numbers.py) recomputes the errors from the thirteen
[site records](../inkling_warp_v11/phase_plane/measured/) for each
release and checks the earlier paired optima or lower bounds. Ratios of
changes in row lengths use downward bounds for addition and upward
bounds for rotation before display rounding. The full direction supplies
the actual rounded LoRA displacement. The compact controls use the same
field fit, with an additional storage allowance for the wider one.

## Recovery from binary16 words

[native_phase_numbers.py](native_phase_numbers.py) verifies the matrix
hashes, source multiplicities and cost comparisons against the
[per-row certificates](../inkling_warp_v11/native_phase/measured).
The separate verifier in that study checks the polynomial counts.
The external sizes sum the bit streams padded once per matrix.
Install and undo require preflight, writing, and verification. The
worst-case word count concerns all starts with the same rounded result.
The empirical count concerns the particular measured starts.

The same script recomputes [physical perturbations](../inkling_warp_v11/native_energy/TABLES.md)
from exact integer sums on 16 query matrices, 18 public output matrices
and eight local output matrices. The percentages are reductions of
pooled squared error relative to ordinary merging within each group.

## Equivalent rank coordinates

[gauge_numbers.py](gauge_numbers.py) recomputes the full mixed-radix
bit count, the single-site and pooled capacity tests and wall times
from the [site and operation digests](../inkling_warp_v11/native_gauge/measured).
The [bound](../inkling_warp_v11/native_gauge/PROOF.md) assumes that a
fixed invertible linear change and its inverse transpose can be used
on every possible finite vector. Dyadic rescaling of specific factors
does not meet that premise.

## Joint recovery and limits of calibration

[joint_numbers.py](joint_numbers.py) sums losses, times and storage
over [120 separate installations per code](../inkling_warp_v11/native_joint/measured).
It checks exported factors against their release digests alongside the
pre-merge word, ordinary merge and BF16 cast hashes. Error ratios use
pooled sums of squared error divided before taking the square root.

The same script joins the [two recurrent fits](../inkling_warp_v11/duel/TABLES.md)
with the [separately verified upper bounds](../inkling_warp_v11/frontier/verified.json).
The declared offset uses only fitting scores and the known class balance.
The bound has access to all validation labels and both score vectors.
It is a finite statement about those margins, with no claim of transfer.

[resident_numbers.py](resident_numbers.py) pairs the [300 CPU calls](../inkling_warp_v11/resident/receipts/trace.jsonl)
by request and checks all 100 installed states against independently
constructed hashes. The [protocol](../inkling_warp_v11/resident/PLAN.md)
charges the audit only to the writer. The alternative accounting also
charges both read-only branches for their actual verification work.
The [half-precision replay](../inkling_warp_v11/resident/receipts/half.json)
has no language-model accuracy measurement.

## Finite constraints and physical movement

[motion_numbers.py](motion_numbers.py) checks the two-site [integer length receipts](../inkling_warp_v11/phase_sphere/verdict.json), the [three-adapter state chain](../inkling_warp_v11/native_library/verdict.json), the [capacity bound](../inkling_warp_v11/phase_capacity/PROOF.md) and the [shorter frame lengths](../inkling_warp_v11/factor_entropy/verdict.json). The 0.216% statement rounds the greatest certified excess upward. The denominator is a lower bound, including a conservative rounding allowance. A direct repair can have lower error and the same length. Its inversion failures refer to the tested inverse only.

The [finite block audit](../inkling_warp_v11/phase_rate/PROOF.md) counts moves, independent of prompt quality. The [unrestricted scalar audit](../inkling_warp_v11/phase_bank/RELAX_RESULT.md) enumerates systematic generators up to column ordering. Both count uniform payloads. Observed adapter streams need not have that distribution.

[parity_numbers.py](parity_numbers.py) checks the exact savings against the [bound for arbitrary parity classes](../inkling_warp_v11/phase_nonlinear/bounds.json). Its two enumeration scripts are checked separately. This compares two ways to observe the very same starting positions, with one allowed movement per pair. No result on a different distribution follows automatically.
[experiment_numbers.py](experiment_numbers.py) traces the movement ranges to the [corrected allocation checks](../inkling_warp_v11/phase_bank/grade_sizes.py) and all 70 transitions. The grader keeps the earlier 52,441,255-byte and current 49,893,544-byte streams separate. The finite optima and competing profile totals are independently recounted in [phase_four](../inkling_warp_v11/phase_four/REPLAY.md). [phase_prices](../inkling_warp_v11/phase_prices/README.md) allows choices based on actual starts. [phase_shell](../inkling_warp_v11/phase_shell/REPLAY.md) checks all finite orbits and records the row-state histogram without retaining the weights.

[many_numbers.py](many_numbers.py) connects the [complete multiplication tables](../inkling_warp_v11/phase_groups/REPLAY.md) to the [four public numerical programs](../inkling_warp_v11/phase_fourth/README.md). All 15 shift averages use exact counts of the occupied cell patterns. The [follow-up source read](../inkling_warp_v11/phase_many/zero.json) independently accounted for 12 changed signs of zero at nine projections. The original rejected comparison remains available.

## Guide to the main comparisons

Section 6.4 reuses the paired table, selector and decision fork checked for Appendix A. Section 6.8 takes the binding comparison from C.6 and the three raw medians from the individual [resident timing records](../inkling_warp_v11/resident/receipts/trace.jsonl) used in E.1. E.2 and E.9 cover the complete public adapters and the length constraint. Their starting states, measured quantities and denominators differ.

[change_numbers.py](change_numbers.py) checks Section 6.8 and Appendix G against the [15 comparisons](../inkling_warp_v11/head_to_head/primary/TABLES.md) and [audit of score movements](../inkling_warp_v11/phase_margin/TABLES.md). The [reader fix](../inkling_warp_v11/head_to_head/READER.md) joins the public labels by group, split and identifier. No model procedure or original question changed.

[live_numbers.py](live_numbers.py) checks Appendix H against the [original decision rule](../inkling_warp_v11/loop_decision/observed/verdict.json), its [post hoc constraint](../inkling_warp_v11/loop_decision/conditional.json) and a [separate numerical deployment](../inkling_warp_v11/native_live/observed/verdict.json). The first uses a row-quantized base, the second binary16. The scorer checks both byte and logit replay and separates first actions from later teacher-forced positions.

[phase_numbers.py](phase_numbers.py) reads the full [library](../inkling_warp_v11/phase_fleet/verdict.json), [movement bound](../inkling_warp_v11/phase_fit/verdict.json), [generated projections](../inkling_warp_v11/phase_channel/decision.json) and [restricted positions](../inkling_warp_v11/phase_protect/rates.json) for H.3–4. H.5–6 separate the [repeated development result](../inkling_warp_v11/phase_head/agreement.json) from the [new contributor test](../inkling_warp_v11/phase_transfer/verdict.json). The [external source credit](../inkling_warp_v11/phase_transfer/CORRECTION.md) corrects the original citation. H.7 checks [basis choice](../inkling_warp_v11/phase_pivot/verdict.json) separately from [exact coupling and loss of reach](../inkling_warp_v11/phase_pencil/verdict.json).

[contrast_numbers.py](contrast_numbers.py) checks Appendix I against the public LoRA and bounded-turn scores, the independently checked original matrix domain, and the two generated execution records. Recompute each in the named folder with bash verify.sh. The eligibility check uses [verify_domain.sh](../inkling_warp_v12/response/verify_domain.sh) and requires the provisioned checkpoint for full reproduction.

[language_numbers.py](language_numbers.py) checks Section 6.9 and Appendix J against [full public adapters](../inkling_warp_v12/languages/language-qualification.json), [native scores](../inkling_warp_v12/generation/audit.json), [ranks](../inkling_warp_v12/generation/geometry.json), [layout bounds](../inkling_warp_v12/span/summary.json), [learned labels](../inkling_warp_v12/cells/summary.json), [CPU switching](../inkling_warp_v12/gqa_cpu/verdict-gqa.json) and [hybrid replies](../inkling_warp_v12/hybrid/hybrid-outcome.json). The functional comparison was on development inputs. A separate fixed translator recovered all eight from the base. Neither the optimized CPU transition nor the software deployment establishes a speed advantage over resident adapters.

[boundary_numbers.py](boundary_numbers.py) checks the range argument and the effect of changing precision against the [extreme moves](../inkling_warp_v12/stress/trials.json), [bounds](../inkling_warp_v12/range/verdict.json), [carried bits](../inkling_warp_v12/carry/verdict.json), [direct rendering](../inkling_warp_v12/carry/controls.json) and [compact fits](../inkling_warp_v12/micro/micro-judgment.json). The second rendering comparison followed inspection of the first.

[followup_numbers.py](followup_numbers.py) checks J.9 against [per-program numerical error](../inkling_warp_v12/precision/precision-verdict.json) and [CPU transitions](../inkling_warp_v12/residue_cpu/verdict.json). K.1 uses the [original fits](../inkling_warp_v12/workflows/policies-verdict.json), [answer tree](../inkling_warp_v12/decisions/trie.json) and [changed loss](../inkling_warp_v12/decisions/decision-verdict.json). K.2 uses [two-code counts](../inkling_warp_v12/dispatch/reported.json) and the [typed-call comparison](../inkling_warp_v12/slot_calls/veto.json). Rebuild the last comparison with `bash verify.sh --outside` in that directory. [Replay instructions](../inkling_warp_v12/slot_calls/REPLAY.md) distinguish held-out answer digests, the development data and the reserved partition.

In Appendix L, [followup_numbers.py](followup_numbers.py) reconstructs the conditional minimum field size from the [multiplicities](../inkling_warp_v12/recovery_cost/sizes.json). It compares with the [ordinary merge](../inkling_warp_v12/float_merge/summary.json) and [two-byte replay](../inkling_warp_v12/narrow_merge/summary.json). These are 15 subsets of the same four adapters on the same three matrices. The argument assumes no additional source information and a fixed length for this output. It gives no lower bound for a method that changes the active output or can consult external data.

Appendix L.3 counts incorrect final words and removals from [the arithmetic trajectories](../inkling_warp_v12/stack_drift/measured.json). The number trace recomputes the counts across layers and the effects of a final conversion to BF16.

Appendix L.4 checks the [twelve row refusals](../inkling_warp_v12/integer_bridge/refused.json), [block preimages and numerical errors](../inkling_warp_v12/integer_bridge/grouped.json), [owner receipts](../inkling_warp_v12/integer_bridge/checked-mac.json) and [recount](../inkling_warp_v12/integer_bridge/audited.json). A valid return means equality at the BF16 endpoint. The integer grid and active FP16 arrays have different values.

Appendix L.5 reads the [ordered maps](../inkling_warp_v12/integer_complex/numerical.json), [preimages](../inkling_warp_v12/inactive_heads/expected.json) and [independent matrix products](../inkling_warp_v12/inactive_heads/arm.json). The two readers agreed after removing one reserved bit from passive BF16 words. The [proof](../inkling_warp_v12/inactive_heads/PROOF.md) fixes the alphabet, observed grid and common address partition. The first side preflight rejected partial bytes. The [rerun](../inkling_warp_v12/inactive_heads/README.md) kept the direct targets unchanged.

Appendix K.3 and Section 6.9 use [call_numbers.py](call_numbers.py) to check the [generation recount](../inkling_warp_v12/slot_calls/audit.json) and [paired decomposition](../inkling_warp_v12/call_parts/decomposition.json). The [interruption record](../inkling_warp_v12/slot_calls/INTERRUPTION.md) explains why generation and fitting ran in separate processes. All 14 fitting pins survived the restart. The 128 calls were development data and no compact comparison ran. Run the [full verifier](../inkling_warp_v12/slot_calls/verify.sh) and the [error analysis](../inkling_warp_v12/call_parts/verify.sh) in their respective directories.

Appendix K.4 uses the [token replay](../inkling_warp_v12/call_gradients/verdict.json) and [all 360 matrices](../inkling_warp_v12/call_sites/verdict.json). Run `bash ../inkling_warp_v12/call_sites/verify.sh` to check the archived singular values, query and key counts and gradient decomposition. The [JSON comparison repair](../inkling_warp_v12/call_gradients/INTERRUPTION.md) left the model and thresholds intact. The two measurements were defined after the initial spectrum was observed. They use fitting data only.

Appendix L.6 and Section 6.9 use [service_numbers.py](service_numbers.py), the [CPU timing series](../inkling_warp_v12/inactive_heads/CPU.md) and the [resident model audit](../inkling_warp_v12/phase_service/audit.json). Run `bash ../inkling_warp_v12/phase_service/verify.sh` to recompute the decision from public grade records after the [initial commitments](https://github.com/clocksmith/gamma/commit/36b7eabc0708b1411f8c3e15a8a3dcfdbc3d6461). Private token IDs are needed to repeat the interpretation. Product qualification is documented [separately](../inkling_warp_v12/two_byte/QUALIFICATION.md).

Appendix L.7 uses [service_numbers.py](service_numbers.py) to recompute the three median durations and count qualifying rounds from all 32 [timing records](../inkling_warp_v12/head_service/head-session/). Run `bash ../inkling_warp_v12/head_service/reproduce.sh` for the SHA-256 checks, the [original rejection and corrected baseline](../inkling_warp_v12/head_service/CORRECTION.md), retention and the [conditional time calculation](../inkling_warp_v12/head_service/SCOPE.md). The generation digests preceded grading. The [two-byte reference](../inkling_warp_v12/head_service/admission.json) preceded the run. Its substitution for the rank reader's digest in the auditor followed the failed check. No decision threshold or measurement changed.

Appendix M and Section 6.9 use [transfer_numbers.py](transfer_numbers.py). [All ST14 results](../inkling_warp_v14/TABLES.md) can be reconstructed with `bash ../inkling_warp_v14/verify.sh`. This checks the stored packet bytes, the [function scores](../inkling_warp_v14/receipts/) and saved syntax trees, the initialization and selection records, teacher masks, switch hashes, and archived comparisons. The [reproduction guide](../inkling_warp_v14/REPLAY.md) distinguishes the private inputs needed to repeat generation from the public evidence. The [removal comparison](../inkling_warp_v14/COVERAGE.md) and [five-seed check](../inkling_warp_v14/STABILITY.md) followed the initial results. The rescaling calculation was retrospective.

Appendix M.4 and the abstract use the [direct fit records](../inkling_warp_v14/receipts/direct.jsonl), [stored instructions](../inkling_warp_v14/task_packets/) and [rank-one grades](../inkling_warp_v14/receipts/direct_rank1.score.json). The [direct protocol](../inkling_warp_v14/DIRECT.md) followed the first development comparison. The reserved cases never entered selection, generation or grading.

Appendix M.5 uses the [archived four-task scores and paired vocabulary changes](../inkling_warp_v14/receipts/calls.json) and [ten factual interventions](../inkling_warp_v14/receipts/vocabulary.jsonl). The original [development verdict](../inkling_warp_v13/st13c/ST13C_STAGE1_VERDICT.md) associated both lost answers with a layer-23 value update. The new comparison isolates what happened when that update acted alone or was left out. The five-site additive replay kept an explicit copy of the original matrices.
