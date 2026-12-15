# Isolating the role of expert selection

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| natural | 15 | 15 | 15 | 0 | 0 | 0 |
| ids | 15 | 15 | 14 | 0 | 0 | 0 |
| both | 15 | 15 | 14 | 0 | 0 | 1 |

The following comparisons use the same token prefix within each pair. Each development arm is free to generate a different continuation. For forced arms the differences reflect what the edited path would have selected before each clamp, conditional on earlier interventions.

| Arm | Visits × positions | Order differs | Membership differs | Replaced /8 (%) | Paired cache bytes | Seconds |
|---|---:|---:|---:|---:|---:|---:|
| natural | 81,744 | 74,103 | 52,170 | 12.776 | 1,231,555,744 | 223.29 |
| ids | 81,744 | 72,123 | 47,253 | 10.232 | 1,231,555,744 | 237.93 |
| both | 81,984 | 71,696 | 45,428 | 9.426 | 1,231,555,744 | 224.85 |

The natural behavior check passed.

## Secondary breakdown of the natural arm by depth

| Visits | Changed sets | Total | Sets changed | Individual slots replaced |
|---|---:|---:|---:|---:|
| 1–6 | 2,086 | 10,218 | 20.41% | 2.67% |
| 7–18 | 11,293 | 20,436 | 55.26% | 8.45% |
| 19–30 | 14,623 | 20,436 | 71.56% | 14.24% |
| 31–42 | 15,582 | 20,436 | 76.25% | 18.08% |
| 43–48 | 8,586 | 10,218 | 84.03% | 18.01% |
| 1–48 | 52,170 | 81,744 | 63.82% | 12.78% |

## Forced arms compared with natural generation

| Arm | Changed texts | Newly correct | Newly wrong | Lost factual probes |
|---|---|---|---|---|
| ids | none | none | none | keep-15 |
| both | cotton | none | none | keep-15 |
