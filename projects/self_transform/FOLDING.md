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

- On the [helper screen](helper_screen/RESULT.md), skipping the third pass
  lost 85 of 230 correct answers and skipping two lost 139. Both skips
  forced the answer.

**Predicting whether another pass helps.** A session proposed a test in the
spirit of [JEPA](https://arxiv.org/abs/2301.08243), which learns by
predicting a representation. From Inkling's state after one or two passes,
predict whether the next pass repairs a wrong answer. The owner has not
adopted it. The nearest results are above: closer state estimates solved
fewer functions, and [confidence rules for choosing between passes](helper_screen/RESULT.md#checks-made-after-grading)
scored below always taking the third. Both forced the answer. The untested
version compares a learned predictor with confidence and answer-change
rules on fresh work with thinking allowed, and charges for the predictor.

Keep the [geometry and inverse arguments](inkling_warp_v15/GEOMETRY.md),
[proposals](ST_NEXT_ROADMAP.json) and [study decisions](inkling_warp_v15/ROADMAP.md)
distinct. Trace each mechanism by its operation and source. For example,
`M1` names an immutable anchor subspace in the proposal file and a serving
cost question in the study decisions.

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
   B alone, neither, and explicit chaining outside the model. Check whether
   disabling only the proposed coupling removes the joint gain.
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
