"""Summaries of the outside control. The action label and the fields are both mandatory."""
import json
from pathlib import Path
v=json.loads(Path('veto.json').read_bytes())
print('# Can a classifier generate the whole command?\n')
print('Each of 128 development requests needs its action and all its arguments. Action and fields below are scored separately. Execution order and the text of all values must match. A missing end marker fails.\n')
print('|Action|Fields|Rule|Valid|Action right|Fields right|Complete|Learned and static bytes|Generate ms|')
print('|---|---|---|---:|---:|---:|---:|---:|---:|---:|')
for z in ('free','one','typed'):
    for x in ('words','features'):
        for y in ('words','features'):
            a=v['arms'][x+'-'+y+'-'+z]
            print(f"|{x}|{y}|{z}|{a['valid']}|{a['action']}|{a['arguments']}|{a['exact']}|{a['size']:,}|{a['compute']*1000:.1f}|")
m=json.loads(Path('outside/features.json').read_bytes())
print(f"\nThe best outside result was {v['strongest']}/128. The cutoff is 64. Permission to test ranks is **{v['eligible']}**.\n")
print(f"Any use of features costs another {m['elapsed']:.3f} s for the original Inkling load, checks and extraction on the training and development records. The cached matrices total {sum(p['raw'] for p in m['batches'].values()):,} bytes. The generation column measures one Mac run of scoring and producing the full set of strings after fitting. It excludes tokenizer checks, reading the feature file, and that additional Jupiter extraction. Payload is the sum of coefficient and intercept arrays, preprocessing tables, feature names, label lists, transition table, and the allowed fields for the typed rule. No machine-learning library or interpreter is charged as unique specialist data. No fit kept the model as a fall-back generator.")
