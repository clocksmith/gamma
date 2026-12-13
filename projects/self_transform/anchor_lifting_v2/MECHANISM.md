# What the packet actually changes

The sender and receiver share an unchanged checkpoint, tokenizer and decoder.
Instead of transmitting two dense vectors, a packet describes where the
receiver can regenerate them. It contains the tokenized support, a position,
the wanted token and its strongest competitor. This exposes the support text
to the receiver. It is inappropriate for examples that cannot be shared.

For each support, take the MLP activation entering the down projection at
the prediction position. Normalize it to make a key. Subtract the competitor's
output row from the wanted row, multiply by the final RMS gain and normalize.
Sum the four outer products, normalize the matrix and compare no intervention
with ±0.12 times that direction. Score the three choices by target NLL on
the four supports. Every test generation starts fresh without a supplied
answer. The proxy omits the state-dependent part of the RMS derivative.
It never needs a target activation from the future or a backward pass.

## What caused the old synthetic failures?

The original [v1 receipt](../inkling_activation_ridge_v1/qualification.json)
is intact. Both examples change outcome after changing the intervention.

| Constructed example | v1 margin | v2 margin | v2 bytes | Change |
|---|---:|---:|---:|---|
| Single-entry correction | −25 | +64 | 80 | One direct coordinate replaces 72 spread-out Walsh components |
| Reversed downstream sign | −166 | +156 | 116 | Probe both polarities on support before locking seven entries |

In the original fixtures the support and test operators are identical.
Moving the sign choice to support is useful precisely because the sign
transfers in that construction. The fourth example in v1 was a diagnostic
support. No past test result was invalidated by query leakage.

The [new planted controls](first/hybrid.json) have separate support and
query probes. All 16 sparse, 16 Walsh and 16 mixed cases passed with exact
restoration in 98, 80 and 104 bytes respectively. These are constructed
from the dictionary itself and supply the intended matrix. They cannot
measure language-model credit assignment.

## Why restoring an earlier layer matters

At an edited layer, the input key is a function of earlier layers. During
application, changing layer 23 first lets that key see the original layer
22. To undo, restore layer 22 first. This regenerates the original layer
23 key. Output directions use only immutable rows and gain. Using a final
hidden state here could make subtraction depend on the very change it is
trying to reverse.

The [two-program qualification](first/stack.json) uses two 90-byte packets
on the actual 0.8B checkpoint. The four states (base, A, B and both) have
distinct SHA-256 digests on **each** layer. Both orders give the same
joint state. The implemented removal clears all active programs upward and
rebuilds survivors downward. Removing A from AB took six prefix evaluations
and 0.71 s in the recorded run. No stored activation or dense undo delta
was used. The resulting weights match standalone B. This measures exact
restoration on this runtime. It does not establish that stacked skills work.

[Reconstruction audit](first/reconstruction.json) · [Reproduction and memory accounting](REPLAY.md)
