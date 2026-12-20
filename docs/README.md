# GAMMA Documentation

Start with [what to run or change](SURFACES.md) for the Python comparison
command, the web game and the Self-Transform studies. The [glossary](GLOSSARY.md)
distinguishes software features, research evidence and run permissions.

## Architecture Map

| Topic | Canonical doc |
|---|---|
| Component authority and recursive intent | [COMPONENT_INDEX.md](COMPONENT_INDEX.md) |
| Boundaries and dependencies | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Installation, workspace, compatibility launchers and recovery | [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.md) |
| Engine internals | [ENGINE_ARCHITECTURE.md](ENGINE_ARCHITECTURE.md) |
| Model format compatibility | [MODEL_FORMATS.md](MODEL_FORMATS.md) |
| Benchmarking workflows | [BENCHMARKING.md](BENCHMARKING.md) |
| SAME-R: swappable approaches, matched evaluation, replication, and capability transfer | [../projects/samer/README.md](../projects/samer/README.md) |
| Verifier-guided learning, RLVR, prompt optimization, and experiment states | [VERIFIER_GUIDED_LEARNING.md](VERIFIER_GUIDED_LEARNING.md) |
| Tinker-trained adapter portability and browser selection | [../projects/samer/domains/tinker_browser/README.md](../projects/samer/domains/tinker_browser/README.md) |
| Cross-repository experiment register | [../projects/samer/experiments/README.md](../projects/samer/experiments/README.md) |
| Translation distillation ops + leaderboards | [../projects/distillation/translation/README.md](../projects/distillation/translation/README.md) |
| Integrations/API usage | [integration-guide.md](integration-guide.md) |
| Mind Meld usage + status | [../gamma/mind_meld/README.md](../gamma/mind_meld/README.md) |
| Runtime optimization tips | [optimization-guide.md](optimization-guide.md) |
| Natural-language command patterns | [NATURAL_LANGUAGE_COMMANDS.md](NATURAL_LANGUAGE_COMMANDS.md) |

## Fast Entry Points

- Project overview: [../README.md](../README.md)
- Engine setup and support matrix: [../gamma/engines/README.md](../gamma/engines/README.md)
- Tooling commands: [../tools/README.md](../tools/README.md)
- [Applications](../apps/README.md)
- [Research projects](../projects/README.md)
- [One More Question concept](one-more-question-concept.md)

## Documentation Conventions

1. Keep exactly one canonical page per topic.
2. Put runnable command examples in the canonical page only.
3. Use repo-relative paths, not machine-specific absolute paths.
4. If behavior changes, update docs in the same change.
