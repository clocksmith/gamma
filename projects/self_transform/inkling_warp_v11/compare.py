"""Readable per-case evidence from the development panel only."""
from pathlib import Path
import json
from score import TASKS,index_data,index_margins,read_lines

rows=json.loads(Path('data.json').read_text())
index={r['id']:r for r in rows}
groups,wanted=index_data(rows)
values=index_margins(read_lines(Path('margins.jsonl')),wanted)
reports=json.loads(Path('verdict.json').read_text())['tasks']
print('# Every validation contrast')
print()
print('The YES example precedes the NO example in this display only. Scores are YES minus NO capped logits. A positive gap means Inkling ranked the two examples in the desired order. A complete pair additionally requires the first margin to be positive and the second to be zero or negative. All checks use full precision before display rounding.')
for task in TASKS:
    print()
    print('##',task)
    for i,pair in sorted(groups[task,'val'].items()):
        p,n=pair['YES'],pair['NO']
        print()
        print('###',p,'and',n)
        print()
        print('**YES**',index[p]['text'])
        print()
        print('**NO**',index[n]['text'])
        print()
        print('| Arm | YES example | NO example | Gap | Complete |')
        print('|---|---:|---:|---:|---|')
        for arm in ['fp16','q16','intercept','icl4','icl8']:
            b=reports[task]['q16_intercept'] if arm=='intercept' else 0.
            name='q16' if arm=='intercept' else arm
            a=values[p,name];c=values[n,name]
            done='yes' if c<=-b<a else 'no'
            print(f'| {arm} | {a+b:+.4f} | {c+b:+.4f} | {a-c:+.4f} | {done} |')
