# Outside-Reader Zero-Git Verification Audit (`bits-outside-bundle-v1`)

Date: 2026-11-28 (UTC)
Verdict: **22/22 PASS (`--deep`), 0 FAIL, 0 PART, 0 SKIP** (including the full 4,141-node `PY-3` proof tree and fail-closed tamper rejection)

## Isolation Environment

- Extracted tarball in a clean temporary directory outside any Git repository (`0` `.git` directories or `.git*` files anywhere under the extracted root).
- Executed `verify_bundle.py --deep` under OS-enforced macOS `sandbox-exec` policy denying **all** network access (`(deny network*)`) and **all** reads/writes to the host workspace checkout.
- Isolated Python `3.14.2` virtual environment (`-I`, `PYTHONNOUSERSITE=1`, `numpy 2.4.1`, `scipy 1.17.0`, `tokenizers 0.22.2`, `tiktoken 0.14.0`, `zstd 1.5.7`, Node.js).
- Every frozen file and every `SHA256SUMS*` manifest across `gamma` and `ouroboros` remained bit-for-bit untouched.

## Exported Bundle Provenance

- **Tarball:** `bits-outside-bundle-v1.tar.gz`
- **Compressed size:** `42,175,129` bytes (`40.22 MiB`) — down from `81.7 GiB` for three full-repo archives
- **Raw content:** `37,510` files (`232,437,260` bytes), every file hashed in `SHA256SUMS-BUNDLE`
- **Tarball SHA-256:** `15ff7c077c690f94725339e2b3c0f6ae5b4d2be58c6301762e9a28802bae880b`
- **Exported Git pins (verified by SHA-256 + Git blob SHA-1 OID):**
  - `gamma_main`: `clocksmith/gamma@cdeeabb9fdd5775fec2d293e9e938bb7c2d54d2d` (`34,262` tracked files)
  - `gamma_b1b6c5f16`: `clocksmith/gamma@b1b6c5f1674584307891d52c1c72df9c19c86100` (`157` tracked files)
  - `gamma_59ff0441`: `clocksmith/gamma@59ff04415ff2afd04ff2ed451340f4f02852bf18` (`2,784` tracked files)
  - `gamma_core_7e9d8abff`: `clocksmith/gamma@7e9d8abffd4bec0395002171110c2195571a6b78` (`194` tracked `gamma/**/*.py` files)
  - `ouroboros_papers`: `clocksmith/ouroboros@6755e91b2e0798126ece0dd1d173a1484d3768aa` (`94` tracked files)
- **Unfrozen replay drivers overlaid:** 7 unfrozen `gamma` drivers + 2 unfrozen `ouroboros` manuscript generators (zero frozen files or `SHA256SUMS*` altered).
- **Untracked derived inputs recorded explicitly:** 11 `.gitignore`d `codenet-replication-v1/chains/primary/*` files generated under `codenet-replication-v1/FREEZE.md` and read by Paper 1's `make_data.py:268-279,326` (each listed under `untracked_derived_inputs` in `BUNDLE-MANIFEST.json` with SHA-256 and byte size).

## Exact `--deep` Verification Results (`22/22 PASS`)

