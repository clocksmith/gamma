import json,hashlib
from pathlib import Path

def load(f):
    return [json.loads(line) for line in Path(f).read_text().splitlines()]

def check(f, arm):
    rows=load(f)
    assert rows[0]['source']==hashlib.sha256(Path(arm+'.mjs').read_bytes()).hexdigest()
    assert rows[0]['start']==rows[-1]['end'] and rows[-1]['type']=='done'
    assert rows[1]['vendor']=='amd' and rows[2]['type']=='setup'
    return rows
q=check('q1.jsonl','qualify')
e=check('edit1.jsonl','edit')
assert q[2]['base']==e[2]['base']
assert len(e)==20 and len(q)==28
assert e[3]['type']=='fit' and len(bytes.fromhex(e[3]['hex']))==500
assert e[4]['sign']==1 and e[-3]['sign']==-1
assert e[-3]['hashes']==q[2]['base']
for changed,original in zip(e[4]['hashes'],q[2]['base']):
    assert changed['q']!=original['q'] and changed['scale']==original['scale']
assert e[-2]['type']=='reset' and e[-2]['id']==q[3]['id'] and e[-2]['text']==q[3]['text']
s=json.loads(Path('score.json').read_text())
assert s['qualified']
a=s['arms']
def timing(arm):
    sample=[r for r in q+e if r['type']=='answer' and r['arm']==arm]
    assert len(sample)==12
    return dict(prompt_tokens=sum(r['promptTokens'] for r in sample),
                total_generation_ms=round(sum(r['ms'] for r in sample),3))
b,c,h=(a[k] for k in ['base','contrast','examples'])
print(json.dumps(dict(passed=c['net_correct_pairs']>=max(2,h['net_correct_pairs']/2)
   and c['wrong_no']<=b['wrong_no'],cost={k:timing(k) for k in ('base','contrast','examples')},
   fit_ms=e[3]['ms'],apply_verified_ms=e[4]['verifiedMs'],undo_verified_ms=e[-3]['verifiedMs'],
   peak_process_KiB=[r[-1]['peakKiB'] for r in (q,e)],reset=e[-2]['text']),indent=2))
