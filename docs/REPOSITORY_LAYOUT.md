# Gamma repository layout

[Architecture](ARCHITECTURE.md) explains who owns each change. This page
covers installation, file locations, workspace selection and restoration.

## Install the Python toolkit

From the repository root, with Python 3.10 or newer in an active virtual
environment, install both local packages.

```bash
python -m pip install ./gamma-core .
gamma help comparison
python -m gamma help comparison
```

The [console script](../pyproject.toml) names `gamma.cli:main`. The
[module launcher](../gamma/__main__.py) calls the same [function](../gamma/cli.py).
Both help commands work without model weights. Some help banners still say
`gamma.py`. Use `gamma` or `python -m gamma` from an installed environment.

For inference, install the chosen backend's dependencies and provision the
models separately. For local PyTorch, replace `.` in the installation command
with `'.[pytorch]'`. See the [comparison guide](../gamma/comparison/README.md)
for model requirements.

## Workspaces and packages

| Location or setting | What it controls |
| --- | --- |
| [`gamma/`](../gamma/CATSCAN.md) | The `gamma-toolkit` wheel includes the CLI and [Mind Meld presets](../gamma/mind_meld/configs/). Keep model files and generated reports outside the installed package. |
| [`gamma-core/`](../gamma-core/pyproject.toml) | Independently packaged engine, game and UI primitives. The [adapter](../gamma/core/gamma_core_adapter.py) can use the adjacent `gamma-core/src` in a checkout or the installed packages. |
| `GAMMA_CORE_SRC_PATH` | Optional development override pointing to a specific `gamma-core/src` directory. Relative paths resolve from the current working directory. Leave it unset for normal installation. |
| `GAMMA_WORKSPACE` | Sets the [workspace root](../gamma/core/models/model_paths.py) for model lookup and checkout tools. Without it, Gamma uses the source checkout when available, otherwise the current directory. |
| [`tools/codegen-bench/`](../tools/codegen-bench/README.md) | The Node language benchmarks require a checkout and their own dependencies. An installed CLI can use `GAMMA_WORKSPACE` to find that checkout. Edit `reporting/` for report code and keep generated `reports/` separate. |

## Compatibility launchers

Use the public command in the first column. Existing scripts can still call
these checkout files. Follow the implementation link to change behavior.

| Public command | Compatibility launcher | Implementation |
| --- | --- | --- |
| `gamma` | [`gamma.py`](../gamma.py) | [`gamma/cli.py`](../gamma/cli.py) |
| `gamma benchmark` | [`tools/benchmark_model_speed.py`](../tools/benchmark_model_speed.py) | [benchmark command](../gamma/commands/benchmark_model_speed.py) |
| `gamma list` | [`tools/list_models.py`](../tools/list_models.py) | [model listing](../gamma/commands/list_models.py) |
| `gamma select` | [`tools/engine_selector.py`](../tools/engine_selector.py) | [engine selection](../gamma/commands/engine_selector.py) |
| `gamma mind-meld` | [`tools/run_mind_meld_cli.py`](../tools/run_mind_meld_cli.py) | [Mind Meld command](../gamma/commands/run_mind_meld_cli.py) |

Other files have different jobs. [`tools/bench.py`](../tools/bench.py)
implements its own benchmark. [`run_gamma.sh`](../run_gamma.sh) sets
hardware-specific ROCm overrides before calling the compatibility script.

## Applications and studies

[Apps](../apps/README.md) package their own source and resources, including
[Mandate 2038](../apps/mandate-2038/README.md). The
[web game](../apps/web/README.md) serves static files from `apps/web/`.

[Research projects](../projects/README.md) document their own prerequisites.
Algorithm Solver needs its adjacent catalogue and contracts. Distillation and
reconfiguration have separate pipelines. Each [Self-Transform study](../projects/self_transform/README.md)
keeps its own implementation and protocol.

## Restore retained evidence

Use the [relocation map](path-relocations-20261116.json) to find current code.
To reproduce an earlier result, use the revision, paths and digests in the
original receipt. A new implementation at a similar path can differ.

For archived enwiki9 outputs, follow the [restoration guide](../projects/enwiki9/docs/archive-maintenance/README.md)
and its catalog. Restore into an isolated directory, verify the recorded size,
mode and digest, and keep restored binaries out of commits. The
[restore tool](../tools/retained_artifacts.py) can use local Git objects.
Its optional `--fetch` permits network retrieval. Restoring a file grants no
authority to resume the retired study.

Keep original receipts, required fixtures, source and unclassified outputs.
Published Git history backs the retained objects. Removing a tracked copy
does not shrink existing history. Any future history purge would require
independent verification of every migrated object first.
