# Gamma architecture

Use this page to find the owner of a change. For installation, paths, workspace
selection and recovery, see the [repository layout](REPOSITORY_LAYOUT.md).

## Python toolkit

The installed `gamma` command and `python -m gamma` both call
[`gamma.cli.main`](../gamma/cli.py). The [command router](../gamma/core/cli_router.py)
dispatches each request to its workflow. The checkout's [`gamma.py`](../gamma.py)
is a compatibility launcher.

| Change | Owner | Dependency |
| --- | --- | --- |
| Parse and dispatch a command | [CLI](../gamma/cli.py) and [router](../gamma/core/cli_router.py) | Call the selected workflow with its arguments. |
| Choose models, present predictions or coordinate generation | [Game](../gamma/game/CATSCAN.md), [comparison](../gamma/comparison/CATSCAN.md) and [Mind Meld](../gamma/mind_meld/CATSCAN.md) | Ask the [factory](../gamma/engines/engine_factory.py) for an engine. |
| Define the common engine operations | [`LLMEngine`](../gamma/core/engine_interface.py) | [Backends](../gamma/engines/CATSCAN.md) implement the interface and declare [capabilities](../gamma/engines/capability_registry.py). |
| Set workloads and measure them | [Python benchmarks](../gamma/benchmarks/CATSCAN.md) | Consume engine results under a named test protocol. |

For example, comparison needs next-token scores (logits). Its
[loader](../gamma/comparison/comparison_mode.py) checks for that capability
before loading a model. Streaming text alone cannot supply those scores.

The toolkit depends on the separately packaged [gamma-core](../gamma-core/CATSCAN.md)
through a [Python adapter](../gamma/core/gamma_core_adapter.py). Shared engine,
game and UI primitives belong in that package. Command routing and research
policy stay with their respective owners in Gamma.

## Apps and tools

- The [web game](../apps/web/CATSCAN.md) loads browser modules directly from
  [its HTML entry point](../apps/web/index.html). It has its own inference
  runtime and static hosting configuration.
- The [MCP server](../apps/mcp-server/README.md) owns its integration surface.
- The [language benchmark](../tools/codegen-bench/README.md) owns its Node
  runtime and dependencies. The Python [codegen dispatcher](../gamma/core/command_router.py)
  starts that workspace as a separate process.

## Research

[Projects](../projects/CATSCAN.md) own their protocols, implementations and
claims. For example, [distillation](../projects/distillation/README.md) owns its
embedding and translation pipelines. A study's result applies to its tested
setup. Supporting a toolkit command carries no permission to run a study.

Find the nearest component charter in the [component index](COMPONENT_INDEX.md).
