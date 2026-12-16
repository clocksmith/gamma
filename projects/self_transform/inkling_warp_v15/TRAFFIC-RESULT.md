# Earlier requests predict which expert rows to keep

**Using expert counts from previous requests reduced simulated uploads by 8.68% and 8.88% against the best within-request control.** This clears the five-percent traffic screen on both compact specialists. The simulation gives arbitrary placement for free. The proposed physical layout policy and the early forecast each failed their own screens. No elapsed-time or specialization advantage is established.

[Physical source](DEVICE-RESULT.md) · [Flexible arena results](RESIDENCY-TABLE.md) · [Addressable layouts](SLOTS-TABLE.md) · [Forecast results](FORECAST-TABLE.md)

## Three different comparisons

* [Placement limit](RESIDENCY.md). The simulator reconstructed the measured cold and uploaded bytes for all 48 requests. At the same data capacity, retaining frequently used pieces based on preceding requests reduced 331.683 GB to 302.878 GB for fresh, and 330.070 GB to 300.746 GB for timed. All current-request caches started empty. Four examples gained only 4.48%. An oracle with future knowledge could save 22.80% and 22.48% for the two compact programs over the within-request control. It can store individual parts of expert rows. No such layout was assumed executable with the existing shader.
* [Joint addresses](SLOTS.md). The candidate allocating more addresses to four-bit weights and dividing decayed counts by time until a possible read used **13.98% and 14.90% more** traffic than previous-request counts in the flexible arena. Even against a concrete balanced layout with ordinary decay it lost by 3.96% and 4.57%. Retire the proposed wide-clock policy. Preserve the 85 + 85 address construction. The simulated identity checks cover all four fields for every selected ID. They do not measure mapping overhead or GPU behavior.
* [Anticipating a load](FORECAST.md). The first six layers predicted the demand after 36 recurrent visits somewhat better than the best ordinary control. Only 31.25% and 30.56% of speculative bytes were useful, versus a required 75%. Improvements over ordinary methods amounted to just 2.25% and 1.10% of cold decode demand. Close this forecast before implementing any speculative transfer.

## What survives

Frequency persisting between requests is the one surviving idea. The traces cannot tell whether this reflects a particular specialist, a recurring output language or ordinary model traffic. A stronger comparison would fit counts from earlier examples only, swap those counts across the two specialists, give ordinary caching the same history and measure actual movement on a joint address layout. Charge metadata, profile construction, misses, rewrites, bindings and cleanup. Do not pool live users' histories to get a better cache.

Reproduce with TRAFFIC-RESULT.sha256 and the three commands in verify.sh. Aggregate rows stay in [residency](receipts/device01.residency.json), [slots](receipts/device01.slots.json) and [forecast](receipts/device01.forecast.json). Each is linked by its order hash to a recorded device query. The raw private ID streams are needed to regenerate those aggregates. No reserve data or model fitting was used.
