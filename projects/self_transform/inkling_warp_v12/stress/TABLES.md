# Frozen instructions at the three measured partner magnitudes

Pooled over both signs, both positions in the pair and two code assignments. The crossings column counts changes of sign bit among accepted varying coordinates with a nonzero remainder. Tiny includes both zeros and requires magnitude below 2⁻²³.

| Instruction | Reversed | Refused | Tiny reversed | Crossings | Accepted negative half ties |
|---|---:|---:|---:|---:|---:|
| A | 786,432 | 0 | 638,976 | 337,932 | 6,144 |
| B | 786,432 | 0 | 638,976 | 337,932 | 6,144 |
| C | 786,432 | 0 | 638,976 | 337,932 | 6,144 |
| plus | 786,432 | 0 | 638,976 | 337,944 | 6,144 |
| minus | 786,432 | 0 | 638,976 | 337,920 | 6,144 |
| wave | 786,432 | 0 | 638,976 | 337,932 | 6,144 |
| phase | 110,336 | 676,096 | 24 | 0 | 0 |
| limit | 110,400 | 676,032 | 24 | 0 | 0 |
| reverse | 110,400 | 676,032 | 24 | 0 | 0 |
| lower | 110,336 | 676,096 | 24 | 0 | 0 |
| upper | 110,340 | 676,092 | 24 | 0 | 0 |
| D | 786,408 | 24 | 638,976 | 337,944 | 6,144 |
| E | 786,408 | 24 | 638,976 | 337,944 | 6,144 |
| J | 786,408 | 24 | 638,976 | 337,920 | 6,144 |
| worst | 24 | 638,952 | 24 | 0 | 0 |

The last row uses only tiny sources and chooses coefficients per input. Its test is range refusal and preservation, not injectivity across different maps.

| Complete checks | Count |
|---|---:|
| ABC to BC and final return | 786,432 |
| AB different from BA | 786,430 |
| Rejected intermediate overflow with representable final state | 675,888 |
| Rejected removal after a legal install | 675,888 |
| Three-matrix transitions refused without modifying the menu or data | 32 |
| Boundary probes | 10,752 |
