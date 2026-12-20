# CATSCAN: Gamma Python runtime

Parent: [Gamma](../CATSCAN.md)

## Target

Execute Gamma's supported interactive, comparison, benchmark, and coordination commands through explicit Python interfaces.

## Authority

- Owns runtime orchestration and shared Python behavior under `gamma/`.
- Does not own research-lane policy or standalone package contracts.

## Scope

- The [command router](core/cli_router.py) selects a workflow. The
  [engine interface](core/engine_interface.py) defines common operations and
  the [registry](engines/capability_registry.py) records backend capabilities.
- The [core adapter](core/gamma_core_adapter.py) connects the toolkit to the
  independently packaged [gamma-core](../gamma-core/CATSCAN.md).

## Contracts

- The installed [`gamma` command](../pyproject.toml) and
  [`python -m gamma`](__main__.py) call [`gamma.cli.main`](cli.py).
  [`gamma.py`](../gamma.py) is a compatibility launcher.
- [Workspace and source settings](../docs/REPOSITORY_LAYOUT.md#workspaces-and-packages)
  control resource lookup and development imports.
- Output: Typed runtime behavior, errors, events, and command results.

## Invariants

- Unsupported behavior remains explicit; no hidden engine or command fallback.
- Component outputs preserve the caller's named model, workload, and settings.
- Engine, game, benchmark, comparison, and Mind Meld responsibilities remain separable.

## Acceptance

- Commands route to the declared surface and runtime configuration remains valid.
- Evidence: [router test](../tests/test_command_router.py) and [core configuration test](../tests/test_core_config.py).

## Non-goals

- Owning domain experiment conclusions or generated research evidence.

## Freedom

Any mechanism is permitted if it preserves these boundaries and passes the acceptance evidence.
