# Done: Six-Bit blind encodings

The 6-file instance is A08 (six three.js files, 10,367 bytes, 73 characters) under `L = 160`. Neither
solver closed it in 30 minutes on one core (Apple Silicon, 24 GB). These are the best bounds:

| Solver (encoding) | Lower bound | Upper bound | Notes |
| --- | ---: | ---: | --- |
| RoundingSat `d4edbf7` + SoPlex, default hybrid mode (OPB) | **70** (reached at 1,533 s) | 299 | 10.8 GB peak RSS; 2,084 s wall including parse. Run without proof logging because the disk had 9 GB free |
| certified-cgss `7b49f63`, `-lxamW -T 1,16 -E 50,50` (WCNF) | 59 | none | 2.1 GB RSS; no solution within 1,800 s |

Best bounds from these encodings: **70 <= optimum <= 299**. The 299-entry dictionary
(`out/rs-A08-L160.dict.json`, not committed) replays under `sbenc.reference`: every file parses, every
entry is eligible, and the longest entry is 160 bytes. The lower bound of 70 is RoundingSat's own
claim. It was not proof-logged in this run, so it is **uncertified**. Proof logging and VeriPB
checking are exercised on the small tests (every proof produced verified). A certified 30-minute run
on A08 needs disk for the proof log.

Commands: see README.md (`encode`, then `roundingsat ... --time-limit=1800`, then `decode`).
