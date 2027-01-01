# GAMMA Shared Skills

`skills/` is the canonical skill registry for this repository.

Required aliases:
- `.agents/skills -> ../skills`
- `.claude/skills -> ../skills`
- `.codex/skills -> ../skills`
- `.gemini/skills -> ../skills`

Primary skills:
- [Codegen ladder](gamma-codegen-ladder/SKILL.doc.jsonl)
- [Distillation](gamma-distillation/SKILL.doc.jsonl)

Project-local skills remain owned by their nearest project instructions:

- [enwiki9 status](../projects/enwiki9/skills/enwiki9-status/SKILL.doc.jsonl)

Open-ended Gamma development follows `AGENTS.md` and the applicable CATSCAN chain;
it is not registered as a catch-all skill.

For runtime benchmarking and engine preflight, use the [benchmark guide](../docs/BENCHMARKING.doc.jsonl).
For Mind Meld, use the [runner guide](../gamma/mind_meld/README.md). The
[enwiki9 workflow](../projects/enwiki9/ADAPTIVE_WORKFLOW.doc.jsonl#record-a-closed-comparison)
owns result recording.
