# One validation decision for each domain

| Domain | Validation examples | Validation edit | Use | Open examples | Open edit |
|---|---:|---:|---|---:|---:|
| agenda | 6 | 3 | near | 12 | 8 |
| inbox | 6 | 6 | shared | 14 | 12 |
| media | 5 | 3 | near | 9 | 11 |
| travel | 2 | 2 | shared | 9 | 13 |
| local | 7 | 3 | near | 13 | 9 |
| general | 9 | 7 | near | 17 | 17 |

CPU batches from the original runs. The seconds cover only prefill and generation.

| Assignment | Exact | Gained | Lost | s | Input | Nodes | Output | Largest cache B | Choices |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Fixed examples | 74 | 0 | 0 | 1085.72 | 31453 | 18605 | 1781 | 849840584 | n6 n6 n6 n6 n6 n6 |
| Fixed edit | 70 | 11 | 15 | 357.03 | 16926 | 3636 | 1784 | 653526704 | s11 s11 s11 s11 s11 s11 |
| Validation rule | 76 | 6 | 4 | 858.62 | 26803 | 13798 | 1812 | 849840584 | n6 s11 n6 s11 n6 n6 |
| Unedited, hindsight at 74 | 74 | 7 | 7 | 711.52 | 33674 | 10520 | 1748 | 1141115784 | n4 a5 a0 a11 n* a0 |
| Unedited, hindsight at 76 | 76 | 6 | 4 | 896.55 | 32089 | 14511 | 1752 | 1071909592 | n4 n5 a0 a11 n* n8 |
| Including edit, hindsight at 74 | 74 | 13 | 13 | 388.02 | 21246 | 4176 | 1776 | 1194593296 | a* s7 s2 s10 s* s8 |
| Including edit, hindsight at 76 | 77 | 12 | 9 | 466.23 | 19350 | 6045 | 1785 | 742590952 | c11 s7 s2 s10 n* s8 |
| Including edit, hindsight at 82 | 82 | 11 | 3 | 705.51 | 23999 | 10962 | 1753 | 786532624 | n4 n5 s2 s10 n* s8 |

Time difference against the cheapest unedited combination reaching 74, -20.67% saved. Screen fails.

Choices run in domain order. c, a, n and s mean catalog, one example per action, four nearest and shared edit. Star means raw. Numbers 0–11 use three dictionaries and four phrase rules in the order of LOOKUP.md. Hindsight rows see all open answers and timings.
