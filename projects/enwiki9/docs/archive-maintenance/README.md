# enwiki9 archive-maintenance pilot

The project remains archived. This work inventories and restores retained
evidence; it does not authorize research, training, downloads or a new score.

[The classification candidate](classification-candidate.json) enumerates the
exact source revision, census, rationale and first nine output paths. The
classifier reads Git tree sizes/IDs and 1,239 original metadata declarations,
not sparse-worktree presence or live research directories. It disables Git lazy
fetches. Unresolved families remain protected, including mixed source/model
snapshots beneath `results/` and `results_preserve/`. An output later bound as an
input is protected too. Classification never authorizes editing a frozen source.

From the Gamma repository root, generate a small summary; full per-path JSONL
is opt-in and should stay local:

```bash
python3 projects/enwiki9/tools/archive_inventory.py --summary /tmp/enwiki9-summary.json
# Add --inventory /tmp/enwiki9-inventory.jsonl for the exact per-path candidate.
```

The first candidate comprises `{P,K,D}.{raw,rbz,repeat.rbz}` from
`results/raw_reverse_bz2250k_q0_v1/`: 1,188,018 logical bytes, three unique byte
identities totaling 396,286 bytes. The original experiment explicitly lists
these outputs and its artifact receipt binds their sizes/hashes. All JSON
receipts, the original codec, frozen experiment/source bindings and the bound
`operations/evidence/fixtures/dualstream_opening250k_v1.raw` input stay unchanged.

The nine binaries are now retained outside the maintained Git tree. Restore
them into an ignored directory or their original paths (existing files are
verified and never overwritten):

```bash
python3 tools/retained_artifacts.py restore \
  --catalog projects/enwiki9/docs/archive-maintenance/retained-artifacts.json \
  --root . --fetch
python3 tools/retained_artifacts.py check-boundary \
  --catalog projects/enwiki9/docs/archive-maintenance/retained-artifacts.json \
  --root .
```

`--fetch` explicitly allows downloads from the catalog's pinned public GitHub
URLs when local Git objects are unavailable. The catalog binds every original
path to its full source commit, Git blob, SHA-256, size and mode. The boundary
check examines the Git index and rejects even force-added retained binaries;
default CI runs it along with the focused archival tests.

[The restoration check](restoration-check.json) records a successful depth-one,
blobless GitHub clone with only the selected source files materialized, no
shared object store and no original historical commit locally available. It
restored all nine binaries using this command before their tracked copies were
removed. All six archives passed the original CPU decoder and exact encoder.

Verify the restored original repository-relative paths:

```bash
python3 projects/enwiki9/tools/verify_raw_reverse_restore.py \
  --restored-root RESTORED_REPOSITORY_ROOT
python3 -m unittest discover -s projects/enwiki9/tests -p test_raw_reverse_restore.py -v
python3 -m unittest discover -s projects/enwiki9/tests -p test_archive_inventory.py -v
python3 -m pytest -q projects/enwiki9/tests/test_raw_reverse_bz2_v1.py \
  -k 'not fixed_synthetic_cli_exact_raw_repeats_and_kernel_resources'
```

The verifier needs only the currently tracked exact original receipt, experiment,
fixture and codec bytes, each checked against a pinned SHA-256 before use. It
does not invoke Git or a network client, so a fresh shallow clone needs no old
commit or unrelated historical output. The original commit identifier in its
report is provenance, not an execution dependency. The focused test constructs
a plain-file source directory without `.git` and proves verification there.

Verification checks all nine restored identities, six original decoder inverses,
six exact original re-encodings, P/K equality and each arm's repeat identity.
Corrupt restored data or changed original source fails closed. The historical
codec itself is reused, not rewritten. To invoke it directly, use:

```bash
python3 projects/enwiki9/tools/raw_reverse_bz2_v1.py decode \
  RESTORED_REPOSITORY_ROOT/projects/enwiki9/results/raw_reverse_bz2250k_q0_v1/P.rbz \
  NEW_TEMP_OUTPUT_FILE
```

The existing codec tests passed eight portable cases on macOS. Their additional
`fixed_synthetic_cli_exact_raw_repeats_and_kernel_resources` test requires
Linux's `os.sched_getaffinity`; it was attempted and failed on that missing API,
then excluded without modifying the frozen test. CPU byte restoration establishes
neither historical timing/resource isolation nor full-corpus performance. The
migration does not change the archived project's scientific status.
A pinned GitHub-history URL is not WORM storage
and moving current-tree outputs does not shrink existing Git history.

