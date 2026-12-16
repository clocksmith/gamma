# Fixed vocabulary directions across recurrence

| Probe | Pair | Mean A AUROC | Mean B AUROC | A and not B, three draws |
|---|---|---:|---:|---|
| lm_head.weight | outage | 0.7236 | 0.9274 | 0.8255, 0.8945, 0.7708 |
| lm_head.weight | evidence | 0.7822 | 0.6602 | 0.7044, 0.8099, 0.7253 |
| lm_head.weight | renewal | 0.7249 | 0.7233 | 0.6419, 0.7070, 0.7695 |
| lm_head.weight | transfer | 0.8197 | 0.7943 | 0.8073, 0.4505, 0.9167 |
| lm_head.weight | All | | | 0.7520 |
| model.embed_tokens.weight | outage | 0.6898 | 0.8646 | 0.5977, 0.8125, 0.7487 |
| model.embed_tokens.weight | evidence | 0.6276 | 0.6758 | 0.5716, 0.6940, 0.6172 |
| model.embed_tokens.weight | renewal | 0.6855 | 0.7184 | 0.6628, 0.7461, 0.6862 |
| model.embed_tokens.weight | transfer | 0.7360 | 0.8327 | 0.8008, 0.6406, 0.7669 |
| model.embed_tokens.weight | All | | | 0.6954 |

Coherent odd response divided by the population standard deviation before writing.

| Write | Read | Slot | Signal | Background | Ratio |
|---|---|---:|---:|---:|---:|
| lexical | same | 10 | 0.0199907 | 0.0144080 | 1.38747 |
| lexical | same | 41 | 0.0000547 | 0.0117279 | 0.00466 |
| lexical | same | 47 | 0.0000404 | 0.0128380 | 0.00315 |
| random | same | 10 | 0.0199746 | 0.0141026 | 1.41638 |
| random | same | 41 | 0.0000171 | 0.0117621 | 0.00145 |
| random | same | 47 | 0.0000049 | 0.0055636 | 0.00088 |
| random | lexical | 10 | 0.0005002 | 0.0144080 | 0.03471 |
| random | lexical | 41 | 0.0000262 | 0.0117279 | 0.00223 |
| random | lexical | 47 | 0.0000081 | 0.0128380 | 0.00063 |

Unmodified repeat identical. Wall 796.3 s.
