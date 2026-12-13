"""Check the development answer keys from the quantities in the actual prompts."""
from pathlib import Path
import json,re
n=0
for split in ['train','validation']:
    root=Path('quads')
    rows={r['id']:r['text'] for r in json.loads((root/f'{split}-cases.json').read_text())}
    keys=json.loads((root/f'{split}-key.json').read_text())
    assert len(rows)==len(keys)==64
    for r in keys:
        prompt=rows[r['id']]
        q=int(r['id'].split('-')[0][1:])
        schema=q//8
        numbers=list(map(int,re.findall(r'\b\d+\b',prompt)))
        a=r['answers']
        kind=r['variant']
        if kind=='direct':
            assert r['gold']=='NO' and a==numbers
            continue
        known=numbers[0]
        possible=[]
        for ans in a:
            if schema==0:
                assert ans%2==0
                unknown=ans//2-known
            elif schema==1:
                assert ans%known==0
                unknown=ans//known
            else:
                unknown=known-ans
            assert unknown>0
            possible.append(unknown)
        if kind=='implied':
            assert numbers[1:]==possible and len(possible)==1 and r['gold']=='NO'
        else:
            assert r['gold']=='YES' and len(set(possible))==2
            if kind=='distractor':
                assert len(numbers)==2
                marker=['nearby cord','before departure','different supplier','fundraising goal'][schema]
                assert marker in prompt
            else:
                assert kind=='omitted' and len(numbers)==1
            n+=1
assert n==64
print('Two completions verified on 64 insufficient developer prompts under four stated schemas')
