# Do the first six layers predict the last six before the middle runs?

There are 36 core calls between the two groups of outer experts in a token's execution. A useful forecast at the end of the prelude might allow a peer to get data ready during those calls. This is a different question from [retaining past experts](SLOTS.md). Check predictive information before writing any speculative transfer code.

## Experiment

Reassemble the actual sequence of positions from the [device records](DEVICE.md). Verify the token and expert hashes. For decode starting with the first generated input token, consider an idealized buffer holding the previous two positions' complete outer choices. Count missing rows separately in all twelve layers. This reference would take up to 1,098,842,112 B plus addresses. It is a simple comparison with fixed availability, independent of the actual GPU layout. Evaluate the opportunity excluding transfers already covered by this buffer.

Give each forecaster only the last 32 completed positions, current input token and its first six sets of expert IDs. In each of the six final layers allow up to four speculative loads of distinct missing rows seen at that layer in the window. All methods guess the same number. Weight by bytes and charge incorrect transfers in full. A packed window needs 3,072 B of expert IDs and 128 B of token IDs plus working scores. Speculating four rows per tail layer takes up to 167,215,104 B of extra transient row data. Those copies are additional to any hot bank. No rule can change an actual expert selection or mixture.

* **Prelude**, the candidate, takes the three earlier positions with the greatest summed membership overlap at the first six layers. Prefer newer ties. Give each one's tail selections one vote.
* **Token** votes from positions with the same input token. **Pair** requires agreement also on its predecessor, when in the window.
* **Previous** matches the entire previous outer signature against the positions preceding earlier candidates. Give a candidate weight two to the power of its predecessor's overlap divided by three, with a common factor removed. Use zero overlap when the predecessor is unavailable.
* **Frequency**, **recent** and **decay** vote from the full window, the last eight positions, and with a half-life of four positions respectively.
* Use decay and then lower row ID on all vote ties. A separate **oracle** can see every upcoming choice and can fetch four missing rows even if unseen.

No statistics pass between requests. Sum correctly anticipated bytes over all sixteen requests per arm. For **each compact specialist** require at least 75% useful speculative bytes and a gain over the best of the six controls worth at least 5% of all twelve layers' cold decode bytes. Otherwise close this forecast. This generous opportunity screen ignores prefill time and assumes correct transfers could be entirely hidden. A future physical test must first account for the best ordinary cache, competition for memory bandwidth, late reads and host synchronization. No speed or novelty claim follows from successful prediction alone.

Check FORECAST.sha256. Run `python3 -B gpu/forecast.py PRIVATE_RUN` on the completed device folder and save only the counts and order digests to receipts/RUN.forecast.json. Run `python3 -B gpu/forecast_report.py RUN` to reconstruct the table. This diagnostic reads only the new open development traces. No reserve or reference answers.
