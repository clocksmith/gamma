# Gamma

Gamma is a Python workbench for controlled experiments on model behavior.
Compare two models on the same passage, route tokens between them with
Mind Meld, or study whether a weight edit teaches a skill. Studies cover
distillation, reversible specialization, program composition and compression. The toolkit runs independently of Doppler, Fawn and Reploid.

[Start here](docs/SURFACES.md) · [Intent](INTENT.md) · [Goals](GOALS.md) · [Component map](CATSCAN.md)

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

[Installation](docs/REPOSITORY_LAYOUT.md) · [Engine setup](gamma/engines/README.md) · [Comparison example](gamma/comparison/README.md) · [Mind Meld](gamma/mind_meld/README.md)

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

[Architecture](docs/ARCHITECTURE.md) · [Toolkit](gamma/) · [Core primitives](gamma-core/README.md) · [Applications](apps/README.md) · [Research projects](projects/README.md) · [Workspace](projects/workspace/README.md)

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

[Inkling findings](projects/self_transform/GOALS.md) · [Rollback experiment](projects/self_transform/inkling_warp_v8/README.md) · [Research milestones](projects/self_transform/INTENT.md) · [Algorithm Solver contract](projects/algorithm_solver/contracts/algorithm_solver_goals_v2.json) · [BITS checkpoint](GOALS.md#historical-owner-priority-2026-10-25) · [Archive](projects/enwiki9/workbench/README.md) · [Retirement record](projects/enwiki9/operations/runtime/project_status.json)

## Component Index and Guides

Use the generated index to find the charter for the component you plan
to change. The integration guide covers engines and MCP. Each standalone
application documents its own setup.

[Component index](docs/COMPONENT_INDEX.md) · [Integration guide](docs/integration-guide.md) · [Token game](gamma/game/README.md) · [Mandate 2038](apps/mandate-2038/README.md) · [Contributing](AGENTS.md) · [MIT license](LICENSE)
