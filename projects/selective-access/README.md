# When does a shared dictionary pay for a second read?

**For small reads, use indexed zstd. For larger reads, a shared core plus file-specific definitions can pay for itself.** A useful clue was how many chunks the two requests touched. On later, disjoint ranges in the same files, a hierarchy beat plain indexed zstd on **59 of 74** pairs touching seven or more 256-byte chunks, and on **8 of 155** smaller pairs. This is an observed crossover on one workload. It does not establish a universal threshold.

We modeled opening two changed sections in a source review. We took 12 files each from pytest, Django and Sphinx, 133,243 bytes total. The source and changes are real. The order of visits is simulated. A visit fetches the new-side bytes of the first changed hunk with three lines of context, or a 64-byte excerpt beginning there. The client starts empty for every ordered pair and keeps every fetched byte for the second file. The comparison covers every order within a package, 396 ordered pairs or 198 different file pairs. Both orders cost the same in total.

## Three separate bills

These are the 256-byte block results with a maximum of 256 IDs, using exact byte ranges. Storage sums three complete archives. Read columns give mean bytes across the ordered first-hunk pairs. Rounding is independent. Each row uses one fixed representation, with no dictionary selector.

| Representation | Stored | Cold first | Warm second | Pair |
|---|---:|---:|---:|---:|
| Global, literal words | 70,646 | 1,323.83 | 534.76 | 1,858.59 |
| Global, two-child definitions | 68,966 | 1,133.03 | 427.02 | 1,560.05 |
| Independent per file | 60,885 | 1,091.36 | 512.69 | 1,604.06 |
| Shared core + per file | 58,669 | 1,101.06 | 445.21 | 1,546.26 |
| Indexed zstd −19 | 86,500 | 1,030.69 | 452.03 | 1,482.72 |
| Indexed zstd −19 with trained dictionary | 70,678 | 1,944.64 | 341.97 | 2,286.61 |

For the hierarchy, storage includes 1,736 bytes of headers and directories, 2,308 of indexes, 462 shared definition bytes, 9,123 local definition bytes and 45,040 of payload. Cold reads fetched 247.61 definition bytes on average. Warm reads still needed 170.43. Only previously fetched parts of the core are free. Against independent tables, the extra 9.69 bytes on the first read bought 67.49 bytes of savings on the second. Against the stronger composed global table, the hierarchy saved only 13.78 bytes per pair and won just 79 of 198 pairs. It beat all five alternatives in the table simultaneously on 45 pairs.

With **64-byte** requests the hierarchy fetched 1,159.62 bytes per pair, the composed global table 1,114.51 and indexed zstd 981.72. The hierarchy beat the composed global table 8 times and plain zstd zero times. A follow-up direct raw range control needed just 706.67 bytes per pair while storing 134,979 bytes.

**Smallest observed storage** across the expanded zstd sweep was 42,303 bytes with 8,192-byte trained frames. These files each fit in one such frame. That setting fetched 3,685.72 bytes per hunk pair. The smallest tested vocabulary archive was 55,899 bytes with 4,096-byte chunks and a shared core. Across the zstd sizes tested, 256-byte plain frames minimized mean hunk-pair fetches. This is a search over the stated formats, with no proof of globally minimal wire size.

## Why two pairs flip the result

At equal chunk size the directory and index terms cancel. **The hierarchy wins exactly when its reduction in payload exceeds its extra uncached definitions.** Count both reads and deduplicate every shared byte. In the mean comparison to the composed global table the payload saving was 158.06 bytes and extra definitions cost 144.27.

For pytest, open the changed section of `src/_pytest/assertion/truncate.py` then `src/_pytest/timing.py`. The core has 88 byte leaves and 32 two-child rules. Local ID 236 in the first file joins `shoul` and `d_truncate` to form `should_truncate`. The latter joins `d_` and `truncate`. Local ID 244 in the second file joins `perf_coun` and `ter` to form `perf_counter`. The decoder pays for children recursively.

| Read | Header + directory | Chunk offsets | New shared | Local | Payload | Total |
|---|---:|---:|---:|---:|---:|---:|
| First | 497 | 40 | 139 | 252 | 906 | 1,834 |
| Second | 0 | 52 | 7 | 276 | 1,196 | 1,531 |

The pair saves 724 payload bytes against the composed global bank at a cost of 308 additional definition bytes, **416 saved**. Against plain zstd it saves 734 bytes. For Sphinx's `test_ext_viewcode.py` and `test_api_translator.py`, the hierarchy adds 7 payload bytes and 122 definition bytes, **129 lost** against the composed global bank.

## Testing a rule before opening the second hunk

File-wide sharing alone was a poor guide. We measured the fraction of adjacent byte occurrences also found in another file and the zero-order Shannon entropy of each file's bytes. We averaged the two file values per pair and split at the medians (96.84% and 4.60 bits/byte). Against the composed global dictionary, high sharing with high entropy won 7/30, high sharing with low entropy 24/69, low sharing with high entropy 33/69 and low sharing with low entropy 15/30. These are descriptive bins with repeated files. They cannot identify a causal effect.

