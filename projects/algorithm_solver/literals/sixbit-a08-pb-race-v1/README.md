# Six-Bit A08 Budget-70 Matched Pseudo-Boolean Race

Matched single-core (`taskset -c 0`), hard 4 GiB address-space (`RLIMIT_AS`), 60.0 s wall-clock, 30.0 s independent-replay comparison at budget 70 on `A08` (six `three.js` files, pinned at `471cccb5f`), comparing:

1. **Independently implemented proof-logging Pseudo-Boolean comparator (`RoundingSat` commit `d4edbf7` + `VeriPB 3.0.2`):**
   - Exact W2 OPB path-flow encoding (`390,092` entry vars, `1,015,125` arc vars, `1,405,217` vars total, `1,025,499` constraints, `56,914,060` bytes OPB built in `4.401 s`).
   - Qualified across 11 checks (`qualification-receipt.json`, `all_passed: true`), including the four-string rank gap, exact 160-byte UTF-8 boundary (`160 B` SAT vs `162 B` UNSAT verified by VeriPB), and corrupted-proof rejection.
   - Outcome at `budget=70`: `TIMEOUT` at `60.303 s` (`4.401 s` model build + `55.902 s` solve/proof logging, `2.81 GiB` peak RSS, `49.62 MB` incomplete `.pbp` log, no checked NO).
2. **Frozen Six-Bit (`run.py` SHA-256 `0c166d30c536bdcb131f0a46234a3c8f32fe27db392afa63974d492ed4b3b1b9`, arm `r3_baseline_plus_gated_tree`):**
   - Outcome at `budget=70`: emitted and checkpointed the 12-node budget-70 refutation (`certified_interval=[71, 73]`, `certified_lb_source=hybrid_tree`, `11,704` canonical JSON bytes) at **`30.263 s`** (`peak_rss_bytes=4,109,107,200`), then spent the remainder of its 60 s wall budget trying `71`/`72` before outer cutoff at `60.371 s`.
   - Independent replay via `verify_independent.py` (`enforce_caps=True`): valid in **`2.264 s`**.

## Files

- `pb_w2_race.py`: Standalone W2 OPB encoder, qualification suite (`--qualify`), and matched race runner (`--race`).
- `qualification-receipt.json`: Full results for all 11 qualification checks.
- `a08-budget70-race-receipt.json`: Host metadata (`suby`, Linux `6.8.0-90-generic` `x86_64`), binary hashes, timings, RSS, and replay receipts.
