# Gamma glossary

Use these meanings when reading the [three starting points](SURFACES.md).
A study can define a narrower term in its own protocol.

## Software and model behavior

| Term | Meaning in context |
| --- | --- |
| Backend capability | An operation a backend or host exposes, such as token streaming or returning logits. Check the [engine registry](../gamma/engines/capability_registry.py) for each operation separately. |
| Feature | Something the user does, such as [comparing predictions](../gamma/comparison/README.md). One feature can require several backend capabilities. |
| Learned capability | In [Self-Transform](../projects/self_transform/README.md#g4-specialization), a measurable improvement in what a model can do, its accuracy or its cost at comparable quality. |
| Runtime adapter | Code that connects interfaces. The [core adapter](../gamma/core/gamma_core_adapter.py) makes shared Python primitives available to the toolkit. |
| Weight adapter | Learned parameters that change model behavior. A LoRA stores a low-rank update. Its rank limits the number of independent directions the update can use. |
| Tokenizer vocabulary | The tokens and identifiers a tokenizer uses to represent text. |
| Compression dictionary | The entries a particular encoder and decoder use to represent repeated data or program fragments. Dictionary entries can span many model tokens. |

## Research records

| Term | What it tells you |
| --- | --- |
| Charter | A component's owner, scope and obligations. Use the [component index](COMPONENT_INDEX.md) to find its `CATSCAN.md`. |
| Run contract | The inputs, conditions, baselines, measurements and pass rules fixed for a test. See an [example protocol](../projects/self_transform/inkling_warp_v15/switch/TRIAL.md). |
| Receipt | A record of what ran and what it produced. A checksum can confirm that bytes match the recorded artifact. A verdict also needs the scoring rule and outcome. |
| Evidence | Observations that support or contradict a named claim under specified conditions. A [paired timing table](../projects/self_transform/inkling_warp_v15/PARTITION-PAIRS.md) can show that a target was missed. |
| Qualification | A verdict against one particular gate. State the baseline, limits and scope. Passing a teacher screen leaves replacement and deployment to be tested. |

## Permission and preservation

**Execution authority** determines whether a run is permitted. An active
project still requires authorization for its resources and workload.

**Evidence custody** determines who preserves the records and how to recover
them. Gamma retains [enwiki9 evidence](../projects/enwiki9/docs/archive-maintenance/README.md)
even though the study is retired. The [repository charter](../CATSCAN.md)
records that boundary.
