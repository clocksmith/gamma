# Byte-matched readout diagnostic

The development hidden-feature comparator already scored 14/16 with
two losses on unrelated questions. Is a full-precision external vector
needed? This is an exploratory follow-up motivated by a seen result.
It adds no confirmation evidence. Keep the same signed pair differences
and support mean as the existing classifier. Discard magnitude and use
one bit per coefficient. Serialize the sign vector and the projected
mean once. Evaluate with no fallback or oracle routing on all messages
including the four arithmetic and factual probes. Compare answer changes,
not intermediate losses. No selection or adjustment after scores.

A 304-byte record contains a 4-byte version, a 4-byte manifest discriminator,
a binary32 threshold, 288 coefficient bytes and a four-byte checksum. The
decoder must be bound to the exact approved model by an external manifest
check. The abbreviated field does not authenticate a checkpoint. This
is a competing representation using the same number of bytes, not an
in-place edit. It requires the final hidden vector for every request.
