# Six-file witness and certified solver bring-up

The length-unrestricted A08 dictionary in [dev-witness.json](dev-witness.json) has 71 entries. An independent byte decoder reconstructed all 10,367 bytes of the six digest-pinned source files and verified eligibility under W2. Its longest entry is 227 bytes, so this dictionary fails the 160-byte cap. The earlier lower bound of 71 applies under the cap. The capped optimum is still 71 or 72, and the uncapped optimum is open. [Independent per-file receipt](dev-independent-receipt.json)

The first run used the [frozen one-exchange protocol](PROTOCOL.md) on a published development case. The post-hoc [capped follow-up](CAPPED-FOLLOWUP.md) had its own freeze. It tested every pair among 54 removable entries of the archived 72-entry dictionary (1,431 pairs). None had a legal two-for-one replacement under the cap. That local result gives no lower bound for other dictionaries. [Capped output](dev-capped.json)

From this directory in Gamma, replay the two bounded searches and the separate decoder:

```sh
python3 near_witness.py
python3 capped_exchange.py
python3 check_witness.py ../capacity-deficit-race-v1/instances-a.json dev-witness.json --slots 71
```

Passing `--cap 160` to the last command rejects the 227-byte entry.

## Certified MaxSAT control

The certified branch-and-bound solver from Vandesande et al. returned optimum 3 for the two-file example. This is a formula-integration check on a known toy. A Linux serial build used the unmodified authors' source. Its native macOS build failed in the upstream proof-logging templates. Independent VeriPB 2.3.0 on the Mac checked the saved bound and rejected a copy truncated before the conclusion. The [machine-readable receipt](toy-receipt.json) pins the source, executable, generated proof, checker and output of both replays. The [solver log](toy-solver.txt) retains its feasible assignment. With the two tools installed:

```sh
WMaxCDCL-PL -disable-gpw -disable-LS -prooffile=toy.pbp toy.wcnf
veripb --wcnf toy.wcnf toy.pbp
```

The accepted output reads `s VERIFIED BOUNDS 3 <= obj <= 3`. Truncation fails with exit 5 and a missing-conclusion error.

The proposed large comparison remains unlaunched. Its independently authored held-out repositories, qualified co-primary core-guided solver and fully hashed paired scorer are prerequisites. The proposed one-core run requires separate time authorization. No claim of competitive advantage or transfer follows from the toy.
