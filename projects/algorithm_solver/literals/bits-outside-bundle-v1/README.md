# BITS Outside-Reader Zero-Git Verification Bundle (`bits-outside-bundle-v1`)

Exports and verifies a self-contained, Zero-Git, offline tarball for:
- **Paper 1:** *Three Objectives* (`clocksmith/gamma@cdeeabb9f`, `clocksmith/ouroboros@6755e91b`)
- **Paper 2:** *Exact Minimum Dictionaries above a Rank Bound* (`Six-Bit`, `clocksmith/gamma@b1b6c5f16`, `59ff0441`, `cdeeabb9f`)

## Design Rules

1. **Every frozen file and `SHA256SUMS*` manifest stays untouched.** Frozen `59ff0441` scripts (`check_rank.py`, `check_stripped_rank.py`, `verify_bits.py`, `envelope.py`) remain bit-exact; `verify_matched80_bundle.py` independently checks those claims directly against the SHA-256-and-Git-blob-OID-verified `pins/gamma_59ff0441/` snapshot.
2. **Scoped export only:** Exports only the pinned inputs needed by the replays (tens of MiB compressed instead of three 27 GiB full-repo archives).
3. **Cryptographic provenance:** Every exported blob records its source commit, SHA-256, and Git blob SHA-1 (`blob <len>\0<raw>`) in `BUNDLE-MANIFEST.json`, per-pin `PIN-MANIFEST.json`, `objective-holdout-v1/COMMIT-TREE-SHA256.json`, and `SHA256SUMS-BUNDLE`.
4. **Zero `.git`, zero network, zero host paths:** `verify_bundle.py` enforces `0` `.git*` paths, requires no network access, mutates zero files in the extracted bundle, and verifies `SHA256SUMS-BUNDLE` before and after all replays.

## Usage

Build the **standalone Six-Bit release tarball** (released first; requires only Python + `numpy`/`scipy`, zero Three Objectives dependencies — see [`SIXBIT_OUTSIDE_READER.md`](SIXBIT_OUTSIDE_READER.doc.jsonl)):
```bash
python3 export_bundle.py --scope sixbit --gamma /path/to/gamma --ouroboros /path/to/ouroboros --output /tmp/sixbit-outside-bundle-v1.tar.gz
```

Build the **full combined tarball** (Paper 1 *Three Objectives* + Paper 2 *Six-Bit*):
```bash
python3 export_bundle.py --scope all --gamma /path/to/gamma --ouroboros /path/to/ouroboros --output /tmp/bits-outside-bundle-v1.tar.gz
```

Extract in any clean directory with no `.git` and run the verifier (auto-detects scope from `BUNDLE-MANIFEST.json`):
```bash
tar -xzf /tmp/sixbit-outside-bundle-v1.tar.gz -C /tmp/clean-dir
cd /tmp/clean-dir/sixbit-outside-bundle-v1
python3 -I verify_bundle.py [--tiktoken-python /path/to/python-with-tiktoken] [--deep]
```
