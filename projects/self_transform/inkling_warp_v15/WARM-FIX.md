# Preserve both measurements during a warm run

The initial [check](receipts/warmcheck/events.jsonl) stopped after the first 48 factual queries. Reading the prefix route hash finalized the running SHA-256 object, so the next suffix could not append its first IDs. The [guard](receipts/warmcheck/guard) released the lease. There was no completed prefix measurement or timed request.

Consume a copy of that hash. Keep the first full-logit digest in a local variable before resetting its array during cleanup. The second issue surfaced on inspection, before a completed request. A local exercise of the page recorder using synthetic device buffers applied 24 page callbacks, reading each partial digest twice at callbacks 12 and 24. Both matched direct running hashes.

After [WARM-WINDOW](WARM-WINDOW.md), build with python3 -B gpu/warm_repair.py PATH/doppler and compare to gpu/WARM-FIX.sha256. Use warm-fix-guard.mjs and the new label warm2check for the check. Require all original assertions before warm01. Keep the data, order, grade, budgets, exclusion rule and timing boundaries unchanged. The failed check is charged separately.
