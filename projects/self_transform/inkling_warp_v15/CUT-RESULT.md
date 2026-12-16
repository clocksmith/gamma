# Partial verification can preserve the answer while changing the state

**All 14 shortened executions kept the same greedy decisions, yet ten disagreed with the direct run on both KV and convolution bytes.** Every mismatch occurred when keeping one token. Keeping two of three matched exactly on the tested base and specialist runs. The [exact replacement requirement](CUT.md) blocks a general substitution for Doppler's replay.

[GPU comparison](CUT-TABLE.md) · [Physical events](receipts/splice01/events.jsonl) · [Byte simulation](receipts/splice01/check) · [Service checks](receipts/splice01/guard)

## Isolating the failure

The short histories begin from the same twelve-token prompt. Changing **only rejected tokens** left every measured score and state identical. Keeping one after a call of width two also matched keeping one after width three. Both disagreed with calling width one directly. The retained output score digests already differed before the following token. The repair copies history buffers, leaving the returned score rows alone. Reassembling the history differently cannot by itself reconcile those scores. A change in arithmetic with call width is consistent with these observations. No single kernel was isolated.

Four two-of-three cuts, two different suffixes under each program condition, reproduced direct KV, convolution bytes, retained score vectors, next logits and extended state. This is one prefix. It does not establish equivalence elsewhere. A controlled exception after shortening restored the complete live prefix. Three additional executions after removing the specialist matched their initial base references. The prior simulation on both machines covered 700 small configurations and 2,290 wraps. The physical trial did not reach a ring wrap.

The measured middle two cut costs were 3.046 and 3.145 ms including synchronization, with an 18,432 B temporary buffer, the existing convolution shadow and the ordinary row journal. No end-to-end advantage follows. No deployment or change to the shared Doppler checkout.

## Would choosing better drafts help?

The separate [draft comparison](DRAFT-TABLE.md) used the [previously recorded continuations](DEVICE-RESULT.md). Even granting a free, exact partial commit, resolving text ties by expert overlap reduced modeled calls by only 0.98% and 2.00% over the best conventional text strategy at flat prices. With two and three input calls costing 1.5 and 2, ordinary greedy generation was cheaper than the proposed method. Both miss the [five-percent requirement](DRAFT.md). Stop this tie breaker. These estimates assume the observed continuations remain valid and omit storage, prediction and commit time. They are favorable to the candidate.

## Recount

The frozen reader grouped by the logged attachment alone. Both the original and reset phases legitimately log base. That produced six records where the reader expected three. [The corrected reader](gpu/cut_replay.py) partitions the original 21 records by the actual attach and detach events, checks phase and variant order, and also compares width two against width three. Neither the worker nor the criterion changed. Check CUT-RESULT.sha256 and run `python3 -B gpu/cut_replay.py splice01` and `python3 -B gpu/draft_report.py device01`. No reserve data.
