# Can binary parity recover the same three programs?

For the [observed 52,441,117-byte numerical stream](../native_library/TABLES.doc.jsonl), looking at one pair at a time understates what a parity decoder can do. Three pairs together carry **four bits**, although each pair alone carries at most one. The construction and small-instance proof give 16 messages for every starting triple. This is optimal for the specified observations. Even with no headers, no origin data and all pairs available, those blocks give at most 51,904,512 bytes. That falls short by **536,605 bytes**.

The argument considers any decoder of the two final parity bits of each pair. One step can change either parity or neither. The decoder must work for every starting pattern. A counting recurrence rules out independent blocks with up to **seven** pairs producing whole binary outputs. With arbitrary labels packed together it rules out up to **five**. A bound above a target size is inconclusive. Much longer blocks, different encodings and other observations remain open. There is no lower bound here on compressing the releases.

The three-valued conditional phase observes more than parity. It stores the same stream with one coordinate step per pair at most. The control that permits both axes to change also fits and has smaller squared error. The mathematical result separates information available to a decoder under a specified movement constraint. It does not establish that complex arithmetic is required or that the delivered weights make better decisions.

[Locked comparison](PLAN.doc.jsonl) · [Proof](PROOF.doc.jsonl) · [Bounds and site counts](TABLES.doc.jsonl) · [Finite constructions](capacities.json) · [Numerical audit](result.json)

Run **bash verify.sh** to regenerate the bounds and exact code-size comparison in a full checkout with Python and shasum. It also rechecks the prior state measurements. For the underlying tensor procedure see [the bank replay](../native_library/REPLAY.doc.jsonl).
