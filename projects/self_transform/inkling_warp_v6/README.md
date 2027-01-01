# When choosing a different edit cannot add three correct answers

**The evolving strategy failed its frozen test.** It answered 46 of 48
customer messages correctly. The frozen strategy, unedited model and
two fitted readout adapters each answered 47. Four demonstrations scored
31. The editors made different selections in seven of the ten later
blocks. They disagreed on only one message. This is one ceiling-limited
stream. It cannot determine whether changing an editing strategy helps
when the model has substantial room to improve.

[Protocol](PROTOCOL.doc.jsonl) · [Decision and timing tables](TABLES.doc.jsonl) ·
[Order of evidence](sealing.doc.jsonl) · [Offline and GPU instructions](REPLAY.doc.jsonl)

## What changed

* Both editors kept fitting masks on fresh labeled supports. Only one
  kept revising its prior over strategies after block two. The base
  already scored 40/40 after the fork. Evolving scored 39/40.
* Before the fork every method missed the request to add chocolates
  to flowers. The customer mentioned an arrival window but did not
  ask about it. None of the nine signed-sum fits corrected that error.
* At block six, a customer said the truck was outside and asked the
  driver to use a ramp. Only the evolving editor of the two turned
  this into a delivery-status inquiry. It corrected no base mistakes.
* The four-shot prompt produced 17 false positives. Evolving beat this
  particular prompt by 15 (Holm p = 0.02051) and lost one message to each
  of the other six controls (adjusted p = 1). The sign flips are
  diagnostic on a history-dependent sequence. This does not establish
  general superiority over prompting.

## Three different limits

1. **Representation.** Sorting contributions to the raw margin shows
   that the one base mistake could be reversed with 17 targeted
   exchanges if its input and desired direction were known. Across
   messages the minimum required ranged from 1 to 38. This per-message
   calculation provides no learned mask.
2. **Fitting.** In the [label-free calculation](disagreement.json) the
   entire nine-choice menu could change only two answers relative to
   frozen, in two blocks. The frozen minimum gain was three. The raw
   block sign-flip probability was bounded below by 0.25. The set
   of fits could never clear either condition, even with perfect choice.
   These are bounds for the external calculation. After opening labels,
   even choosing separately per message capped accuracy at 47/48.
3. **Materialization.** All 96 device decisions agreed with their external
   signed sums. A 332-byte program swaps corresponding half words in
   two FP16 output rows. All 14 nonempty installs reversed to exact row
   hashes, with median verified undo 1.181 ms. Ten identity programs also
   passed. The reader can avoid physical edits altogether if the hidden
   vector and readout difference are available. This says nothing about
   edits upstream of the final hidden vector.

The strongest result is a way to rule out a selector advantage on a
particular menu before reading the labels. The bound is elementary. It
does not certify a superior method. [Derivation and byte accounting](MECHANISM.doc.jsonl).

## Decision

Retire this configuration. The next test should use separate development
policies with substantial zero-shot errors, an effective adaptation control
and enough disagreements among fitted alternatives. A decision near a
policy boundary that depends on two facts in the message is more useful
than another request to recognize a familiar intention. Use fresh cases
and a new freeze. Do not change the current test or tune on its labels.

## A development check for the next run

The original protocol did not check headroom on separate development
messages. That was a design mistake. After scoring, we wrote
[preflight.py](preflight.py) and replayed it using only the 48 support
decisions. The unedited model already got 45 right. The three errors
occurred in three blocks. Even a perfect replacement could not pass
the sign-flip criterion on those support blocks.

For a future run, collect a separate development stream first. Pipe
one JSON object per example with block, id, gold and answer into
`python3 preflight.py`. On the same 48-item design, require at least
three possible corrections and six blocks with errors before paying
for a full comparison. Each block with no errors has a nonpositive
gain against base. Holding the signs of the other r blocks fixed and
flipping any subset of nonpositive gains cannot reduce the total.
The inclusive p-value is therefore at least 2 to the power minus r.
With three such blocks its floor is 0.125. Passing this screen is only
a necessary condition on that development sample. It does not guarantee
power or predict the test labels. Never discard evaluation cases.

The [support replay](preflight.json) is retrospective and outside the
frozen primary study. The original scorer, criteria and verdict stand.
