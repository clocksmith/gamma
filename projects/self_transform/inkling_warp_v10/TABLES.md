# Gate 1 · Decision results

Each cell shows correct decisions out of 16, followed by complete contrast pairs out of eight. Each pair differs by a single flag and has opposite labels. The joint task requires both approvals.

| Arm | Intake | Appeal | Release | Intake and appeal |
|---|---:|---:|---:|---:|
| Base | 8/16 · 0/8 | 8/16 · 0/8 | 8/16 · 0/8 | 8/16 · 0/8 |
| Four examples | 8/16 · 0/8 | 8/16 · 0/8 | 10/16 · 2/8 | 9/16 · 1/8 |
| Eight examples | 9/16 · 1/8 | 8/16 · 0/8 | 9/16 · 2/8 | 8/16 · 1/8 |
| Rank four | 8/16 · 0/8 | 8/16 · 0/8 | 7/16 · 0/8 | 10/16 · 2/8 |
| Execute rules | 16/16 · 8/8 | 16/16 · 8/8 | 16/16 · 8/8 | 16/16 · 8/8 |

| Stream | Base in range | Both error types | Rank four vs base (pp) | vs best prompt (pp) | Pass |
|---|---|---|---:|---:|---|
| intake | yes | no | +0.00 | -6.25 | no |
| appeal | yes | no | +0.00 | +0.00 | no |
| release | yes | no | -6.25 | -18.75 | no |
| intake+appeal | yes | no | +12.50 | +6.25 | no |

Stopped at Gate 1.

## Where the adapter changed decisions

### intake

**Corrected** — none

**Broken** — none


### appeal

**Corrected** — none

**Broken** — none


### release

**Corrected** — none

**Broken** — validation-release-1 (C D E F, gold YES)


### intake+appeal

**Corrected** — validation-intake+appeal-11 (A C F G H I J, gold NO), validation-intake+appeal-14 (A B D E I, gold NO)

**Broken** — none

## Accounting

Three full-batch Adam steps per single task. Each stream has eight fitting records. The joint adapter sums the two independently fitted updates. No joint record is used in training. Four or eight examples per policy appear in the corresponding ICL arm.

| Arm | Logical input tokens | Distinct prefix nodes | CPU seconds |
|---|---:|---:|---:|
| Base | 10,828 | 1,031 | 54.54 |
| Four examples | 13,612 | 1,205 | 51.94 |
| Eight examples | 16,140 | 1,363 | 59.10 |
| Rank four | 10,828 | 1,031 | 46.93 |

Elapsed time is a single, sequential packed CPU run. The runner shares prefixes among questions. It does not estimate interactive throughput or the cost of a resident cache. Adapter evaluation includes reading the factor files. It excludes optimization.

| Adapter | Logistic loss entering steps 1 / 2 / 3 | Training seconds | FP32 factor bytes |
|---|---|---:|---:|
| intake | 1.2711 / 1.1270 / 0.9048 | 56.89 | 258,048 |
| appeal | 2.3833 / 2.2443 / 1.9145 | 49.86 | 258,048 |
| release | 1.4277 / 1.3072 / 0.9877 | 48.97 | 258,048 |

Peak reported process RSS was 26.22 GiB including file-backed pages. Device serving memory, per-token decode cost and switch latency were outside this screen.
