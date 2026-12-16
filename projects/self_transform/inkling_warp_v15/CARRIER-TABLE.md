| Visit | Training mean energy | Largest 16 | Fixed 16 from second visit |
|---|---:|---:|---:|
| 1 | 85.021% | 80.450% | 80.234% |
| 2 | 84.685% | 77.828% | 77.828% |
| 3 | 43.475% | 24.347% | 22.587% |

| Reader | Bytes | Words / 959 | Sentences / 64 | Dev words / 1,182 | Dev sentences / 80 |
|---|---:|---:|---:|---:|---:|
| p1raw | 10,005 | 548 | 0 | – | – |
| p1trim | 10,037 | 674 | 0 | – | – |
| p1clip | 10,005 | 672 | 0 | – | – |
| p1center | 14,613 | 693 | 0 | – | – |
| **p1project** | 14,613 | 695 | 0 | 893 | 0 |
| p1scale | 14,613 | 663 | 0 | – | – |
| p2raw | 10,005 | 624 | 0 | 803 | 0 |
| p2trim | 10,037 | 722 | 1 | – | – |
| p2clip | 10,005 | 718 | 1 | – | – |
| **p2center** | 14,613 | 751 | 1 | 960 | 3 |
| p2project | 14,613 | 750 | 1 | 958 | 2 |
| p2scale | 14,613 | 702 | 1 | – | – |
| p2residual | 10,005 | 690 | 0 | – | – |
| p2change | 10,005 | 685 | 0 | – | – |
| p3raw | 10,005 | 748 | 1 | 952 | 2 |
| p3trim | 10,037 | 762 | 1 | – | – |
| p3clip | 10,005 | 761 | 1 | – | – |
| p3center | 14,613 | 785 | 2 | – | – |
| **p3project** | 14,613 | 786 | 2 | 1007 | 5 |
| p3scale | 14,613 | 769 | 1 | – | – |
| p3residual | 10,005 | 740 | 1 | – | – |
| p3change | 10,005 | 667 | 0 | – | – |

Bold indicates the validation choice by depth. Unscored rows have no development grade.

p1project versus p3project gains 0 whole sentences and loses 5. Word difference -114. Both metrics matched or exceeded: False.

p2center versus p3project gains 2 whole sentences and loses 4. Word difference -47. Both metrics matched or exceeded: False.

p2project versus p3project gains 2 whole sentences and loses 5. Word difference -49. Both metrics matched or exceeded: False.

Fit and prediction process 10.78 s, peak 1,183,608 KiB.
