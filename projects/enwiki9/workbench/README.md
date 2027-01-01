# Research workbench

**Archived on 2026-10-08.** The user stopped the entire project. Historical task
prompts and "go" instructions below do not authorize research or compute. Follow
the [retirement record](../operations/runtime/project_status.json); reopening
requires explicit user authorization.

Use [AGENTS.md](../AGENTS.md) for rules and permissions and
[ADAPTIVE_WORKFLOW.md](../ADAPTIVE_WORKFLOW.doc.jsonl) for all commands. Run them from
`gamma/projects/enwiki9/`. [PROMPTS.md](PROMPTS.doc.jsonl) supplies copyable task wording.

When the user says “go”, inspect current ownership and evidence with the manual's
[entry commands](../ADAPTIVE_WORKFLOW.doc.jsonl#start-and-find-records), then complete the
next justified action. A held gate can coexist with independent research.

| Task | Follow this part of the command manual |
| --- | --- |
| Find prior algorithms, failures, mixes, or tools | [Start and find records](../ADAPTIVE_WORKFLOW.doc.jsonl#start-and-find-records) |
| Research and choose a mechanism | [Discover and propose](../ADAPTIVE_WORKFLOW.doc.jsonl#discover-and-propose-algorithms) |
| Decide whether to keep testing, mutate, or change direction | [Decision rules](../ADAPTIVE_WORKFLOW.doc.jsonl#choose-testing-mutation-or-exploration) and [creative prompts](PROMPTS.doc.jsonl#creative-discovery) |
| Implement or change one mechanism | [Create](../ADAPTIVE_WORKFLOW.doc.jsonl#create) and [mutate](../ADAPTIVE_WORKFLOW.doc.jsonl#mutate) |
| Benchmark an exact codec | [Queue](../ADAPTIVE_WORKFLOW.doc.jsonl#queue) and [run](../ADAPTIVE_WORKFLOW.doc.jsonl#run) |
| Run a simulation, proxy, or diagnostic | [Queue a tool](../ADAPTIVE_WORKFLOW.doc.jsonl#queue) |
| Review results and preserve failures | [Record the discovery boundary](../ADAPTIVE_WORKFLOW.doc.jsonl#record-the-discovery-boundary) |
| Exercise reusable codec and packaging tools | [Executable comparison and release checks](../ADAPTIVE_WORKFLOW.doc.jsonl#executable-comparison-and-release-checks) |
| Publish evidence and hand off | [Cross-device operation](../ADAPTIVE_WORKFLOW.doc.jsonl#cross-device-operation) |

Browse results in the [ledger](../ledger/README.md), inspect the
[tool catalogue](../docs/tooling_inventory.doc.jsonl) before creating utilities, and keep
research conclusions in the [register](../docs/research_register.doc.jsonl). This area
holds task wording and pointers; it has no separate notebook, queue, or registry.