On first hunks, the hierarchy beat plain zstd on 37/37 pairs at seven or more blocks and 10/161 below seven. We [locked this rule](CROSSOVER.doc.jsonl) before testing 40 later hunks that used no blocks from their own file's first hunk. No archive was refitted. All 229 distinct-file hunk pairs are in [later.csv](receipts/later.csv).

| Total blocks | Pairs | Core wins vs plain zstd | Mean core bytes | Mean zstd bytes | Core wins vs composed global |
|---|---:|---:|---:|---:|---:|
| 2–6 | 155 | 8 | 1,387.7 | 1,290.9 | 58 |
| 7 or more | 74 | 59 | 1,709.8 | 1,918.7 | 70 |

A counterexample is Django's `ipv6.py` bytes [1063,1322) and `test_ipv6.py` [3908,5060). Seven blocks cost the hierarchy 1,812 bytes and zstd 1,700. Across **all** later pairs, the net advantage over plain zstd was just **448 bytes total**. The threshold describes which workloads to consider when choosing an archive in advance. No reader gets to switch encodings per pair for free. These are the same files and packages, with ideal byte-range caching. Range-request overhead, disk sectors, CPU and network latency were not measured.

## Exact slot capacity is a different measurement

We ran the existing [v3 solver](../sixbit-v3/solver/sixbit_v3_solver.py) and [Lean 4 checker](../sixbit-v3/lean_checker/) on on-disk UTF-8 files, in order of hashed path. Each entry is at most 160 bytes. Non-singletons must occur in two distinct files. Whole input files and escapes are forbidden. The rank lower bound and a checked reconstruction agree on all 15 prefixes. See [34 witness checks](receipts/capacity.json).

| First files included | 1 | 2 | 4 | 8 | 12 |
|---|---:|---:|---:|---:|---:|
| pytest | 78 | 82 | 88 | 89 | 92 |
| Django | 65 | 68 | 80 | 91 | 92 |
| Sphinx | 63 | 73 | 84 | 111 | 112 |

Adding Sphinx's second file crosses the 64-slot boundary. The pair contains 78 characters but needs only 73 entries. One checked dictionary uses 71 singletons plus `YPE_CHECKING` and `ING`. The archive experiment uses byte leaves, arbitrary local rules, and global baselines allowed to use private phrases too. These are different admissibility rules. The Lean minimum does not certify any archive as storage-optimal. The earlier 48/48 and 44/48 solver comparison is separate from this workload.

## Wire format and replay

SR01 uses little-endian fields. The 13-byte header holds magic, u8 codec, u16 block size, u16 file count and u32 shared byte length. Each directory entry has a u16 UTF-8 name length, name and three u32 fields for raw size, local byte length and absolute index position. The shared bank follows the directory. Immediately before each file index sits its local bank. Each index holds absolute u32 starts and a final boundary. Codes are packed least-significant bit first with zero padding to a byte per block. Decoding stops at the known raw block length.

Codec 0 stores indexed raw blocks. Codecs 1 and 2 store independent zstd frames without and with the serialized trained dictionary. Codec 3 stores global literal expansions. Codec 4 uses a single ID space with shared entries followed by any local entries. Each nonempty bank starts with u16 byte and rule counts, followed by literal byte values. A recipe takes two u8 child IDs. The flat bank instead has u16 offsets including a sentinel, then expansion bytes. Flat and composed global use identical parses. Codec 5 is the supplemental direct control with block size zero and the payload offset in place of the index position.

The index and dictionary bytes are inside each archive. Pair requests supply a path, offset and length only. The [independently implemented decoder](audit.py) reproduced all 1,188 file reconstructions, 4,104 partial visits and 45,144 ordered cost records in 99 primary archives. An additional rebuild reproduced the primary and supplemental tables. See [input pins](sources.json), [selection and cost rules](PROTOCOL.doc.jsonl), [archive hashes](receipts/archives.json), [pair ledger](receipts/pairs.csv.gz), [means](receipts/summary.csv), [strata](receipts/map.csv) and [supplemental costs](receipts/sensitivity.csv).

Run from this directory with Python 3.13 and Lean 4.36.0. The source reader downloads six hash-pinned tarballs without installing them. Keep the output outside Git.

```sh
D=$(mktemp -d)
python3 -m venv "$D/env"
PY="$D/env/bin/python"
"$PY" -m pip install zstandard==0.25.0 numpy==2.2.3 scipy==1.15.2
(cd ../sixbit-v3/lean_checker && lake +leanprover/lean4:v4.36.0 build)
"$PY" -B -m unittest test_access
for step in run compare later sensitivity capacity audit; do
  "$PY" -B "$step.py" "$D" || exit 1
done
for name in files.json archives.json capacity.json summary.csv map.csv later.csv sensitivity.csv; do
  cmp "receipts/$name" "$D/$name" || exit 1
done
gzip -dc receipts/pairs.csv.gz | cmp - "$D/pairs.csv"
```

The protocol was written before fetching the tarballs. The first Git staging attempt failed in the sparse checkout. The pin landed after the pytest fetch began and before any archive measurements. Treat this as development evidence. The original three.js shortcut study and unused holdout remain closed.
