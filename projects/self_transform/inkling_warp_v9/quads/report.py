import json
from pathlib import Path
v=json.loads(Path('quads/verdict.json').read_text())
print('# Does the measurement task qualify?\n')
print('| Terminal projection | Correct | Direct | Implied | Omitted | Distractor | All four | Wrong YES | Wrong NO |')
print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
for arm,name in [('fp','FP16'),('q','Q16'),('rank1','Q16 + trained rank one')]:
    r=v['arms'][arm]
    vals=[r['correct'],*[r['variants'][k]['correct'] for k in ['direct','implied','omitted','distractor']],r['complete_quads'],r['wrong_yes'],r['wrong_no']]
    print('|',name,'|',' | '.join(map(str,vals)),'|')
print('\nEnrollment:',v['screen']['pass'])
print('''
Each arm answered 64 validation questions in 16 groups. A complete group requires four correct decisions. YES means the available information is insufficient. There are 16 cases of each variant. An incorrect YES is an unnecessary refusal. An incorrect NO asserts that the available information suffices.

The external [scorer](quadjudge.py) read the same labels and signed margins for all methods. A formatter that preserves the chosen binary token changes zero decisions by definition. This is neither an open-generation benchmark nor a test against a domain solver. The [changed cases](changes.json) include every answer on which methods disagreed.

The four development schemas use templates. Geometry and uniform motion supply fitting examples. Inventory and one-transaction accounting supply validation. Each pair of numeric completions was checked by substitution under the stated schema. No model graded its own response. Sixteen groups are not sixteen independent reasoning schemas.

The two CPU reference paths use identical packed expert weights and FP32 computation, switching only the layer-23 terminal projection between FP16 and decoded Q16. They do not reproduce a native end-to-end FP16 GPU run. The control trains both factors of a rank-one update to the Q16 path with twelve Adam steps. No fitting data entered the evaluation prompts. Training, cached prefixes and backward workspaces are outside the 21,504 bytes of serialized factors. The [training record](fit.json) includes the finite difference check at initialization. No hyperparameter or checkpoint selection used validation.''')
