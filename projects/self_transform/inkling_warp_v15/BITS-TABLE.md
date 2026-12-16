# Compressing both receiving visits

Gains, losses and changed texts compare each arm against the installed Q/K/V specialist. Native function passes are primary. Alternate includes a separate translator.

| Arm | Native /16 | Alternate /16 | Facts /15 | Gained | Lost | Texts changed |
|---|---:|---:|---:|---:|---:|---:|
| bits1 | 12 | 14 | 15 | 0 | 3 | 13 |
| bits2 | 14 | 14 | 15 | 0 | 1 | 12 |
| bits3 | 15 | 15 | 15 | 1 | 1 | 8 |

| Index | Encoding | Scale | Table error % | Validation hits /163 | Loss |
|---:|---|---|---:|---:|---:|
| 0 | binary | least | 27.041 | 152 | 0.225109 |
| 1 | binary | matched | 29.211 | 153 | 0.212786 |
| 2 | sparse | least | 40.836 | 156 | 0.194168 |
| 3 | sparse | matched | 46.247 | 156 | 0.184556 |

Selected index 3. Native [12, 14, 15], kept [15, 15, 15]. Robust program failed.
