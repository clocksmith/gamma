# Compare next-token predictions

Use `gamma comparison` to see how at least two models predict the next token
of the same text. Expect an interactive prompt. Each round extends one shared
text, so the models keep seeing the same passage.

## Run a comparison

[Install the toolkit and a backend](../../docs/REPOSITORY_LAYOUT.doc.jsonl#install-the-python-toolkit).
Run `gamma help comparison` for the command shape, or `gamma comparison --help`
for the parser's options. The equivalent module command is `python -m gamma comparison`.

For a local PyTorch comparison, set `MODEL_A` and `MODEL_B` to the absolute
paths of two different, already provisioned model directories. Each needs a
compatible tokenizer and weights. Use different final directory names, with
no trailing slash, and enough memory for both models at once.

```bash
gamma comparison --models "pytorch:${MODEL_A:?Set MODEL_A}" "pytorch:${MODEL_B:?Set MODEL_B}" --steps 5
```

The [argument parser](../game/cli/commands.py) accepts `--models` and
`--comparison-models`. Each argument is `engine:model`. Without an engine
prefix, Gamma assumes PyTorch. Without a model list, it asks you to select
models interactively.

**Both engines must expose logits.** Logits are the next-token scores from
which Gamma computes probabilities. The [capability registry](../engines/capability_registry.py)
marks PyTorch as providing logits. Gamma’s Ollama integration supports text
streaming and lacks logits.
The [validator](../core/model_validator.py) rejects a backend without logits.
If fewer than two eligible models load, the comparison stops. An older
top-level help example pairs PyTorch with Ollama and cannot satisfy this check.

## Follow one request

1. [`gamma.cli.main`](../cli.py) sends `comparison` to the [router](../core/cli_router.py).
   It passes `--comparison` to the game CLI.
2. [`run_comparison_mode`](../game/cli/main.py) parses model identifiers and
   calls [`ComparisonMode.load_models`](comparison_mode.py). Eligible backends
   come from [`get_engine`](../engines/engine_factory.py).
3. [`run_comparison`](comparison_mode.py) calls the [engine interface](../core/engine_interface.py)
   to encode the text, predict a token, read the five leading probabilities
   and decode the selected token. Each backend tokenizes the updated text again.

## Read the result

A strict majority of matching token text determines the next token. Otherwise
Gamma uses the highest-confidence model's choice by default. Adjust sampling
with `--temperature`, `--top-k` and `--top-p`. Attention display also depends
on backend support. The speed column times `predict_next` alone. Use the
[benchmark guide](../../docs/BENCHMARKING.doc.jsonl) for performance studies.

The current [implementation](comparison_mode.py) uses the last part of a model
path as its display and context key. Equal names can overwrite a context.
Leave `--player-choice-mode` off for paths containing a slash because the vote
counter uses the full model name while the displayed choices use short names.
