# E1b — reversible subset of MCS1

The archived decoder failed on C0, so **the original E1 protocol failed**
before memoization or a holdout read. [Diagnostic replay](C0-legacy-failure.json)
at commit `7bcf81ed3` reproduces trial 6. The three winning blocks use
`word24m5:bz29`. A literal `ff` becomes `00 ff`, which the decoder interprets
as dictionary index 127. A lower index can silently replace a literal.
Exclude this entire transform. Preserve the archived source as it is.

## Frozen before the second calibration

Apply [the original protocol](PLAN.md), including all ranges, pass criteria,
limits, and stretch metrics, with the following specific changes.

1. Keep the same three baselines. Remove every wordmap candidate from each
   draw **before** deduplication by recipe key. Keep drawing from the same
   seeded generator until 35 distinct recipes remain. Accept only raw,
   tokens and field_demux. Run unchanged pack and unpack on those recipes.
2. Counting by geometry gives 288 calls and 123 keys for C0, 406 and 178
   for H1. Report one encoding per key, including a count for each digest.
   A second miss stops the regime for review. Keep H1 sealed until
   acceptance of C0 and independent approval of the frozen implementation.
3. Measure one sequential cold pair per slice. Use Node performance.now
   for elapsed time and process.cpuUsage for driver user plus system time,
   adding Python process_time_ns for each worker up to response emission.
   Worker shutdown is included in wall time. The CPU counter excludes
   the final response write and interpreter shutdown. For memory add
   process.resourceUsage().maxRSS in bytes after conversion to the largest
   worker ru_maxrss, a conservative upper bound for sequential children.
   This is a single-pair screen, with no inference about variance.
4. Run `node --test search.test.mjs` and `node run.mjs C0` here.
   Keep the accepted JSON as C0.json. The independent H1 operator must
   supply the recorded source digest as ENWIK9_H1_FREEZE after review.
   Do not overwrite a receipt. The tool reads only the requested slice.
   Hash raw bytes and each complete archive. Discard raw data, timing
   labels and payloads with the private temporary directory.
