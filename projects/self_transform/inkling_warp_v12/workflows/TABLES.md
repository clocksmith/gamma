# Decisions and combinations on the development requests

Every answer must terminate inside the cap, parse as a restricted function, and return the required integer on every applicable input. Syntax counts include valid bodies even at the length cap. A means both arguments are present. B means missing inputs are possible and the answer is the sum on complete inputs. AB asks for both policies.

| Request | Intervention | N | Ended | Parse | Present | One missing | Both missing | All | After translation |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| A | base | 8 | 1 | 1 | 1 | — | — | 1 | 1 |
| A | examples | 8 | 8 | 8 | 8 | — | — | 8 | 8 |
| A | lora | 8 | 8 | 8 | 8 | — | — | 8 | 8 |
| A | rules | 8 | 4 | 4 | 3 | — | — | 3 | 3 |
| B | base | 8 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| B | examples | 8 | 8 | 8 | 8 | 8 | 8 | 8 | 8 |
| B | lora | 8 | 8 | 8 | 8 | 3 | 8 | 3 | 3 |
| B | rules | 8 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |
| AB | base | 16 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| AB | examples | 16 | 16 | 16 | 14 | 16 | 16 | 14 | 14 |
| AB | lora-A | 16 | 16 | 13 | 13 | 2 | 0 | 0 | 0 |
| AB | lora-AB | 16 | 16 | 16 | 5 | 4 | 12 | 1 | 1 |
| AB | lora-B | 16 | 16 | 16 | 4 | 5 | 16 | 1 | 1 |
| AB | lora-BA | 16 | 16 | 16 | 5 | 4 | 12 | 1 | 1 |
| AB | rules | 16 | 1 | 0 | 0 | 0 | 0 | 0 | 0 |

The examples arm gets rules plus four demonstrations per active policy. Joint requests get eight demonstrations. All nine non-adapter arms share the same syntax example with the adapters. Each single-skill fit gets sixteen training requests. The explicit rules, demonstrations and solo fits include no solved AB example.

| Standalone solver | A / 8 | B / 8 | AB / 16 |
|---|---:|---:|---:|
| retrieve | 3 | 4 | 11 |
| terms | 8 | 8 | 15 |

The first solver uses the fitting requests. The second dictionary was written with development scenes visible. Charge a domain-specific function template in both cases.

## Can two independent outputs be combined outside the network?

Both solo adapters already answered all sixteen joint requests separately. When both answers were complete and parseable, a fixed branch used A for present inputs and B for missing inputs. Swapped reverses the routing. Neither output is repaired using its test label.

| Version | Two valid | Combined / 16 | Swapped / 16 | Seconds, both generations |
|---|---:|---:|---:|---:|
| raw | 13 | 3 | 0 | 177.37 |
| normalized | 13 | 3 | 0 | 177.37 |

## Fitting and qualification

| Policy | Initial NLL | Final NLL | Fitting tokens | Fit seconds | Payload bytes | Qualified |
|---|---:|---:|---:|---:|---:|---|
| A | 0.26310 | 0.00153 | 364/364 | 503.05 | 258,096 | yes |
| B | 0.57466 | 0.02957 | 799/808 | 655.32 | 258,096 | no |

Policy A met every teacher requirement.

Policy B missed lower bound.

Unedited factual score was 15/16. The two adapter orders emitted different token sequences on 0 of 16 questions.

| Active adapters | Factual / 16 | Lost from base | Decoded factor bytes | Load ms |
|---|---:|---|---:|---:|
| A | 15 | none | 258,048 | 0.774 |
| AB | 15 | none | 516,096 | 1.137 |
| B | 15 | none | 258,048 | 0.740 |
| BA | 15 | none | 516,096 | 1.078 |

## Generation costs on the same six-thread CPU process

| Arm | Prompt tokens | Shared nodes | Produced | Prefill s | Decode s | Peak cache MiB |
|---|---:|---:|---:|---:|---:|---:|
| A-base | 843 | 255 | 712 | 11.46 | 79.48 | 644.25 |
| A-examples | 2467 | 458 | 182 | 20.76 | 16.98 | 1253.25 |
| A-lora | 843 | 255 | 182 | 10.99 | 16.23 | 644.25 |
| A-rules | 1067 | 283 | 539 | 12.50 | 54.33 | 728.25 |
| AB-base | 1952 | 650 | 1536 | 28.58 | 158.38 | 698.25 |
| AB-examples | 10064 | 1664 | 914 | 78.14 | 89.28 | 2219.26 |
| AB-lora-A | 1952 | 650 | 502 | 28.11 | 54.75 | 698.25 |
| AB-lora-AB | 1952 | 650 | 759 | 27.81 | 68.45 | 698.25 |
| AB-lora-B | 1952 | 650 | 816 | 28.14 | 66.37 | 698.25 |
| AB-lora-BA | 1952 | 650 | 759 | 27.65 | 68.75 | 698.25 |
| AB-rules | 3216 | 808 | 1498 | 35.27 | 146.72 | 935.25 |
| B-base | 835 | 218 | 768 | 9.72 | 63.52 | 650.25 |
| B-examples | 3323 | 529 | 404 | 23.94 | 36.24 | 1583.25 |
| B-lora | 835 | 218 | 406 | 9.48 | 33.20 | 650.25 |
| B-rules | 1243 | 269 | 730 | 11.88 | 66.47 | 803.25 |

The entire model session took 2752.84 seconds and reached 27.170 GiB process RSS. Nodes count distinct prefixes within each batch of eight. The timings are individual observations with different output lengths. No code executed beyond the restricted arithmetic evaluator.
