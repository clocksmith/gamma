# Goals: enwik9 block search

This work was reopened on 29 December 2026 by the project's owner. It looks for faster and better lossless compression of
[enwik9](http://mattmahoney.net/dc/textdata.html), one measured step at a time.

It is a new line of work. The earlier project in [`projects/enwiki9`](../enwiki9/AGENTS.md) stays archived and read-only,
with its results, its failures and its withdrawn claims. The pilots beside it that were stopped stay stopped.

A goal counts as met only with a receipt that someone else has reproduced. Until then its figures are targets, not results.
The measures below were set by the team that does the work.

## Goals, in order

<!-- goals: generated from the private Mesh registry -->
1. **E1, exact search without repeated work.** Find the best strategy for each independent block while encoding each distinct block and codec configuration just once. The key holds the block, the whole configuration, the backend and the source version. Streams that carry state are a separate case and never share these results. Done when every archive byte, index, tie and decode equals the unchanged exhaustive search first on the exposed range and then on a sealed one, in less wall time and less CPU time than that search from a cold start, and within 2 GiB of peak memory. The protocol names every range, and is committed before a sealed one is opened.
2. **E2, a cost model that may skip work.** Predict which strategies cannot win, with a stated uncertainty, and skip only those. Features, model, thresholds, strategies and search budget are frozen before the blind range is opened. Done when, against E1's exact search, wall time and CPU time each fall at least threefold with everything counted, the true winner is kept in at least 98% of the blocks, the archive grows by at most 0.05%, and an independent check of at least 10% of the skipped strategies, drawn by a fixed seed, agrees. Coverage, misses and peak memory are reported.
3. **E3, codec improvements that pay for themselves.** Rank reversible changes to the codec by complete size in whole bytes: archive, decoder or source, dictionaries, models and options. A change advances only when a separate decoder restores the input exactly and the gain is confirmed independently on a sealed range that was not used before.
4. **E4, larger ranges, one step at a time.** Take only what passed to 10M and then to 100M bytes, with new data that no earlier step has seen. Stop at a failed gate, or when the forecast of size, time or memory cannot meet E5.
5. **E5, the whole corpus.** Compress and restore the canonical 1,000,000,000 bytes of enwik9 (SHA-256 `159b85351e5f76e60cbe32e04c677847a9ecba3adc79addab6f4c6c7aa3744bc`) within the limits of the [v4 objective contract](../enwiki9/contracts/research/v4/objective-contract.json): at most 96,000,000 bytes with everything counted, 95,000,000 as the stretch target, one CPU core, no GPU and no network. The result must also beat the strongest qualified rival that was reproduced independently under the same rules. Done when a second party builds it from clean source, gets the same archive again and decodes it byte for byte, with commands, hashes, itemized sizes and resource traces. Starts only after E4 and with hardware reserved. No full result exists yet.
<!-- end goals -->