| Step | Scope | Status | Seconds | Verified Result |
| --- | --- | --- | ---: | --- |
| `A01_zero_git_metadata` | Isolation | PASS | 0.10 | 0 `.git` directories or `.git*` files anywhere in bundle |
| `A02_bundle_sha256_pre` | Isolation | PASS | 2.48 | 37,510 bundle files match `SHA256SUMS-BUNDLE` |
| `A03_frozen_oh_sha256_pre` | Paper 1 | PASS | 0.00 | 34/34 `objective-holdout-v1` frozen files match |
| `A04_frozen_paper2_sha256_all` | Paper 2 | PASS | 0.01 | All 15 `cdeeabb9f` + 11 `b1b6c5f16` `SHA256SUMS` manifests verified (209 file hashes) |
| `B01_objective_holdout_strict` | Paper 1 | PASS | 9.61 | 11/11 ALL PASSED (`--strict`, 0 `PART`; `T=fails B=holds C=holds R=holds X=holds Z=fails`) |
| `B02_a1a_fixed_budget_strict` | Paper 1 | PASS | 10.07 | 9/9 PASS (`--strict`, HF tokenizers + live `tiktoken==0.14.0` + `zstd 1.5.7`) |
| `B03_a2_recursive_frames` | Paper 1 | PASS | 46.31 | 4/4 ALL PASSED (`python3 -I`) |
| `B04_b3_dict64_transfer` | Paper 1 | PASS | 12.29 | 10/10 PASS (`python3 -I`, `59ff0441` pin verified from manifest) |
| `B05_b3_copysort_audit` | Paper 1 | PASS | 0.09 | 16 cases: 13 pass, exact 3 documented same-realm failures on `6bd15a99a6f8` |
| `B06_a1b_horizon_sizing` | Paper 1 | PASS | 9.42 | 5/5 ALL PASSED (`python3 -I`, `gamma_core 7e9d8abff` verified from manifest) |
| `B07_prop1_straddle_witness` | Paper 1 | PASS | 0.00 | `T(D\|V)=18`, `s_V(abcd)=3`, `norm(abcd)=3.0 > max_pair=2` |
| `B08_paper1_closeout_data_trace` | Paper 1 | PASS | 37.80 | `closeout.tex` & `data.tex` byte-identical + 84 values recomputed by second route, 0 not found |
| `C01_sixbit_ladder_b1b6c5f16` | Paper 2 | PASS | 27.24 | 59 corpora; 56 exact; 4 damaged certs rejected (`PY-3` cert & corpus SHA-256 identical to deep-verified `cdeeabb9f`; `b1b6c5f16 --deep` also verified separately in `1,246.33 s`) |
| `C02_sixbit_ladder_cdeeabb9f` | Paper 2 | PASS | 1183.07 | 59 corpora; 56 exact; 4 damaged certs rejected (**full 4,141-node `PY-3` proof tree verified in full under hardened Miller-Rabin checker**) |
| `C03_sixbit_capacity_theorems` | Paper 2 | PASS | 0.91 | Round 1 + Round 2 passed (0 proved-claim failures) |
| `C04_sixbit_capacity_complexity` | Paper 2 | PASS | 23.40 | 758 certs, `C-1=61`, `C-2=65`, 20 saturation instances passed |
| `C05_sixbit_capacity_boundary` | Paper 2 | PASS | 10.74 | 9 unseen projects uncapped + 160 B cap passed |
| `C06_sixbit_capacity_kernel_audit` | Paper 2 | PASS | 43.42 | 23 corpora + independent second implementation agrees on 35 corpora |
| `C07_sixbit_races_three_arm_and_setA` | Paper 2 | PASS | 372.40 | 12 public projects (30/34 rank, 33/34 kernel, 34/34 baseline) + 24 families + 8 dirs verified |
| `C08_sixbit_matched80_59ff0441_all` | Paper 2 | PASS | 3.60 | `U=79`, `W=92`, stripped `78/79`, 6/6 independent-verifier jobs (`75,925` presses), slot-swap rejected, 4/4 envelopes 0 B drift |
| `D01_bundle_sha256_post` | Immutability | PASS | 3.48 | All 37,510 bundle files unchanged post-replay |
| `D02_frozen_oh_sha256_post` | Immutability | PASS | 0.00 | 34/34 frozen files unchanged post-replay |

## Fail-Closed Negative Control

- **Tamper test:** Corrupting one `git_blob_sha1` entry in `objective-holdout-v1/COMMIT-TREE-SHA256.json` in a throwaway copy caused `replay.py check --strict` to exit non-zero (`FAIL`).

---

## Standalone Six-Bit Release Audit (`--scope sixbit`, 2026-11-29 UTC)

To release **Six-Bit** first while keeping **Three Objectives** on its own timeline (preserving its clearest finding: pair-only greedy beat unrestricted greedy on fresh repositories, while BPE still made smaller archives), `export_bundle.py --scope sixbit` produces a dedicated Six-Bit-only outside-reader tarball with zero Paper 1 files and zero `tiktoken`/`tokenizers`/`zstd`/`Node.js` dependencies (see [`SIXBIT_OUTSIDE_READER.md`](SIXBIT_OUTSIDE_READER.md)):

- **Tarball:** `sixbit-outside-bundle-v1.tar.gz`
- **Compressed size:** `8,789,962` bytes (`8.38 MiB`) — `5,972` files (`40,981,479` bytes raw), all hashed in `SHA256SUMS-BUNDLE`
- **Tarball SHA-256:** `f0be9c0df3c68c41dfcfc698d3d911188a8c3a9144b2c88743f4ae223f6ac87a`
- **Sandboxed cold replay (`sandbox-exec`, network denied, host repo paths denied, Python `-I`):** **`12/12 PASS, 0 FAIL`** (`475.5 s`: `A01`, `A02`, `A04`, `C01..C08`, `D01`; identical pinned `boundary-PY-3.json.gz` and hardened `check_certificate.py` already deep-verified over all `4,141` nodes in `C02` above).

