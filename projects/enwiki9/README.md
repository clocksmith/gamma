# enwiki9

## Local maintenance frontdoor

`pyproject.toml` selects existing Clockwork contract tests. From this directory:

```sh
PYTHONDONTWRITEBYTECODE=1 python3 -B -m pytest -p no:cacheprovider -c pyproject.toml
```

This is archive maintenance, not permission to resume experiments. Services under
`src/gamma_enwiki9` still resolve adjacent contracts, native source and retained
evidence in this checkout. This test configuration does not promise a portable
wheel or bundle historical artifacts into a package.

**Archived by user decision on 2026-10-08.** Active research and compute are
stopped. All 27 pending jobs are held; the lab refuses new research, queue release
and execution while archived. Source and evidence remain available for inspection.
Reopening requires explicit user authorization. See the
[retirement record](operations/runtime/project_status.json) and
[research register](docs/research_register.doc.jsonl). The descriptions below preserve
the historical objective and workbench; they are not instructions to resume.

**Retired on 2026-11-26.** The track is retired: artifacts stay read-only and no
new tools get built on it. No tracked result has complete score accounting and
none verifies a full 1G round-trip decode; the two endpoint428 #1 claims are
withdrawn. See the `retirement` entry in the
[retirement record](operations/runtime/project_status.json).

Compression research toward exact reconstruction of canonical enwik9's
1,000,000,000 bytes with a fully counted score at or below 96,000,000 bytes.
The stretch target is 95,000,000 complete bytes. Research prioritizes
[causal relational bindings](docs/causal_relational_grammar_20260920.doc.jsonl) between
decoder-built structure and content histories, with one native coding sequence.
The earlier 25%/75% working split is not an established composition or savings claim.
The [active objective](contracts/research/v4/objective-contract.json) defines the
proof. This is a provisional engineering target; the unchanged 105M, 99M and 90M
objectives remain historical. [Competitive provenance](operations/provenance/competitive_frontier_20260919.json)
separates published submissions, the official record, and contingent thresholds.

From `gamma/projects/enwiki9/`, begin with:

```bash
python3 tools/enwiki9_lab.py start
```

| Start here | Purpose |
| --- | --- |
| [Agent rules](AGENTS.md) | Permissions, evidence invariants, and ownership |
| [Command manual](ADAPTIVE_WORKFLOW.doc.jsonl) | Find records, research, create, benchmark, simulate, review, and publish |
| [Ledger](ledger/README.md) · [browser](ledger/index.html) | Algorithms, mixes, lineage, jobs, results, and source links |
| [Workbench](workbench/README.md) · [task prompts](workbench/PROMPTS.doc.jsonl) | Choose a concrete task or begin with “go” |
| [Tool catalogue](docs/tooling_inventory.doc.jsonl) | Discover existing implementations and utilities |
| [Research concepts](docs/research_concepts_50.doc.jsonl) | Fifty user-supplied concepts, source links and evidence boundaries |

```text
programs/     candidate implementations and metadata
operations/   proposals, frozen experiments, revisions, queue, and reflections
results/      measured artifacts and canonical run ledger
docs/         research decisions, portfolios, generated reports, and references
contracts/    objective, experiment, measurement, and evidence definitions
lib/          reusable predictor and measurement interfaces
tools/        execution, research, and reporting utilities
src/gamma_enwiki9/  maintained framework services behind the lab CLI
ledger/       generated browser and JSON projection of canonical records
workbench/    reusable task prompts and workflow pointers
```

Read the [algorithm guide](ALGORITHMS.doc.jsonl), [research register](docs/research_register.doc.jsonl),
or [historical technical reference](docs/reference/project_manual.doc.jsonl) as needed.
Current status and results belong in linked records and generated views. The
[component charter](CATSCAN.doc.jsonl) defines the project's authority and proof boundary.

The [architecture guide](docs/architecture/README.md) describes maintained source
roles, explicit closure resolution, historical verification, and the separate
project-local CI groups.
