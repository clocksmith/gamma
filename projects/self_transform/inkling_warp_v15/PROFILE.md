# Does it matter which specialist generated a placement profile?

**Earlier requests saved simulated bytes on flexible storage. Test whether that saving depends on the identity of the program and survives one shared address across the four expert fields.** This is a new hypothesis after inspecting [the aggregate traces](TRAFFIC-RESULT.md). The split repurposes known development data. It cannot confer a rung.

## An instruction with 1,536 priorities

Fit one byte per expert in the twelve outer layers. Measure the fraction of a layer's calls that request an expert at least once. Multiply by 255 and round to nearest, rounding halves up. Use only the first eight requests for each arm in their original order. Keep the eight later requests for simulation. Keep the [balanced 85 + 85 layout](SLOTS.md), an empty data arena at the start of each request, original sizes, overflow rule, recency for ties and all four field checks. Rank eligible eviction candidates by increasing priority. Charge every address rewrite at four bytes. The raw table is 1,536 B, before format or integrity metadata and additional to any specialist bytes. The prior is extra information. No claim that the original packet and all variants fit together in 16 KiB.

The candidate **program** blends three parts of the byte priority from width-one calls and one part of the priority from other calls, rounding again. Prompt tails of length one count as width one. The question is whether putting additional weight on uses when storage is less crowded is better than simply counting all calls.

| Control | Measurement source |
|---|---|
| local, decay | Original within-request frequency and decayed frequency |
| own, ownByte | Earlier requests under this specialist, full counts and quantized frequencies |
| other | The other attention program, or fresh for demonstrations |
| prompt | The four-example condition |
| both, joint | Both compact programs pooled or all three arms pooled |
| answer, prefill | Only width one or only larger widths under this program |

Require a five-percent reduction in aggregate upload bytes against the better within-request control **on both compact programs** to retain a physical profile experiment. Also require a five-percent reduction against the best alternative including all historical controls for a specialist-specific claim. Giving ordinary placement the same history matters. A generic placement improvement can help Reploid as infrastructure. It does not confer an advantage on editing weights. No real cross-request cache, peer access or live user state enters this simulation.

Verify PROFILE.sha256. Build in an empty folder with a basename starting with counts using `python3 -B gpu/profile_build.py DIRECTORY`. Check the two files against gpu/PROFILE.sha256. Run `node DIRECTORY/profile-screen.mjs PRIVATE_DEVICE_RUN` and retain the aggregate JSON under receipts/RUN.profile.json. Reconstruct with `python3 -B gpu/profile_report.py RUN`. The counter and prior source order digests are recorded. The actual selection arrays remain private.
