# GAMMA Documentation

Start with [what to run or change](SURFACES.doc.jsonl) for the Python comparison
command, the web game and the Self-Transform studies. The [glossary](GLOSSARY.doc.jsonl)
distinguishes software features, research evidence and run permissions.

## Architecture Map

| Topic | Canonical doc |
|---|---|
| Component authority and recursive intent | [COMPONENT_INDEX.md](COMPONENT_INDEX.doc.jsonl) |
| Boundaries and dependencies | [ARCHITECTURE.md](ARCHITECTURE.doc.jsonl) |
| Installation, workspace, compatibility launchers and recovery | [REPOSITORY_LAYOUT.md](REPOSITORY_LAYOUT.doc.jsonl) |
| Engine internals | [ENGINE_ARCHITECTURE.md](ENGINE_ARCHITECTURE.doc.jsonl) |
| Model format compatibility | [MODEL_FORMATS.md](MODEL_FORMATS.doc.jsonl) |
| Benchmarking workflows | [BENCHMARKING.md](BENCHMARKING.doc.jsonl) |
| SAME-R: swappable approaches, matched evaluation, replication, and capability transfer | [../projects/samer/README.md](../projects/samer/README.md) |
| Verifier-guided learning, RLVR, prompt optimization, and experiment states | [VERIFIER_GUIDED_LEARNING.md](VERIFIER_GUIDED_LEARNING.doc.jsonl) |
| Tinker-trained adapter portability and browser selection | [../projects/samer/domains/tinker_browser/README.md](../projects/samer/domains/tinker_browser/README.md) |
| Cross-repository experiment register | [../projects/samer/experiments/README.md](../projects/samer/experiments/README.md) |
| Translation distillation ops + leaderboards | [../projects/distillation/translation/README.md](../projects/distillation/translation/README.md) |
| Integrations/API usage | [integration-guide.md](integration-guide.doc.jsonl) |
| Mind Meld usage + status | [../gamma/mind_meld/README.md](../gamma/mind_meld/README.md) |
| Runtime optimization tips | [optimization-guide.md](optimization-guide.doc.jsonl) |
| Natural-language command patterns | [NATURAL_LANGUAGE_COMMANDS.md](NATURAL_LANGUAGE_COMMANDS.doc.jsonl) |

## Fast Entry Points

- Project overview: [../README.md](../README.md)
- Engine setup and support matrix: [../gamma/engines/README.md](../gamma/engines/README.md)
- Tooling commands: [../tools/README.md](../tools/README.md)
- [Applications](../apps/README.md)
- [Research projects](../projects/README.md)
- [One More Question concept](one-more-question-concept.doc.jsonl)

## Documentation Conventions

1. Keep exactly one canonical page per topic.
2. Put runnable command examples in the canonical page only.
3. Use repo-relative paths, not machine-specific absolute paths.
4. If behavior changes, update docs in the same change.
