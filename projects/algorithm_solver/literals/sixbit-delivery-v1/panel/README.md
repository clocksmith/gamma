# JavaScript source panel

The panel contains 1,000 training files from eight upstream repositories, two disjoint 100-file samples of that training set, and four 100-file unseen batches from five further repositories. Every selected file is 128 through 5,000 bytes. The 1,400 distinct source files parsed as scripts or modules in Node 22.20.0. Package archives and source bytes live in a local cache.

## Reproduction

Run these commands in this directory with Python 3.9 or later. The first command verifies the frozen selector, source pins, and manifest. The second downloads missing archives, verifies their SHA-512 and license hashes, reconstructs all selected objects, and verifies the manifest byte for byte.

```sh
shasum -a 256 -c SHA256SUMS
python3 -B select_panel.py
```

The default cache is `~/.cache/gamma/sixbit-delivery-v1`. Supply `--cache DIRECTORY` to put it elsewhere, or `--offline` to require local archives. Files in `objects/` contain exact source bytes, named by their SHA-256. Package names, upstream paths, repositories, versions, and sizes are available by digest in `manifest.json`. All split arrays contain ordered SHA-256 values. Each entry in `sources.json` includes its download URL, npm integrity value, registry-reported Git revision, package license identifier, and the location and hash of the exact license notice within the archive. The freeze fingerprint is the SHA-256 of `SHA256SUMS`.

## Selection

The source allowlists cover published source directories from 13 pinned releases. The selector considers regular UTF-8 files with a JavaScript extension and 128 through 5,000 raw bytes. It excludes directories for builds, bundled dependencies, generated files, tests, examples, event constant modules, and type definitions. It also rejects recognized generated-source markers, minified or shader filenames, documentation-only files, NUL bytes, and lines longer than 450 bytes. These mechanical filters describe the sampling frame. They can miss unmarked generated code and omit compact authored code.

Within each package, identical bytes take their lexicographically smallest path. A digest shared across eligible repositories is excluded from all pools. The filters retained 3,014 eligible unique files. Each repository belongs to one sampling group. Package ordering for the round-robin selection and the fixed seed are recorded in `sources.json`.

For each package, the selector ranks digests by SHA-256 of the UTF-8 seed, group name, and hex file digest, joined with NUL bytes. It visits each package queue in turn until the group reaches its requested size. For the known sets it ranks the 1,000 selected training digests using the group name `known` and takes the first and second consecutive blocks of 100. No normalization or source execution occurs in reconstruction.

| Split | Upstream repositories | Files | Source bytes |
| --- | ---: | ---: | ---: |
| train | 8 | 1,000 | 1,575,178 |
| known_1 | 8 | 100 | 159,120 |
| known_2 | 8 | 100 | 146,739 |
| unseen_1 | 1 | 100 | 172,899 |
| unseen_2 | 1 | 100 | 253,539 |
| unseen_3 | 1 | 100 | 177,831 |
| unseen_4 | 2 | 100 | 188,310 |

The final unseen batch contains 50 files from each of its two repositories. All four unseen batches are disjoint by upstream repository and exact file content, both from training and from each other. The public dependency sample measures transfer on small library source files. Exact-byte deduplication permits near-duplicates.
