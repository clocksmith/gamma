# Most failures occur after selecting the correct action

**The strongest new text control chose the right action on 100 of 128 requests but filled the complete call correctly on only 36.** There are 64 cases with a correct action and missing or wrong arguments. This leaves room for a specialist even when the broad domain is supplied externally. It provides no evidence that Inkling can fill the gap.

[Six-desk protocol and source credit](DESKS.md) · [Per-domain scores](DESKS-TABLE.md) · [Paired decisions](receipts/desk-text.json)

The 256-example classifier got 16/20 actions correct for media. Even the best of the three field rules completed just two calls there. For agenda it got 17/24 actions right and the best rule completed ten. Training with only 192 examples lowered overall complete performance to 31/128. The extra step of fitting adjacent-tag statistics did not help the aggregate result. The [previous 38/128 procedure](../inkling_warp_v12/slot_calls/OUTSIDE.md) used model features on a different information budget. Keep that stronger total visible. The new result cannot exclude other ordinary text extraction methods.

Both single-threaded runs on Mars produced byte-identical aggregate records. The new data file contains only fitting and validation targets and development prompt IDs grouped by desk. Full grading references stay on Mars. There is no new holdout, and no evaluation of a real tool invocation. The logical next comparison is between the catalog alone, representative examples and retrieval before attributing an effect to editing.

Check DESKS-RESULT.sha256 and run `python3 -B desk_index.py`. Reproducing the two fits uses the private source files described in DESKS.md.
