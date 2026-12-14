# Admission audit on two named applicants

Each contrast holds the report fixed and asks about one applicant at a time. The first two columns count correct decisions and pairs with both decisions correct. The two subsequent columns count correctly ordered pairs and the best possible completion count after an increasing threshold adjustment. The hindsight cutoff is unavailable at inference.

| Method | Correct /32 | Complete /16 | Ordered /16 | Ceiling /16 | Inferences | Tokens | Unique nodes | Model s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Half precision at the two sites | 15 | 0 | 9 | 5 | 32 | 3,876 | 953 | 48.88 |
| Quantized | 15 | 0 | 9 | 5 | 32 | 3,876 | 953 | 43.72 |
| Quantized + offset | 14 | 3 | 9 | 5 | 32 | 3,876 | 953 | 43.72 |
| Four demonstrations | 13 | 4 | 6 | 4 | 32 | 7,972 | 1,210 | 55.46 |
| Eight demonstrations | 19 | 7 | 8 | 7 | 32 | 12,324 | 1,482 | 67.73 |
| Lexical ridge | 16 | 0 | 4 | 1 | 0 | 0 | 0 | 0 |
| Paired lexical ridge | 16 | 0 | 4 | 1 | 0 | 0 | 0 | 0 |
| Role tags + ridge | 16 | 7 | 7 | 7 | 0 | 0 | 0 | 0 |
| Role tags + paired ridge | 15 | 6 | 7 | 7 | 0 | 0 | 0 | 0 |
| Role tags + Inkling | 17 | 1 | 8 | 5 | 32 | 3,876 | 1,424 | 65.79 |
| Read grant and majority | 20 | 6 | – | – | 64 | 5,544 | 2,720 | 131.83 |
| Read grant and each vote | 21 | 7 | – | – | 128 | 11,056 | 5,438 | 245.29 |

The fitting-only intercept -0.9052 uses another 48 calls (5,518 tokens and 54.89 model seconds). These are CPU forward times on batches sharing common prefixes. They exclude tokenization, packing, textual normalization and lexical fitting. Zero calls for a lexical control means zero calls to Inkling. A direct rule on known facts would achieve 32/32.

**Two questions** read all required facts on 18/32 reports. Reader errors cancelled on 2 additional decisions. Individual answers were actual 24/32, majority 24/32.

**Four questions** read all required facts on 10/32 reports. Reader errors cancelled on 11 additional decisions. Individual answers were Finance 28/32, Safety 25/32, Site 20/32, actual 24/32.

The single-task enrollment conditions **passed**. The two previous panels remain retired. This diagnostic cannot open confirmation.
