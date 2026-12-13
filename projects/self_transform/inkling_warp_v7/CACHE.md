# Supplementary context check

Fix retrieval, ordering and examples to those in alternatives.mjs.
Use the same 16 deadline questions in file order, no revision of the
editor or primary gate. Generate one greedy token using a fresh prefill
and a prefix cache. Alternate which runs first by record parity.
The cache stores only a common prefix derived with dummy queries.
Close it whenever the retrieved examples change. Limit it to 512 MiB.

We expect no token changes with reuse. A token change falsifies
that expectation. Count first tokens outside YES and NO as errors.
Check cold versus cached decisions, actual reuse and reported cache
allocation. Record timed generation separately from setup. A first
token need not be the higher-scoring of two forced choices.
This is a development diagnostic, with no efficiency claim from a
single stream. Retain incomplete runs but score only a complete run
with the original projection digest and idle-service checks.

## Recorded result

On Jupiter the two runs produced identical one-token answers and
agreed with all sixteen forced choices, scoring 8/16. The first
request in each pair reused zero tokens. The second reused 158 of
185. The generation API reported up to 104,498,416 allocated cache
bytes. Summing the timed calls gives 69.08 s without reuse and
40.44 s with reuse. Prompt preparation took another 32.5 ms shared
between arms. These measurements describe the one trace in this
order, with eight misses and eight hits. They exclude model load and
session reset. No peak device-memory or cross-method speed claim.

[Device events](k1.jsonl) · [Recount](cache_score.py) · [Totals](cache.json)
