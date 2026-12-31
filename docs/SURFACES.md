# What can I run or change?

| I want to… | Start here | Status |
| --- | --- | --- |
| Compare predictions | [Python toolkit](#compare-predictions) | Supported CLI feature with compatible models |
| Change the token game | [Browser app](#change-the-browser-game) | Static web application |
| Check an Inkling claim | [Self-Transform](#check-an-inkling-claim) | Research with measured results and open goals |

## Compare predictions

Use [`gamma comparison`](../gamma/comparison/README.md) or
`python -m gamma comparison`. The [setup guide](REPOSITORY_LAYOUT.md)
covers installation and model paths. For a model-free check, use
`gamma help comparison`. For inference, supply two provisioned models with
distinct names and backends that expose next-token scores.

[CLI](../gamma/cli.py) → [router](../gamma/core/cli_router.py) →
[model selection](../gamma/game/cli/main.py) →
[comparison loop](../gamma/comparison/comparison_mode.py) →
[engine interface](../gamma/core/engine_interface.py).

Edit the comparison loop to change how predictions are presented.
Check the [backend registry](../gamma/engines/capability_registry.py)
before promising an operation. Token streaming alone cannot support the
probability comparison. Keep [`gamma.py`](../gamma.py) a compatibility launcher.

## Change the browser game

Serve [`apps/web/`](../apps/web/README.md#development-static-only) as the web
root. [`index.html`](../apps/web/index.html) imports [`GammaApp`](../apps/web/app.js)
and calls `init()`. Edit those modules or the
[theme](../apps/web/styles/gamma-theme.css) directly.
[Firebase Hosting](../apps/web/firebase.json) serves that directory and
rewrites unmatched paths to `/index.html`. The game has no build step.
Keep `apps/web/dist/` out of version control. Previewing locally and
publishing are separate actions.

## Check an Inkling claim

The [research goal](../projects/self_transform/README.md#g4-specialization)
is to reproduce a useful capability with a compact, reversible change to
Inkling's weights. Read each result against the question it actually tested.

| Question | Observed result | Limit |
| --- | --- | --- |
| Can a LoRA help? | On the [16 Hemlock requests](../projects/self_transform/lora_function/RESULT.md), stock solved zero. [Two adapters](../projects/self_transform/inkling_warp_v15/HEMLOCK.md) each solved 15. | Four examples solved all 16. This establishes a gain over stock on that task. |
| Can a weight edit retain the repairs? | With the LoRA removed, [two 612-byte edits](../projects/self_transform/lora_function/RESULT.md#with-the-lora-removed-a-3524-byte-file-keeps-12-of-15-repairs-and-a-612-byte-one-keeps-7) kept 7/15 repairs for translation and 5/15 for arctangent after rescaling. Both undid exactly. | This exploratory rerun reused the same requests. It gives no evidence of a nonlinear advantage. |
| Did training change the outcome? | [Task-trained translations](../projects/self_transform/lora_function/RESULT.md#trained-on-the-task-612-bytes-of-translation-keeps-11-and-15-of-15-a-fold-does-not-beat-it) kept 11/15 and 15/15 repairs with different training orders. | The [runner](../projects/self_transform/lora_function/fold.py) altered the attention value projections at runtime. Recovering from that hook does not prove that edited weights were restored. |
| Is the edit cheaper? | On [one GPU panel](../projects/self_transform/inkling_warp_v15/PARTITION-RESULT.md), the scheduled edit averaged 127.82 s for 16 requests versus 129.77 s for cached examples. | The [1.50% difference](../projects/self_transform/inkling_warp_v15/PARTITION-PAIRS.md) missed that run's 5% target. A general cost advantage remains open. |
| Do skills compose? | In the [two-skill trial](../projects/self_transform/inkling_warp_v15/switch/RESULT.md), removal recovered the other skill's output and logit hash. Together they solved 2/8 pairs versus 7/8 with cached examples. | The requests branched independently from one checkpoint. Retaining both skills through live switches and using both in one answer remain open. |

[`inkling_warp_v15/verify.sh`](../projects/self_transform/inkling_warp_v15/verify.sh)
checks stored receipts and recounts results offline. It runs no inference.
That check alone cannot establish in-place weight changes or skill retention
through switches in one conversation.

For navigation edits, change this guide. Keep frozen study sources, protocols,
keys and receipts intact. An [active study](../projects/self_transform/README.md)
does not grant permission to run it.

[Glossary](GLOSSARY.md) · [Ownership](ARCHITECTURE.md) · [Restore retained evidence](REPOSITORY_LAYOUT.md#restore-retained-evidence)
