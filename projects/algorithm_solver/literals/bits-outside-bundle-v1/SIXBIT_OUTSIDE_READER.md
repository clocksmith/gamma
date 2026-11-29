# Six-Bit Outside-Reader Verification Guide (`sixbit-outside-bundle-v1`)

**Release scope:** Paper 2 (*Exact Minimum Dictionaries above a Rank Bound*, **Six-Bit**) released first as a self-contained, Zero-Git, offline archive.

**Separate timeline for Three Objectives:** Paper 1 (*Three Objectives*) is kept on its own release timeline and is **not** required to verify Six-Bit. Its clearest finding is preserved separately in the full bundle (`--scope all`): on fresh repositories (`objective-holdout-v1`, `codenet-replication-v1`), **pair-only greedy beat unrestricted greedy, while BPE still made smaller archives**.

---

## Requirements (Six-Bit Standalone Release)

- **Python 3.10+** with `numpy` and `scipy` (for the HiGHS baseline verification in `C07`).
- **Not required for Six-Bit:** no `.git` directory, no network access, no `tiktoken`, no `tokenizers`, no `zstd`, and no `Node.js`.

---

## How an Outside Reader Verifies Everything Offline

1. Extract the tarball into any clean directory outside any Git checkout:
   ```bash
   mkdir -p /tmp/sixbit-check && tar -xzf sixbit-outside-bundle-v1.tar.gz -C /tmp/sixbit-check
   cd /tmp/sixbit-check/sixbit-outside-bundle-v1
   ```
2. Optional pre-check of every file hash in the bundle:
   ```bash
   shasum -a 256 -c SHA256SUMS-BUNDLE | tail -n 5
   ```
3. Run the automated verifier (`12/12` checks — zero `.git`, pre/post `SHA256SUMS-BUNDLE`, all `26` frozen `SHA256SUMS` manifests, damaged-certificate rejection, matched-80 `59ff0441` envelopes, slot-swap rejection, theorems, complexity, boundary, kernel audit, and races):
   ```bash
   python3 -I verify_bundle.py
   ```
4. To also re-verify the full **4,141-node `PY-3` proof tree** from scratch under the hardened Miller-Rabin checker (~20 minutes on one CPU core):
   ```bash
   python3 -I verify_bundle.py --deep
   ```
5. To test fail-closed rejection manually in a throwaway copy, flip any byte in `gamma/projects/algorithm_solver/literals/capacity-ladder-v1/certificates/boundary-PY-3.json.gz` or edit any entry in `pins/gamma_59ff0441/PIN-MANIFEST.json` and re-run `python3 -I verify_bundle.py`; the verifier must exit non-zero.

---

## What `verify_bundle.py` Checks (`--scope sixbit`, 12 Checks)

| Check | What It Verifies |
| --- | --- |
| `A01_zero_git_metadata` | Zero `.git` directories or `.git*` metadata anywhere in the archive |
| `A02_bundle_sha256_pre` | Every file in the archive matches `SHA256SUMS-BUNDLE` before replay |
| `A04_frozen_paper2_sha256_all` | All `15` `cdeeabb9f` + `11` `b1b6c5f16` frozen `SHA256SUMS` manifests (`209` hashes) |
| `C01_sixbit_ladder_b1b6c5f16` | `59` corpora, `56` exact, `4` damaged certificates rejected (`b1b6c5f16` pin + `PY-3` parity) |
| `C02_sixbit_ladder_cdeeabb9f` | `59` corpora, `56` exact, `4` damaged certificates rejected (`--deep` checks all `4,141` `PY-3` nodes) |
| `C03_sixbit_capacity_theorems` | Capacity theorems Round 1 + Round 2 (`0` proved-claim failures) |
| `C04_sixbit_capacity_complexity` | `758` certificates, `C-1=61`, `C-2=65`, `20` saturation instances |
| `C05_sixbit_capacity_boundary` | `9` unseen projects uncapped and `160 B` cap |
| `C06_sixbit_capacity_kernel_audit` | `23` corpora + independent second kernel implementation agrees on `35` corpora |
| `C07_sixbit_races_three_arm_and_setA` | `12` public projects (`30/34` rank, `33/34` kernel, `34/34` baseline) + `24` families + `8` dirs |
| `C08_sixbit_matched80_59ff0441_all` | `U=79`, `W=92`, stripped `78/79`, `6/6` verifier jobs (`75,925` presses), slot-swap rejected, `4/4` envelopes `0 B` drift |
| `D01_bundle_sha256_post` | Every file in the archive remains bit-for-bit unchanged after replay |

## Provenance Pins

- `gamma_main`: `clocksmith/gamma@cdeeabb9fdd5775fec2d293e9e938bb7c2d54d2d`
- `gamma_b1b6c5f16`: `clocksmith/gamma@b1b6c5f1674584307891d52c1c72df9c19c86100`
- `gamma_59ff0441`: `clocksmith/gamma@59ff04415ff2afd04ff2ed451340f4f02852bf18`
- `ouroboros_papers`: `clocksmith/ouroboros@6755e91b2e0798126ece0dd1d173a1484d3768aa` (`bits-sixbit-capacity-and-certificates` only)
- Full combined (`22/22 PASS --deep`) verification receipt is recorded in [`OUTSIDE_READER_AUDIT.md`](OUTSIDE_READER_AUDIT.md).
