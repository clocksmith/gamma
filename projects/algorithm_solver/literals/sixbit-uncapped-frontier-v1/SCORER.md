# Independent uncapped-panel scoring interface

Freeze this program before generating synthetic runs. Use the Python standard library and an OpenSSL CLI supporting SHA-256 detached signatures. The CLI accepts only an independently pinned scoring manifest and a referee-signed receipt. Example invocation:

    python3 score_panel.py manifest.json referee-public.pem receipt.json receipt.sig --manifest-sha256 <pre-unseal-digest>

Exit 0 means the decision bars passed. Exit 1 emits a partial-evidence report with failure reasons. Exit 2 rejects malformed, untrusted or incorrectly bound input. Archive original bytes and signature alongside reports. Sign the exact UTF-8 receipt bytes with an RSA or ECDSA referee key using OpenSSL dgst -sha256 -sign. Never derive the manifest pin from an untrusted receipt. The second freeze can incorporate the scoring manifest hash by reference in an outer signed inventory. Its execution submanifest must be independently identifiable without a circular hash.

## Scoring manifest

A JSON object has these fields.

- `schema` is `sixbit-uncapped-score-v1`.
- `execution_manifest_sha256` pins the external execution submanifest for the uncapped panel. It contains the method/version and binary hashes, qualification results, raw/compiled encodings, trusted checkers, answer key, independent inclusion inventory, six files and their digests per group, order, flags, and host/environment commitments. The external authorities verify these items. The scorer takes their accepted receipt as input.
- `referee_key_sha256` is the SHA-256 of the exact public PEM bytes.
- `groups` maps 24 distinct anonymous repository tokens to three ascending integer budgets [rank, rank+1, rank+2].
- `arms` maps all eight exact IDs in `score_panel.ARMS` to checker pin maps. A qualification map has `yes` and/or `no` keys with corresponding approved checker (or checker-bundle) SHA-256s. Use an empty map to represent an unqualified arm. Every arm requires witness capability. The hybrid, RoundingSat, WMaxCDCL-PL and EvalMaxSAT additionally require certified refutation capability. Canzar is a witness control. Only qualify the exact released UWrMaxSAT2026 configuration for no if it independently meets the protocol.

## Signed receipt

The referee signs one immutable aggregate after checking the frozen execution and all reported per-run bindings. A solver log or solver-generated signature is insufficient.

- `schema` is `sixbit-uncapped-receipt-v1`. `manifest_sha256` binds the exact frozen manifest bytes. `matched_execution_accepted` is a boolean attesting the prescribed wall clock, one core, 4 GiB, fresh processes, matched host, shuffled order, solver builds and complete audit trail. False blocks promotion.
- `runs` is a list. Every row has `arm`, `group`, integer `budget`, terminal `status`, boolean `accepted`, and nonnegative integer measurements `elapsed_ms`, `verify_ms`, `cpu_ms`, `peak_rss_bytes`, `certificate_bytes`. Time zero precedes all per-budget construction. For a checked answer, elapsed time ends at the first completed independent acceptance including corpus binding, formula binding if applicable, and certificate replay. Round elapsed duration up to milliseconds. Record whole-run CPU including verification, tree peak RSS, verification time, and actual certificate bytes. Record zero certificate bytes if none.
- Status values are `yes`, `no`, `timeout`, `memory`, `partial_log`, and `verification_failure`. A yes/no requires `accepted` and `source_binding_accepted` both true, pinned `checker_sha256`, and 64-digit lowercase hexadecimal hashes for `instance_sha256`, `replay_record_sha256`, and `certificate_sha256`. The independent referee verifies those records refer to this arm, files, budget and answer; this scorer verifies the attestation. A rejected proof or disagreement with the frozen answer key is a verification failure, including failures encountered during a run before a later candidate. Report this as its terminal status. Every unsettled row has `accepted` false. Absent rows and verification failures kill the claim.
- Archive all rows, including timeouts and missing arms. Unexpected coordinates and duplicates reject the input. Contradictory checked answers across arms or across increasing budgets invalidate the decision. A missing roster entry rejects the input. Use the complete frozen roster to obtain partial coverage for absent runs.

## Decision and reporting

Each repository-budget counts once per arm per deadline, inclusive of 10, 60 and 180 seconds. The report gives yes/no coverage, terminal counts, measurement rows, best qualified single comparator (all ties), and ordered pairwise exclusive wins by verdict type and deadline. Subtract the two directions of a pair for its net difference by answer type. The resource rows supply the whole-run distribution, independent of deadline.

For each comparator, require primary minus comparator coverage of at least eight at 60 seconds and at least zero at the other deadlines. Sort repository tokens lexicographically and form 24 differences in the number of checked budgets at 60 seconds. Draw 24 indices with replacement per sample, sum differences, and take the type-7 interpolated 2.5th and 97.5th percentiles of 10,000 such totals. Python random.Random(20261207).randrange(24) resets for each comparator, pairing the same repository draws in each comparison. Every lower endpoint must exceed zero. There is no across-comparator adjustment in the frozen design. All eight arms are required. Qualification, signature validity, independent holdout selection, and execution approval remain separately evidenced obligations.
