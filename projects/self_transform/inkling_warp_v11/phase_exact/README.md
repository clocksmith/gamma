# The exact best integer turn still loses on all nine pooled releases

The earlier [length argument](../radius/BOUND.doc.jsonl) excluded a single Q14 three-shear rotation on five of nine public adapters. Four were unresolved because the last stages of rounding can actually **help** the turn. Here we solve those four cases. The fitted four-bit rank-eight approximation has less error on every one of them, even if each adjacent pair gets its own best turn and two free quarter-turn choices.

We measure the difference between the applied integer change and the directly merged published change on the same starting Q16 grid. The result applies to the **sum of weighted squared errors over the thirteen specified matrices of each release**. It is a limit on this family of functions and these inputs. It is not a score on prompts.

| Adapter | Best Q14 | Also free quarter turns | Four-bit rank eight | Adaptive phase on the update |
|---|---:|---:|---:|---:|
| pi | 67.32% | 65.84% | 56.32% | 49.63% |
| Codex | 67.97% | 66.95% | 58.24% | 51.08% |
| OpenCode | 67.75% | 66.61% | 58.75% | 51.57% |
| URL | 67.60% | 66.36% | 64.24% | 59.21% |

These are relative error norms. An unconstrained real rotation misses about 70.7%. The finite map can do better by changing the radius slightly. The remaining gap on URL, the closest case, is 2.12 percentage points. The best angle maps above cost 7,077,952 or 8,847,424 bytes per projection before workspace. Both alternatives at right use 21,760 bytes per projection plus their shared decoders. The last program rotates *update coefficients* and adds an integer translation. It can change length.

**Layer exceptions matter.** In a descriptive recount after the test the wider oracle beat four-bit rank eight on 15 of these 52 projections and beat adaptive phase on two, both on URL (layers 4 and 8). For example at [URL layer 4](measured/4/08.json) the wider map reaches 65.90%, better than even the adaptive 70.65%. No claim of pointwise dominance follows. This leaves open re-pairing, asymmetric shears, translations and multiple angles per pair. A better search confined to the tested map cannot beat its computed minimum.

## What we checked

All 184,025,088 pairs were optimized independently. An [integer necessary condition](PROOF.doc.jsonl) discards only angles incapable of improving the current witness. A separate implementation recomputed every realized error and weight digest. A literal search with no pruning checked 312 actual pairs and a separate [adversarial suite](test_cells.py) challenged the boundary assumptions. Both programs applied at each of the 52 matrices and all 104 returned to the original codes and scales. No initial matrix was read on inverse. The target matrix was needed during optimization and discarded before installation.

Read the [fixed scope](PLAN.doc.jsonl), [complete table including individual projections](TABLES.doc.jsonl), [exact integer comparison](fc_judge.py) and [replay instructions](REPLAY.doc.jsonl). The first five exclusions use the [prior bound](../radius/TABLES.doc.jsonl) and do not require an exact enumeration.
