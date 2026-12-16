# Fourteen assistant requests need at least one new field

**Taking individual fields from 57 existing predictors repairs 11 of the 25 requests missing a complete, correct list.** The other 14 require a new name and value combination or another occurrence. On six, even the values are incomplete. Under the [decision made before the comparison](PIECES.md), prioritize new extraction.

[Table by domain](PIECES-TABLE.md) · [Counts per request](receipts/desk-pieces.json) · [Previous comparison](CATALOG-RESULT.md)

## Where choices could matter

An ideal chooser with all 128 reference answers could put together 102 complete requests by taking the action from one method and the entire ordered list from another. Allowing individual fields raises that ceiling to 113. Granting perfect field names as well raises it to 121. One request lacks a correct action. It already has the right fields available.

* The three prompt controls alone permit 85 complete calls from intact fields. The 54 predictors that require no answer generation permit 95. Neither set alone reaches the 80% ceiling in five domains. Together they allow it in six, with no room for a single further mistake in media or travel.
* On the 24 scheduling questions, picking individual fields would add six correct calls. On the 20 travel requests it adds none. Perfect names would help on three travel requests. The ceiling counts a repeated value only up to its largest multiplicity within any one answer.

The strongest actual single predictor still solves **59/128**. No chooser was trained, no tool was called and no blind data were used. These bounds do not pay for any of the predictors or tell a peer how to choose. The evidence is compatible with significant gains from *both* better extraction and knowing when to use a field.

## Replay

Two single-threaded runs on Mars took 30.43 and 30.87 seconds and emitted the same 11,394 bytes. They reused the hashed word states and decoded responses, including their original fitting and inference costs. The per-case records contain only identifiers, field counts and deficits. The multiplicity calculation agreed with exhaustive subset enumeration on 550 small examples, including repeated values under different names. Check PIECES-RESULT.sha256 and run python3 -B pieces_report.py to recount from public records.
