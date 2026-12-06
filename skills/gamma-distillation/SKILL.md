---
name: gamma-distillation
description: Launch, resume, evaluate, or inspect a declared Gamma embedding or translation distillation run, or rebuild translation reports from existing artifacts.
---

# Gamma Distillation

## Prerequisites

Work from the Gamma root and follow the [distillation process rules](../../AGENTS.md#distillation-process-rules-critical).
For compute, identify the dataset and hashes, teacher/student revisions, device and
runtime mode, run directory, and any resume stage or evaluation checkpoint.
Confirm authorization before starting compute or downloading weights.

## Procedure

- **Embedding launch, resume, or evaluation.** Use the [embedding runbook](../../projects/distillation/embedding/README.md).
  Use the pipeline's resume options and bind standalone evaluation to the exact checkpoint.
- **Translation launch, resume, or inspection.** Use the [translation training runbook](../../projects/distillation/translation/training/TROUBLESHOOTING.md).
  For a resumed run, confirm its checkpoint and stage. For an active run, check
  process ownership, advancing step metrics, and the declared device.
- **Translation reporting.** Use the [results bundle rebuild](../../projects/distillation/translation/README.md#rebuild-cohesive-results-bundle).
  The rebuild refreshes the run index itself. Keep incomplete artifacts distinct
  from completed runs and retain each published row's source provenance.

## Validation

For compute, verify the run contract, device, checkpoint, and completed stage
artifacts or live progress. For reporting, validate the generated rows against
their source artifacts and confirm a repeat with unchanged inputs is idempotent.

## Stop Conditions

Stop compute on failed device probes, ambiguous data or model revisions, invalid
checkpoints, stage or vocabulary mismatch, or undeclared fallback. Withhold any
report row whose source cannot support it.

## Outputs

The exact command and run contract with logs and checkpoint/evaluation evidence,
or regenerated reporting files with the source inputs and changed rows.

## Side Effects

Compute stages can write checkpoints, metrics, and evaluations. Reporting only
rebuilds artifact-backed views. Checkpoint selection, promotion, and publication
require separate authorization.