[The post-removal check](post-removal-restoration-check.json) repeats both
restores from a new published depth-one GitHub clone after the tracked outputs
were removed: **25 files, 993,125,618 logical bytes**. Both boundary checks pass,
the original historical commit is absent locally, and both CPU verifiers pass.

## Recorded attention streams

[The next candidate](attention-trace-candidate.json) identifies exactly sixteen
streams from `fx2_attention_anchor250k_v1` and `v2`: P/K/D/S encode and repeat
FP16 observations. These are **991,937,600 logical bytes**, with three distinct
byte identities totaling **185,988,300 bytes**. They were previously unresolved
because experiment output lists omit the dynamically constructed filenames.
The inspected original producers explicitly request these trace files; exact
artifact manifests enumerate them and retained comparison receipts agree with
their identities. This evidence reclassifies only those sixteen paths, not the
mixed work directories, weights, archives, source copies or JSON receipts.

Every selected data and kept metadata/source Git object was compared with
published original commit `88bd675cf192b70efc1a0f7cf56168b8b0104709` before
pinning that retention source. The [fresh-input list](attention-trace-verifier-inputs.txt)
names eleven currently tracked metadata/source files needed by the verifier;
they remain unchanged. No prior commit checkout or model installation is needed.

The sixteen tracked streams were removed after a successful independent
GitHub restoration and CPU comparison, recorded in the
[restoration check](attention-restoration-check.json). Restore their original
paths and reproduce the checks:

```bash
python3 tools/retained_artifacts.py restore \
  --catalog projects/enwiki9/docs/archive-maintenance/retained-attention-traces.json \
  --root . --fetch
python3 projects/enwiki9/tools/verify_attention_trace_restore.py \
  --source-root FRESH_METADATA_REPOSITORY_ROOT \
  --restored-root RESTORED_REPOSITORY_ROOT
python3 -m unittest discover -s projects/enwiki9/tests -p test_attention_trace_restore.py -v
```

The verifier checks all original source/metadata bindings and all sixteen data
identities, then extracts only each original `neural_compare` function. It never
imports the native driver or executes its build, codec or model pipeline. Six
recorded contrasts each inspect 151,210 rows of 205 FP16 words per stream,
including finite values and pre-boundary identity; results must equal the kept
original comparison JSON. Including hashes, this entails approximately 2.48 GB
of sequential reads and 371,976,600 FP16 exponent checks with bounded buffers.
The v1 and v2 negative scientific conclusions remain unchanged. Default CI
rejects re-adding these sixteen files, including force-added copies.

## Large outputs under results/ and results_preserve/

Owner, 2026-12-27: "make sure the git is synced and we arent storing any super huge large archives in git instealf
and that its properly cleaned and /or git ignored". Owner, 2026-12-23: raw run output is kept on the mesh SSD, "we dont
need it in source control necessarily, we just need to make sure its backed up and accessible".

[The catalog](retained-results-20261227.json) names every ordinary file of 1 MiB or more that commit
`9e1aacf053e3d4bd8731f2c879bcf4390c5018d2` tracked under `results/` and `results_preserve/`: **1,786 files,
14,965,830,344 bytes**. They are no longer tracked. Every file under 1 MiB stays, so receipts, manifests and source
copies are unchanged: 36,150 files.

The cut is by size, not by the classification above: files that the classifier leaves unresolved or protected are among
the 1,786. None was edited. The catalog binds each one to its path, Git blob, size, mode and SHA-256, and the archived
project's scientific status does not change. An archived check that reads one of them needs it restored first.

Two copies exist:

- **Git history.** The files stay in every commit up to the source commit; removing them from the current tree does not
  shrink history. Restore all, or one run with `--prefix`:

  ```bash
  python3 tools/retained_artifacts.py restore \
    --catalog projects/enwiki9/docs/archive-maintenance/retained-results-20261227.json \
    --root . --fetch --prefix projects/enwiki9/results/RUN_DIRECTORY
  ```

- **The mesh SSD.** Both folders as tracked at the source commit, all 37,808 ordinary files and 128 links, under
  `gamma/enwiki9-results-9e1aacf05/` on the `deco-archive` volume, with `MANIFEST.sha256`
  (SHA-256 `b4fadb8f5a098e4962be305daef193781e07e76d0c625853932974d1d90a31ae`). Every file was checked there against
  the manifest on 2026-12-27, and the manifest was written from a clean checkout of the source commit.

Default CI rejects re-adding the 1,786 files, including force-added copies. `results_preserve/` is now ignored like
`results/`.
