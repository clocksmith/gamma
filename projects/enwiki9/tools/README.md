# enwiki9 Tool Router

`tools/` is a stable compatibility surface. Tests, receipts, and operator
commands invoke these filenames directly, so existing tools are grouped by
purpose here instead of being mass-moved.

## Primary Entry Point

Start with `enwiki9_lab.py start` for agent orientation and
`enwiki9_lab.py records` for bounded searches and candidate history.
Use the same CLI to propose and claim algorithms, create, clone, mutate,
queue, adaptively select gates, run parallel workers, inspect durable state,
and refresh generated views:

```bash
python3 projects/enwiki9/tools/enwiki9_lab.py --help
```

See `../ADAPTIVE_WORKFLOW.md` for the operating loop.

## Start Here

| Task | Entry point |
|---|---|
| Adaptive experiment loop | `enwiki9_lab.py` |
| Agent entry, record search, and review backlog | `enwiki9_lab.py start`, `enwiki9_lab.py records` ([manual](../workbench/README.md)) |
| Searchable local ledger and JSON export | `enwiki9_ledger.py` ([guide](../ledger/README.md)) |
| Candidate revision and immutable blob binding | `enwiki9_candidate_revisions.py` |
| Project-local Python source closure | `enwiki9_python_source_closure.py` |
| Terminal reflection and lifecycle-safe evidence ranking | `enwiki9_reflections.py` |
| Objective and receipt validation | `research_contracts.py` |
| Count and stage a dependency closure | `enwiki9_dependency_closure.py` |
| Sealed full-1G package replay | `enwiki9_clean_room_replay.py` |
| Release evidence router | `enwiki9_release_receipts.py` |
| Frozen F/O DELTA-MIDAS residual attribution | `nncp_delta_midas_deep_residual.py` |
| Prospective decoder-visible DELTA-MIDAS probe | `nncp_delta_midas_decoder_feature_probe.py` |
| HARM-Delta sparse input ABI fixture | `harm_delta_sparse_input_abi_q0_v1.py` |
| HARM-Delta scope-coordinate mapper fixture | `harm_delta_scope_coordinate_mapper_q0_v1.py` |
| Direct-F32 DELTA-MIDAS named-gradient retry | `nncp_delta_midas_named_midpoint_gradient_q3.py` |
| Current operator status | `enwiki9_status_receipt.py` |
| Candidate filesystem audit | `candidate_audit.py` |
| Candidate triage | `candidate_triage.py` |
| Refresh routine views / explicitly audit historical reports | `enwiki9_normalize_receipts.py --profile routine` / `--profile full` |
| Run with process-tree resource guard | `run_with_rss_guard.py` |
| Record reviewed terminal arms / legacy driver metadata | `record_driver_result.py --terminal-index` / `--result` ([manual](../ADAPTIVE_WORKFLOW.doc.jsonl#record-a-closed-comparison)) |
| Decide or continue a cmix21 gate | `cmix21_gate_decider.py`, `cmix21_continue_active_gate.py` |
| Rebuild the run ledger | `backfill_run_ledger.py` |
| Freeze a predicate-preserving implementation retry | `enwiki9_freeze_implementation_retry.py` |

`next-experiment` overlays each developed proposal with its candidate metadata
and durable queue history. A candidate is excluded when it is already pending
or running, has a held/negative/retired status, or has a newer terminal job
that has not yet received a reflection. Reflected `retry` and `next-gate`
candidates remain eligible; proposals that have not yet been developed have no
candidate lifecycle to inspect.

New implementation retries automatically use the strict output manifest and
must declare each newly retained artifact with `--additional-output`. The
frozen contract then requires its terminal result to bind every declared output
except the result itself exactly once; `--strict-output-manifest` remains an
explicit compatibility spelling. When both implementation entries are Python,
the freezer automatically hashes their project-local runtime source closure into
the prospective input manifest and names the runner and materializer as closure
roots. That closure includes recursively imported modules under `tools/` and,
when `research_contracts.py` is reachable, the retained v1 contracts and active v2 objective JSON under
`contracts/research/`; `--bind-python-source-closure` makes that requirement
explicit. An
implementation-only retry may retain extra diagnostic
observations with `--additional-measurement ID=UNIT=DEFINITION`; this does not
change the inherited promotion or kill predicates. A correction that adds a
new validity oracle may bind stricter consequences with
`--additional-promotion-predicate` and `--additional-kill-predicate`, each using
`ID=MEASUREMENT=OPERATOR=JSON_THRESHOLD`; `--additional-invariant` records the
corresponding durable condition without rewriting inherited science.
When a failed negative control is the implementation defect, use
`--replace-negative-control-id` together with the replacement control fields;
the optional negative-control measurement fields and exact
`--replace-invariant OLD=NEW` spelling keep the inherited contract internally
consistent without weakening any decision predicate.

## Filename Families

| Pattern | Purpose |
|---|---|
| `enwiki9_*`, `candidate_*`, `*_audit.py`, `*_ledger.py` | Status, inventory, evidence, and maintenance |
| `run_*`, `continue_*`, `seal_*`, `*_gate*.py` | Execution, continuation, proof sealing, and promotion gates |
| `fx2_*`, `cmix21_*`, `endpoint*` | FX2/cmix integration and endpoint experiments |
| `wrt_*` | WRT parsing, traces, transforms, and residual models |
| `wikiir_*` | Reversible WikiIR transforms and structural probes |
| `streaming_retrieval_*`, `*_shadow.py` | Retrieval and exact shadow evaluation |
| `page_*`, `*_teacher*`, `embedding_*` | Ordering and offline teacher discovery |
| `build_*`, `package_*` | Reproducible artifacts and source packaging |

The detailed per-file catalog and lock-safety notes are in
`../docs/tooling_inventory.md`.

## Placement Rules

- Keep established tool paths stable.
- Put generated probe outputs in `../results/probes/`.
- Put durable queue inputs in `../operations/queues/`.
- Put handoff artifacts in `../docs/handoffs/`.
- Put runtime logs and transient status snapshots in `../run_logs/`.
- Add every new tool to `docs/tooling_inventory.md`.
- State whether a tool can launch a compressor and which memory, process, and
  output-path guards it uses.

`nncp_delta_midas_deep_residual.py` cannot launch a compressor or teacher. It
reads two hash-bound retained traces, refuses to overwrite its result boundary,
and emits a zero-credit experiment receipt with a copy of the executed analyzer.
`nncp_delta_midas_decoder_feature_probe.py` likewise cannot launch a compressor
or teacher; it fits only its frozen train partition and emits sealed validation,
test, shifted-control, quantized-payload, and causal-feature evidence.

`harm_delta_sparse_input_abi_q0_v1.py` cannot launch a compressor, read the
canonical corpus, or inspect the active HORIZON scientific output. It runs a
snapshot-bound generated fixture for the HSP1 sparse parent and HGS1 physical
seed formats, demands exact GSRT2/HSP1 repeat and parent-coordinate coverage,
and rejects the prospectively frozen malformed-input controls. Its result is
zero-credit infrastructure evidence only.

`harm_delta_sparse_parent_materializer_q0_v1.py` likewise exposes only a
snapshot-bound generated fixture. It verifies the exact CMX21P1 byte mapping,
selects every and only GSRT2 event-type-3 coordinate, emits repeated HSP1, and
binds a domain-separated truth/probability transcript witness. It has no
compressor, corpus, live-HORIZON, retained-gain, or archive authority; a later
production runner must first verify the terminal HORIZON router.

`harm_delta_horizon_field_entry_observer_q0_v1.py` exposes only a
snapshot-bound generated fixture for HARM's physical G source. It strictly
compiles the frozen oldest-anchor observer, samples only causal GSRT2
event-type-2 coordinates before truth, compares A/B output with an independent
state machine, bridges the rows through measured HGS1, and checks eight
fail-closed corruptions. It accepts no production paths and has no compressor,
corpus, live-HORIZON, retained-gain, archive, or objective authority.

`harm_delta_scope_coordinate_mapper_q0_v1.py` exposes only a snapshot-bound
generated Endpoint428 inverse fixture. It checks the prospective lower-bound
raw-to-WRT law, MSB-first coder bounds, complete mapping-transcript and
future-state digests, two-process identity, an independent reference, and
eight fail-closed corruptions. It accepts no production paths and has no
compressor, corpus, live-HORIZON, retained-gain, archive, or objective
authority.

`nncp_delta_midas_named_midpoint_gradient_q3.py` launches the closed NNCP
teacher twice and is zero-credit attribution work. Run it only through a
revision-bound `enwiki9_lab.py enqueue-tool` job wrapped by
`run_with_rss_guard.py`; the experiment must declare its candidate result tree
as guarded scratch. Its q3 materializer cannot launch a process and changes only
the named-gradient squared-energy observation. It records LibNC's fused F32
squared-sum beside an explicit BF16-to-F32 multiply-and-sum reference; codec
probabilities and updates are unchanged. Native stderr streams directly to the
declared per-encode log, so live progress and failures remain inspectable.
Before native work, q3 requires the production attribution, bridge, exact
midpoint patch, and retained F comparator to be their direct prospectively
hash-bound inputs. It also requires retained F to match the path, byte count,
and digest in the legacy attribution receipt. Before reading q2's low-precision
summary, q3 requires its decision, detail, and terminal incomplete-evidence
reflection to match the prospectively hash-bound inputs and requires that
reflection to authorize `retry`; the same check repeats before q2's diagnostic
summary is consumed.
Every declared q3 output must remain directly inside its candidate result
boundary and must be absent before execution, so a failed partial run cannot be
silently resumed as an independent repeat.
Its incremental source archive uses the same resolved closure and canonical tar
ownership, mode, and timestamp metadata so filesystem metadata cannot change the
artifact hash. Immediately before packaging, every member must still equal its
prospectively frozen input hash; a concurrent workspace edit fails the run.

`enwiki9_python_source_closure.py` cannot launch a process. It recursively
resolves imports that exist under `tools/`; if that graph reaches
`research_contracts.py`, it also includes every runtime JSON file under
`contracts/research/v1/`. It emits the resulting paths and SHA-256 digests and
lets multi-module experiment runners use the same prospectively declared source
set in their terminal source package. Patches, models, corpus fragments, and
other experiment-specific data remain explicit additions to the experiment and
package.

`enwiki9_dependency_closure.py` cannot launch a compressor. It copies one exact
candidate tree into a new bundle, rejects symlinks and special files, hashes and
counts every member, binds explicit dependencies and SPDX identifiers, and
validates the resulting manifest.

`enwiki9_clean_room_replay.py` launches only the manifest's frozen commands. It
uses these placeholders: `{package}`, `{entry_point}`, `{corpus}`, `{archive}`,
`{restored}`, and `{scratch}`. Build and decode commands cannot contain
`{corpus}`. Compression must name `{corpus}` and `{archive}`; decompression must
name `{archive}` and `{restored}`. The tool builds three fresh copies in sealed
bubblewrap namespaces, exposes the corpus only to the two compression runs,
uses `taskset` plus `run_with_rss_guard.py` for the three runtime phases, and
retains a fail-closed diagnostic attempt if execution cannot compose a receipt.
`enwiki9_release_receipts.py` cannot launch a compressor. It discovers only the
canonical `results/<candidate>/release/<receipt>/` layout and regenerates a
structure-only index; a release claim must still validate every referenced file.
