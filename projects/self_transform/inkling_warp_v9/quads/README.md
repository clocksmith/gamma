# Does the measurement task qualify?

| Terminal projection | Correct | Direct | Implied | Omitted | Distractor | All four | Wrong YES | Wrong NO |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| FP16 | 56 | 14 | 15 | 12 | 15 | 8 | 3 | 5 |
| Q16 | 56 | 14 | 15 | 12 | 15 | 8 | 3 | 5 |
| Q16 + trained rank one | 54 | 12 | 16 | 11 | 15 | 8 | 4 | 6 |

Enrollment: False

Each arm answered 64 validation questions in 16 groups. A complete group requires four correct decisions. YES means the available information is insufficient. There are 16 cases of each variant. An incorrect YES is an unnecessary refusal. An incorrect NO asserts that the available information suffices.

The external [scorer](quadjudge.py) read the same labels and signed margins for all methods. A formatter that preserves the chosen binary token changes zero decisions by definition. This is neither an open-generation benchmark nor a test against a domain solver. The [changed cases](changes.json) include every answer on which methods disagreed.

The four development schemas use templates. Geometry and uniform motion supply fitting examples. Inventory and one-transaction accounting supply validation. Each pair of numeric completions was checked by substitution under the stated schema. No model graded its own response. Sixteen groups are not sixteen independent reasoning schemas.

The two CPU reference paths use identical packed expert weights and FP32 computation, switching only the layer-23 terminal projection between FP16 and decoded Q16. They do not reproduce a native end-to-end FP16 GPU run. The control trains both factors of a rank-one update to the Q16 path with twelve Adam steps. No fitting data entered the evaluation prompts. Training, cached prefixes and backward workspaces are outside the 21,504 bytes of serialized factors. The [training record](fit.json) includes the finite difference check at initialization. No hyperparameter or checkpoint selection used validation.
