# When the same saved edit acts

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| v111 | 15 | 15 | 15 | 0 | 0 | 0 |
| v100 | 0 | 0 | 15 | 0 | 15 | 16 |
| v010 | 4 | 4 | 15 | 0 | 11 | 14 |
| v001 | 10 | 10 | 15 | 1 | 6 | 12 |
| v110 | 15 | 15 | 15 | 1 | 1 | 6 |
| v011 | 15 | 15 | 15 | 0 | 0 | 1 |
| v000 | 0 | 0 | 15 | 0 | 15 | 16 |
| v101 | 15 | 15 | 15 | 1 | 1 | 4 |
| rep010 | 4 | 4 | 15 | 0 | 11 | 14 |
| e100 | 0 | 0 | 14 | 0 | 15 | 16 |
| e010 | 15 | 15 | 14 | 1 | 1 | 9 |
| e001 | 15 | 15 | 14 | 0 | 0 | 6 |
| e110 | 16 | 16 | 14 | 1 | 0 | 3 |
| e011 | 15 | 15 | 15 | 0 | 0 | 1 |
| e101 | 16 | 16 | 15 | 1 | 0 | 1 |

The three digits denote the middle visits in order. All arms correct the outer layers. The v rows use the saved strength. The e rows match the summed squared weight change across calls. rep010 repeats v010. Each token still crosses 48 blocks.

| Arm | Lost functions relative to v111 | Gained | Lost facts |
|---|---|---|---|
| v111 | none | none | none |
| v100 | amber, boulder, brush, cliff, cloud, cotton, field, levels, meter, park, scale, signal, studio, wagon, yacht | none | none |
| v010 | amber, brush, cliff, cotton, field, meter, park, signal, studio, wagon, yacht | none | none |
| v001 | amber, cliff, field, meter, signal, yacht | star | none |
| v110 | cliff | star | none |
| v011 | none | none | none |
| v000 | amber, boulder, brush, cliff, cloud, cotton, field, levels, meter, park, scale, signal, studio, wagon, yacht | none | none |
| v101 | cliff | star | none |
| rep010 | amber, brush, cliff, cotton, field, meter, park, signal, studio, wagon, yacht | none | none |
| e100 | amber, boulder, brush, cliff, cloud, cotton, field, levels, meter, park, scale, signal, studio, wagon, yacht | none | keep-11 |
| e010 | cliff | star | keep-15 |
| e001 | none | none | keep-11 |
| e110 | none | star | keep-15 |
| e011 | none | none | none |
| e101 | none | star | none |

| Enable visit | Other visits off or on | Newly correct | Newly wrong |
|---|---|---:|---:|
| 1 | 000 to 100 | 0 | 0 |
| 1 | 001 to 101 | 5 | 0 |
| 1 | 010 to 110 | 11 | 0 |
| 1 | 011 to 111 | 0 | 0 |
| 2 | 000 to 010 | 4 | 0 |
| 2 | 001 to 011 | 6 | 1 |
| 2 | 100 to 110 | 15 | 0 |
| 2 | 101 to 111 | 1 | 1 |
| 3 | 000 to 001 | 10 | 0 |
| 3 | 010 to 011 | 11 | 0 |
| 3 | 100 to 101 | 15 | 0 |
| 3 | 110 to 111 | 1 | 1 |

All output and logit repeat checks passed. Wall 2341.20 seconds. Peak RSS 21,497,704 KiB.
