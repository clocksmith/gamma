# Nonlinear layer folding in Inkling 2 Mini

**Can Inkling learn a reversible change to how nonlinear operations compose
so that two separately taught skills can solve one unfamiliar request together?**
A second possible win is equal quality at lower full cost. A fold could add
computation to gain a capability, or remove work while preserving one.

The [owner's topology question](GOALS.md#current-owner-priority-2026-12-18)
covers folding within a layer, across layers and diagonally. In the owner's
words, folding the middle layers horizontally means mixing the layer's own
mixture-of-experts buffers, and folding across the net means skipping
layers. The owner is testing different combinations of reusing the layers.
The other examples below are hypotheses for [G4](GOALS.md#g4-specialization). They leave the
frozen studies and [current evidence at Rung 2](GOALS.md#where-the-evidence-stands)
unchanged.

## What could change inside the network?

Describe each endpoint by layer, operation, feature subspace and, for a
repeated layer, pass. Draw the dependencies before and after the change.
Identify what gets computed, which signals meet before a nonlinearity and
what information each must preserve. These possibilities can overlap.

| Form | Example of a change to test |
| --- | --- |
| Within a layer (horizontal) | Mix the layer's own mixture-of-experts buffers, the owner's example. Or let one feature group alter the gate of another before the layer combines their outputs. Measure whether the interaction depends on both inputs. |
| Across layers | Skip layers or reuse them in a different combination, the owner's example. Or replace a span with a learned nonlinear operator, or reconnect an intermediate feature to a later operation. Account for every residual and message the rest of the model still uses. |
| Across passes | Change how an earlier visit supplies evidence to a later visit of the same block while keeping its stored weights fixed. |
| Diagonal | Couple different sites along more than one axis. For example, save a projection from layer 7 on pass 1 and use it directly in a different feature group at layer 14 on pass 3. |
| Compound | Combine independently learned folds that share an intermediate state. Compare both orders and test how removing one changes the other. |

The [CPU implementation](inkling_cpu_v1/cpu.py#L205-L237) makes 48 block
calls using 24 stored blocks. Blocks 6 through 17 run three times. Each later
pass restarts from a common anchor and [gates](inkling_cpu_v1/cpu.py#L139-L147)
mixtures of states from the preceding pass into Q, K, V and the MLP. The
diagonal example adds a direct path from pass 1 to pass 3. Charge the
retained projection and its lifetime. Keep token causality intact.

Each block [scores 128 experts, runs the top eight and adds their outputs](inkling_cpu_v1/cpu.py#L96-L132)
with weights that sum to eight. Our reading of the horizontal example is
a change to which experts enter that sum, how they are weighted or how
their outputs combine. The owner has not defined it further.

One possible coupling takes a source state `s` and a destination input `u`
and feeds `u + U((V s) * sigmoid(G u))` to the destination nonlinearity.
Here `*` is elementwise multiplication. Compare with the link disabled,
a linear link, an equally sized local transformation and a shuffled source.
If shuffling works just as well, the evidence for this particular source
is weak. A different fold might absorb an entire nonlinear span. A single
matrix generally cannot reproduce `W2 phi(W1 x)` for every input when
`phi` is nonlinear. State which behavior the replacement must preserve
and on what inputs, then test that claim separately from exact undo.

## Which claim does a result support?

Vary connectivity, weight transformation, strength and timing separately
and jointly. An edit can implement a new dependency. A schedule can expose
the same weights to different states. Skipping or reusing layers is a
fold. A skip that fails bounds that skip and leaves other folds open.
Routing a request down an existing path changes no composition, so it
cannot show that a fold caused a gain. Record who chose the change and
what they could see.

- [FQ01](inkling_warp_v11/fold/README.md) reversibly encodes weight words.
  Its [routing score](inkling_warp_v11/route/README.md) of 994/1,024 tied
  an equal-size external classifier. This tested an output representation.
- [Applying the edit on passes 1 and 3 at adjusted strength](inkling_warp_v15/VALUE-RESULT.md)
  moved Q/K/V edits from 15 to 16 correct functions and value-only edits
  from 15 to 9 on the same 16 reused cases. [All three passes ran](inkling_warp_v15/VISITS-RESULT.md).
  [Four examples](inkling_warp_v15/DEVICE-RESULT.md) also solved all 16.
- [Reversing one pass](inkling_warp_v15/WORD-RESULT.md) changed information
  flow but got 5/80 complete sentences against 6 for shuffled reading.
- The [angle predictor](inkling_warp_v15/SHORTCUT.md) reduced validation
  state error by 42.54% relative to exiting early. It [solved 0/16 functions](inkling_warp_v15/STATES-TABLE.md)
  against 4 for the best replacement and 15 at full depth.
- [Changing recurrent messages](inkling_warp_v15/EXCHANGE-RESULT.md) solved
  16/16 functions while preserving just 12/15 facts. Exact restoration
  after removal cannot protect an answer given while the change is active.
- [Narrowing the expert mixture](inkling_warp_v15/NARROW-RESULT.md) saved
  20.49% to 20.91% of GPU upload bytes across edits and examples. This
  measures traffic. A latency advantage needs a separate measurement.
- [One 3,160-byte change to the expert scores](inkling_warp_v15/BLEND-RESULT.md)
  solved 15/16 functions and kept all 15 facts. Applied only to which
  experts are chosen, or only to the weights of those already chosen, the
  same table produced no parsable function. Three [selection-only fits](inkling_warp_v15/ROUTER-RESULT.md)
  also solved 0/16.
- [A nonlinear link between passes](lora_function/RESULT.md#trained-on-the-task-612-bytes-of-translation-keeps-11-and-15-of-15-a-fold-does-not-beat-it)
  kept 28 of 30 repairs at 612 bytes, over two training runs. Plain
  translation kept 26, the same link without the curve 30, and the fold
  fed the wrong signal 29. [Asked for Python](lora_function/RESULT.md#translation-leaves-python-alone-and-the-linked-forms-do-not),
  the fold and the linear link each broke 10 of 28 answers and translation
  none. This bounds one fold on a job translation can already hold.
- On the [helper screen](helper_screen/RESULT.md), skipping the third pass
  lost 85 of 230 correct answers and skipping two lost 139. Both skips
  forced the answer.

Keep the [geometry and inverse arguments](inkling_warp_v15/GEOMETRY.md),
[proposals](ST_NEXT_ROADMAP.json) and [study decisions](inkling_warp_v15/ROADMAP.md)
distinct. Trace each mechanism by its operation and source. For example,
`M1` names an immutable anchor subspace in the proposal file and a serving
cost question in the study decisions.

## What predicting a representation can and cannot buy

[JEPA](https://arxiv.org/abs/2301.08243) learns by predicting the
representation of one part of an input from another part. A session
proposed borrowing that for Inkling's three visits. The owner has not
adopted it, and this section is our reading. A predicted state could do
three different jobs. The records settle the first for the predictors
tried, bound the second and have not tried the third.

| Job | Strongest record | Standing |
| --- | --- | --- |
| Stand in for a skipped visit | Four [fitted predictors](inkling_warp_v15/SHORTCUT-RESULT.md) of the third visit's states solved 0 to 4 of 16 functions against 15 at full depth. | Closed for those predictors and for mixtures of the two earlier states. |
| Decide whether to run a visit, or which visit's answer to keep | On the [helper screen](helper_screen/RESULT.md#checks-made-after-grading), choosing between the second and third answers with the key gets 281 of 480 against 230 for always taking the third. Four score rules got 209 to 219. | Bounded with the answer forced. Unmeasured with thinking allowed. |
| Supply the target when a fold is fitted | None. | Untested. The only job that bears on combining two skills. |

**Standing in for a visit.** The predictor that removed 48.31% of the
state error left by a two-visit exit solved no function. The one that
removed 0.55% solved four. On 959 tagged words [no mixture of the two earlier states](inkling_warp_v15/CELLS-RESULT.md)
could score above 644 with the original classifier inside its norm
bound, or 722 at any magnitude, against 748 for the real third visit.
Each word got its own coefficients, chosen with the answer in hand. That
bound covers
mixtures. A nonlinear predictor stays possible, and its own cost counts
against the twelve block calls it replaces. A smaller state error is
not a better answer, so score any such predictor on complete answers.

**Deciding about a visit.** With the answer forced, the third visit
repaired 136 second-visit misses and destroyed 51 correct answers. A
perfect chooser gains those 51 and nothing more. Cost sets a second
limit. Reading an answer after two visits runs 36 of the 48 block
calls, and 54 if the third visit then runs. A rule that needs the early
answer therefore saves block calls only when it stops on more than a
third of requests. The third visit [changed the choice on 324 of the 480 requests](helper_screen/RESULT.md#checks-made-after-grading),
so stopping leaves the answer alone on 156, just under a third. By our
arithmetic such a rule cannot come out ahead here. A predictor that
reads the state itself skips the six closing blocks, its one cost
advantage over a confidence rule. At best it saves 12 block calls on
those 156 requests, about 8% of all block calls. Agreement between the
first two visits did not mark the stable answers. Generated text
is less forgiving: [two of 16 functions survived](inkling_warp_v15/EXIT-RESULT.md)
a two-visit exit. None of this is measured with thinking allowed. That
test would compare a learned predictor with confidence and
answer-change rules on fresh work and charge for the predictor.

**Supplying a target for a fold.** This one is our proposal. Take a
first skill whose result a second skill needs, as in the
[test below](#a-test-that-separates-interference-from-composition).
Write each of its teaching requests twice, once with the result left to
work out and once with the result stated in the text. Fit the fold so
that on the first wording [the states one visit hands to the next](inkling_cpu_v1/cpu.py#L216-L225)
match what the unchanged model holds on the second wording. The fold is
then taught where to leave its result. This needs no solved joint
example and no key for the second skill.

Two outside results say why the visit matters. In the language models
studied, the first step of a two-step question [resolves in early layers and the second in later ones](https://arxiv.org/abs/2406.12775).
Patching a later state back into an earlier layer produced the right
answer in up to 66% of previously wrong cases. Inkling's second and
third visits already receive the preceding visit's states in every
block. Models fine-tuned on made-up facts [failed to compose two of them](https://arxiv.org/abs/2411.16353)
and could succeed when one fact was already known. So let the first
skill act on an earlier visit than the second and test the reverse
placement. Start with a taught skill feeding an ability Inkling
already has, then try two taught skills.

A win must beat the same fold fitted on answers alone at equal size,
rewriting the request in ordinary code, cached examples, and Inkling
[allowed to think](helper_screen/ADDED.md), which can carry the first
result through its thought. Shuffle the targets across requests as a
control. Drop the idea if answer-only fitting or shuffled targets do as
well on complete joint requests.

Three records caution against it. Closer states gave worse programs
above. [Sending one number per layer](inkling_warp_v15/CARRY-RESULT.md)
from one visit to the next solved no function, against five for the
same link inside a visit. [Two skills on separate visits](inkling_warp_v15/switch/RESULT.md)
still interfered through shared states and got 2 of 8 pairs. Which
states to match, whether one site is enough and what the extra forward
passes cost are open. The nearest prior work [moves a teacher's written reasoning into hidden states](https://arxiv.org/abs/2311.01460)
and [adds a representation objective to language-model fine-tuning](https://arxiv.org/abs/2509.14252).
The difference to establish here is a removable fold on a repeated
visit, with undo checked.

All three jobs are candidate mechanisms, not goals. Score each on the
interleaved job set against the best plain Inkling 2 mode, in the
[order the goals give](GOALS.md#current-owner-priority-2026-12-18).

## A test that separates interference from composition

[Two active skills](inkling_warp_v15/switch/RESULT.md) got 2/8 pairs of
separate requests against 7/8 for cached examples. Joint tasks also have
precedent. [Two weight programs](inkling_warp_v5/README.md#a-new-combination-tested-on-six-previously-unseen-pairs)
got 9/12 against 12/12 for code. [Summed adapters](inkling_warp_v12/workflows/README.md)
got 1/16 against 14/16 for examples, but one adapter got only 3/8 alone.

1. Teach A and B separately. Require both to qualify alone on held-out
   work. Report all failures to qualify. Test each again with both active
   in both installation orders.
2. Withhold solved joint examples. For instance, A decodes a mark into a
   class and B applies that class's quantity limit. Vary the mark and the
   quantity independently so either can change the correct answer. Include
   irrelevant changes that should leave it fixed. Compare with A alone,
   B alone, neither, explicit chaining outside the model, and Inkling
   allowed to think, where A's result can pass through the thought.
   Check whether disabling only the proposed coupling removes the joint
   gain.
3. Remove either skill. Compare the surviving program and model bytes with
   a fresh installation of the survivor. Preserve visible conversation,
   rebuild affected attention, convolution and recurrent state, and verify
   continuation and unrelated abilities. Undo the edit without assuming an
   inverse for the activations or commutativity of the edits.

Score complete requests against the [standard rivals](INTENT.md#standard-rival-table)
and matched single changes. Keep [forced answers and effort zero](helper_screen/ADDED.md)
separate. Charge search, training, installation, inference, retained state,
consultation, verification, removal and replay. The [promotion requirements](INTENT.md#research-milestones-rung-3-vs-rung-4)
still apply across at least 20 interleaved jobs. For [G5](GOALS.md#g5-recursive-improvement),
isolate whether learning how to choose, combine or decline folds transfers
to unfamiliar jobs against frozen and reset strategies.
