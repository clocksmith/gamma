# Do the later answers survive?

Calibration base. Counts require a complete triple and termination unless a column names a single slot.

| Active program | During answer | Facts /15 | Known /16 | New /32 | All /48 | Well formed | Slots 2–3 /96 |
|---|---|---:|---:|---:|---:|---:|---:|
| ordinary | full | 15 | 11 | 22 | 33 | 46 | 79 |
| ordinary | half | 15 | 9 | 22 | 31 | 46 | 75 |
| ordinary | six | 15 | 10 | 20 | 30 | 45 | 75 |
| fresh | full | 15 | 11 | 18 | 29 | 46 | 76 |
| fresh | half | 15 | 10 | 17 | 27 | 44 | 69 |
| fresh | six | 15 | 11 | 22 | 33 | 47 | 81 |
| timed | full | 15 | 11 | 23 | 34 | 42 | 76 |
| timed | half | 15 | 8 | 18 | 26 | 43 | 67 |
| timed | six | 15 | 10 | 23 | 33 | 42 | 75 |

| Arm | Reference | Won | Lost | Later slots won | Later slots lost | Changed | First lost triple |
|---|---|---:|---:|---:|---:|---:|---|
| ordinary_half | ordinary_full | 3 | 5 | 4 | 8 | 16 | known11 |
| ordinary_six | ordinary_full | 0 | 3 | 0 | 4 | 7 | known01 |
| fresh_full | ordinary_full | 2 | 6 | 6 | 9 | 22 | known11 |
| fresh_half | fresh_full | 4 | 6 | 5 | 12 | 16 | known07 |
| fresh_half | ordinary_full | 4 | 10 | 7 | 17 | 28 | known07 |
| fresh_six | fresh_full | 4 | 0 | 5 | 0 | 7 | – |
| fresh_six | ordinary_full | 5 | 5 | 9 | 7 | 26 | known11 |
| timed_full | ordinary_full | 3 | 2 | 5 | 8 | 16 | known11 |
| timed_half | timed_full | 1 | 9 | 5 | 14 | 20 | known07 |
| timed_half | ordinary_full | 3 | 10 | 5 | 17 | 24 | known07 |
| timed_six | timed_full | 0 | 1 | 1 | 2 | 5 | known15 |
| timed_six | ordinary_full | 3 | 3 | 5 | 9 | 17 | known11 |

The 16 known triples reuse the same 16 facts. The 32 new triples use generated examples. Wall 1620.8 s.
