# Gamma

Gamma is a Python workbench for controlled experiments on model behavior.
Compare two models on the same passage, route tokens between them with
Mind Meld, or study whether a weight edit teaches a skill. Studies cover
distillation, reversible specialization, program composition and compression. The toolkit runs independently of Doppler, Fawn and Reploid.

[Start here](docs/SURFACES.doc.jsonl) · [Intent](INTENT.doc.jsonl) · [Goals](#project-goals) · [Component map](CATSCAN.doc.jsonl)

<!-- gamma-documents:start -->
## Reading the records

Each `*.doc.jsonl` stores a document as typed lines, including headings, tables,
code and line endings. Its first record holds the SHA-256 of the original bytes.
Node.js 22 can read either a record path or an older citation.

```sh
node tools/documents.mjs decode docs/SURFACES.md
node tools/document-view.mjs check
node tools/document-view.mjs loaders ../gamma-loaders
node tools/document-view.mjs view ../gamma-view
```

The last two commands require fresh directories outside this repository.
`loaders` exports the skill definitions, Claude commands and agent aliases.
`view` copies the Git index into a separate directory and reconstructs the
original paths for older tools, document links, and checksum verification.
Run software that expects the old paths from that directory, including the
Mandate build and frozen study readers. A sparse checkout exports only its
included files. Use a full checkout for a complete view. Recreate the view
after changing the index.

To update an editable document, decode it to a temporary file, edit the text,
then use `node tools/documents.mjs encode FILE` to produce the new record.
Keep frozen evidence and its checksums unchanged.
<!-- gamma-documents:end -->

## Quickstart: Toolkit and Multi-Engine Comparison

From the repository root, install `gamma-core` and `gamma-toolkit` in a
Python 3.10 or newer virtual environment. Help works without model weights.

```sh
python3 -m pip install ./gamma-core .
export GAMMA_WORKSPACE="$PWD"
python3 -m gamma help comparison
python3 -m gamma help mind-meld
python3 -m gamma help game
```

Set `GAMMA_WORKSPACE` to locate models and checkout tools. Provision
two models and install their backends separately. PyTorch, MLX, llama.cpp
and vLLM have engine adapters. Comparison requires raw next-token scores
called logits. Text-only HTTP wrappers cannot supply them.

```sh
python3 -m gamma comparison
```

[Installation](docs/REPOSITORY_LAYOUT.doc.jsonl) · [Engine setup](gamma/engines/README.md) · [Comparison example](gamma/comparison/README.md) · [Mind Meld](gamma/mind_meld/README.md)

## Architecture: Toolkit, Research Contracts, and Evidence

The CLI and shared Python libraries support experiments.
Applications have their own entry points. Each study fixes its dataset,
metric, budget and baseline before evaluation. Preserve run receipts,
including failures, so readers can trace each scoreboard result to its
original conditions.

Gamma maintains Gammatron, a standalone JavaScript service for workspace
coordination and recovery. It runs on stock Chromium by default. Fawn owns
the optional browser build and Doe handles GPU execution when selected.
The workspace imports no research code.

```mermaid
flowchart TB
    accTitle: Workbench authority and evidence flow
    subgraph R["Contracted research"]
        C["Pinned contract and dataset"] --> S["Study in projects/"]
    end
    subgraph T["Supported toolkit and apps"]
        A["gamma · gamma-core · apps/"]
    end
    C --> A
    subgraph E["Retained evidence and archives"]
        B["Append-only receipts"] --> Q["Qualification tables"]
        H["Retired studies · enwiki9"]
    end
    A --> B
    S --> B
    subgraph P["Independent runtimes · No study imports"]
        W["Gammatron workspace"] -->|Optional| F["Fawn and Doe"]
        N["Reploid"] -->|Model adapter| D["Doppler"]
    end
```

[Architecture](docs/ARCHITECTURE.doc.jsonl) · [Toolkit](gamma/) · [Core primitives](gamma-core/README.md) · [Applications](apps/README.md) · [Research projects](projects/README.md) · [Workspace](projects/workspace/README.md)

## Research Tracks: Verified Findings vs. Open Hypotheses

**Active.** Inkling studies reversible weight edits. Rung 2 results include
compact edits and exact rollback of quantized weights. Goals G1–G6 remain
open. Rung 3 requires a reproducible advantage over strong alternatives,
including prompting and separate adapters, at matched quality or cost.

**Archived.** Algorithm Solver explored BITS vocabularies from 4 to 12 bits.
After `3525aea16`, composition paused. D1–D3 prioritized solutions, independent
qualification and retrieval. Gamma archived enwiki9 on 2026-10-08 and
formally retired it on 2026-11-26. Lower loss or a smaller encoding alone cannot establish
a new capability.

[Inkling findings](projects/self_transform/README.md#project-goals) · [Rollback experiment](projects/self_transform/inkling_warp_v8/README.md) · [Research milestones](projects/self_transform/INTENT.doc.jsonl) · [Algorithm Solver contract](projects/algorithm_solver/contracts/algorithm_solver_goals_v2.json) · [BITS checkpoint](#historical-owner-priority-2026-10-25) · [Archive](projects/enwiki9/workbench/README.md) · [Retirement record](projects/enwiki9/operations/runtime/project_status.json)

## Component Index and Guides

Use the generated index to find the charter for the component you plan
to change. The integration guide covers engines and MCP. Each standalone
application documents its own setup.

[Component index](docs/COMPONENT_INDEX.doc.jsonl) · [Integration guide](docs/integration-guide.doc.jsonl) · [Token game](gamma/game/README.md) · [Mandate 2038](apps/mandate-2038/README.md) · [Contributing](AGENTS.md) · [MIT license](LICENSE)

## Project goals

<details>
<summary>Gamma Goals</summary>

<!-- project-goals:start -->

## Mission & Thesis

Gamma is an empirical workbench for model evaluation, distillation, capability
transfer, backend comparison and algorithmic composition research. Model and
program behavior must be supported by reproducible evidence, not inferred from
an attractive interface or a compact encoding. Research ambitions and measured
capabilities remain separate.

## Intended Beneficiaries

Researchers compare models, programs and reusable languages under explicit
contracts. People explore binary code composition through BITS. Autonomous
systems consume independently qualified capabilities. Gamma supplies research methods and evidence. Its standalone workspace is
a production exception: Gamma owns workspace coordination and recovery, while
Fawn and Doe own their browser and GPU capabilities. Workspace releases do not
import research programs.

<!-- goals: generated from the private Mesh registry -->
## Desired Outcomes

The [versioned goal contract](projects/algorithm_solver/contracts/algorithm_solver_goals_v2.json)
defines these five families and aliases historical goal IDs without rewriting
old results. JavaScript and Python qualify independently.

1. **Recognition.** **1a** retrieves separately qualified implementations for a
   known specification. **1b** answers one informal description or abstains,
   with zero clarification questions. **1c** expands qualified coverage and
   improves complete retrieval, verification and serving latency.
2. **Reusable languages and joint optimization.** **2a** develops versioned
   64/128/256-entry exact-string vocabularies, with separate compression-first
   and human-readable policies. **2b** jointly optimizes correct algorithms,
   source and dictionaries; successors must satisfy the problem contract, not
   reproduce original source bytes. **2c** studies macros, typed AST constructors
   and editor actions as separate, fully charged representations.
3. **Human BITS fluency and independent solving.** **3a** measures learning and
   retention of stable mappings. **3b** measures solving unfamiliar problems
   without a guide. **3c** compares complete interaction time, inputs, errors and
   corrections with ordinary coding. Playback and interface tests do not prove
   human fluency or independent solving.
4. **Autonomous composition.** **4a** assembles known-problem solutions, reporting
   macro and literal tracks separately. **4b** freezes vocabulary and procedure
   before reserved unseen variants/families. **4c** explores neural primitives
   under the same correctness, cost and evaluation gates. No human steering or
   query-time autoregressive source generation counts as these achievements.
5. **Publication-quality research.** **5a** seeks a defensible novel mechanism
   under existing M6 review gates. **5b** seeks matched literature-leading results
   under existing M5 gates. Neither a proposed target nor internal readiness
   guarantees novelty, venue acceptance or permission to submit.

## Current owner priority (2026-12-24)

[Inkling / Self-Transform](projects/self_transform/README.md#project-goals) is Gamma's
active research priority. Pursue G1 self-awareness, G2 intervention, G3
learning, G4 specialization, G5 independence and G6 recursive improvement
in that order, parallelizing independent work without changing frozen tests.
BITS and `algorithm_solver` remain archived/historical evidence tracks
unless separately reopened.
<!-- end goals -->

## Historical owner priority (2026-10-25)

Goals 1a/1b/1c and a complete consistently represented JavaScript/Python catalogue
now lead the [prospective roadmap](projects/algorithm_solver/catalogue/ROADMAP-v1.doc.jsonl).
Its eligible universe is independent of current source availability. The literal
frontier additionally investigates 16/32-entry (4/5-bit) profiles alongside 64/128/256;
partial coverage remains explicit. Historical M1–M6 gates/results are preserved,
and original compact-library M1 remains unmet. This priority change does not
reclassify protected populations or qualify an existing result retroactively.

The owner's 2026-10-27 coverage extension additionally compares 512/1024/2048/4096
entries (9–12 bits), retaining complete-program coverage, selection costs and
singleton usage separately. These wider profiles cannot satisfy original M1's
256-entry limit. More slots do not authorize new source access or publication.

The owner's subsequent 2026-10-27 direction pauses composition work. Preserve
the `3525aea16` wider-profile checkpoint; prioritize completing solutions,
independent qualification and retrieval (D1–D3). Wider dictionaries do not
complete those goals. Resume composition only on further owner direction.

## Counted spelling extension (2026-10-27)

The owner chose long fragments with a separately charged spelling mode for BITS.
The [hybrid codec](projects/algorithm_solver/literals/fragment-spelling-v1/README.md)
reserves a mode code and charges every byte, transition and interaction control.
Keep its representation identity and costs separate from pure-literal profiles;
no source qualification, protected reservation or M1 threshold changes implicitly.

## Operating Loops

On 2026-11-09 the owner explicitly resumed the bounded
[64/128/256-entry macro/fragment comparison](projects/algorithm_solver/literals/macro-fragment-compare-v1/CONTRACT.doc.jsonl).
This authorizes matched representation measurements on the existing exposed
development partition, including a separately unqualified compact-Python
diagnostic. It does not reopen protected populations or imply a new autonomous
solver, native qualification, publication, or a broader priority change.

Freeze contracts and budgets; execute bounded experiments; independently verify
outputs and costs; preserve failures; rebuild reports; choose the next hypothesis.
Joint composition alternates qualified source alternatives and vocabulary search.
Keep execution separate from reporting. Existing model evaluation, distillation
and SAME-R workflows retain their named contracts and evidence requirements.

## Strategic Constraints

Preserve original sources, runtime/test hashes, licenses, protected populations,
legacy goal IDs and all [M1–M6 thresholds](projects/algorithm_solver/literals/MILESTONES.doc.jsonl).
Exact literal decoding reconstructs each selected successor. Qualify behavior,
mutation/alias, numeric/Unicode and complexity against the pinned problem
contract; finite tests are evidence, not proof. Count helpers, operands, framing,
decoders, models and interaction controls. Keep recognition, representation,
human solving and autonomous solving independently measured.

The [experiment index](projects/algorithm_solver/literals/INDEX.doc.jsonl),
[research protocol](projects/algorithm_solver/literals/RESEARCH.doc.jsonl) and existing
status documents hold changing results. Follow [INTENT](INTENT.doc.jsonl) and
[component charters](CATSCAN.doc.jsonl). The
[enwiki9 project](projects/enwiki9/operations/runtime/project_status.json) remains
retired by owner decision on 2026-10-08; preserve its archive and require explicit
owner reopening before research or execution.

## Explicit Exclusions

No hidden answer lookup presented as composition, uncounted source channels,
unverified capability claims, or automatic publication. Gamma does not own
production inference, compiler correctness, editor hosting or general-purpose
multi-tenant cloud services. Workspace-specific recipe storage and sync are in scope. Goal organization alone authorizes no new training, downloads,
protected scoring, deployments or external submissions.

<!-- project-goals:end -->

</details>
