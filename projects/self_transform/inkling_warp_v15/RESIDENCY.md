# How much copying could a specialist possibly avoid?

**Before building a special cache for each program, compare its best possible traffic with a shared, ordinary replacement policy.** Use the outer expert choices from [unforced GPU generation](DEVICE.md). Do not rerun model inference, vary the answers, or charge the resulting difference as a time saving.

## Capacity

The 12 outer layers span eight four-bit banks and four eight-bit banks. An expert has a gate/up part and a down part with the same size ratio in both formats. Together the weights occupy 3,981,312 bytes in four-bit and twice that in eight-bit. The two scales take 248,832 bytes in eight-bit and twice that in four-bit. Divide each pair of arenas into 256 equal units per pair to match the measured 1,082,916,864 data bytes. Layer order is 0 through 5 then 18 through 23 per call. A call needs every distinct ID chosen in that layer and chunk. Start with no outer data on device for each request, as in DEVICE.

Require exact reconstruction of **both** cold and current totals for each of 48 requests from the private ID records. The former reloads every required row at each call. The latter uses canonical slots and invalidates a whole row for a single lost half. Verify every original GPU order digest. A miss in any check ends the comparison.

## Alternatives fixed before collecting the requests

Grant all simulated policies inexpensive arbitrary addressing in each arena. Let them keep or reload a half independently. This is an advantageous relaxation. An implementation would pay for address translation, more complicated kernels and any extra buffering. All policies must hold the entire current selection simultaneously. Cache hits are free. No compression or recomputation.

* **LRU** evicts the units used least recently.
* **Local counts** evicts the least frequently selected units so far in the current request, counted once per call.
* **Prior counts** prefers the highest counts across all completed earlier requests to the same program in the original order. Treat this table as a 1,536-entry prior, one counter per expert from the outer layers. At 32 bits that is 6,144 extra bytes per program. No claim that a program plus this policy fits a specialist budget.
* **Oracle** has advance knowledge of every selection in the request. Evict eligible units with farthest next use. For equal units this minimizes misses. If an alternative drops a sooner unit, exchange the two retained choices until their first use. The sooner unit's hit can pay for restoring the other one, with no extra transfer. Treat required units as pinned throughout each call. Apply this exchange separately to the two independent arenas.

Break frequency ties by recency and remaining ties by unit ID. Use the cheapest total of the implemented policy, LRU and local counts for each program as the conventional control. The flexible simulations are controls for planning only. Use aggregate bytes across all 16 requests per arm. If prior counts save less than 5% against that control for either compact specialist, discard this specific predictor. If even the oracle fails that threshold, stop learning replacement for this workload. A favorable screen would merit a stronger dynamic policy and physical test. It cannot establish an end-to-end advantage, learned task capability, or the value of editing weights.

## Recount

Check RESIDENCY.sha256 and DEVICE.sha256. Run `python3 -B gpu/residency.py PRIVATE_RUN` for the traffic counts. Keep ID readbacks private and save the 48 aggregate records as receipts/RUN.residency.json. Use `python3 -B gpu/residency_report.py RUN` for the table. Check the small-instance oracle by comparing to a full dynamic program before interpreting results. No prompts, keys, reserves or device access are required by this analyzer.
