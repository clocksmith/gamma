# Selective access development protocol

Freeze before collecting package bytes. Keep the prior three.js holdout and CV01 archive closed.

## Workload

Model a source reviewer opening the first changed hunk in each of two files. Use PyPI source releases pytest 8.3.5 to 8.4.0, Django 5.1 to 5.2 and Sphinx 7.4.7 to 8.0.2. Select up to 12 UTF-8 .py or .rst files per release with a changed existing path, 512 to 8192 new bytes, by ascending SHA256 of relative path. Use the first nonempty new-side difflib hunk with three lines of context, byte offsets, all ordered distinct pairs within each package. Also measure 64 bytes starting at each hunk (truncate at EOF). Real diffs, modeled visits, no user logs. If fewer than two files, report unavailable.

## Rules and costs

One archive per group and configuration. Header (magic/version, codec, block size, file count, shared bytes), complete directory (name, raw length, local bytes, index start), shared and per-file definitions, then for each file a u32 start per chunk plus a final boundary and payloads. All offsets absolute, little endian. Cache exact intervals indefinitely for the pair only. Read both boundaries for each intersecting block, all intersecting payloads, and all needed definitions, including recursive children. Count shared ranges once. No rounding to storage sectors, transport fees or compute. Independently decode every block, partial read and whole file and compare original bytes. No side table allowed.

Compare 256, 1024 and 4096 byte blocks. Include raw, zstd level 19 with and without a 1024-byte dictionary trained on the files' 256-byte samples (store it and fetch it for dictionary frames), global, per-file, and core plus local byte-pair vocabularies. Include global literal expansions and composed global. Use whole observed byte alphabets and deterministic pair merges with at least three occurrences, never crossing chunks. Core uses shared bytes and shared pairs present in two or more files (at most 32 pair merges). Local tables extend the core. Compare ID ceilings of 128 and 256 where feasible, bit packing to actual width with zero terminal padding. Include per-file local-only bytes. Recipe banks use sorted byte leaves then two one-byte child IDs per rule. Dense bank and dependency-only range costs reported separately if applicable. No hidden selector. Compare fixed archives and show storage, mean cold, incremental warm, and pair total separately. Report the best observed size per metric as an envelope only.

## Capacity versus compression

Run the v3 solver and raw Lean checker against new-side file prefixes of sizes 1, 2, 4, 8 and full under W2_cap160. Try alphabet minus one, lower if feasible, with a time limit. Record only verified lower and upper bounds. Capacity is measured in Unicode entries. Archive slots count byte terminals and auxiliary recipes under other rules. Never infer an optimum in one model from the other.

## Crossover

Test whether warm reuse pays back the cold premium. Use exact pair deltas against every baseline. Stratify by fraction of adjacent byte occurrences present in another file and mean per-file byte entropy. Treat observed margins as descriptive, with no claim of generalization. No tuning, new release selection or reuse of the closed holdout.
