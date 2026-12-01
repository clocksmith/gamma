"""Recheck the archived public inputs, dictionaries and mathematical bounds offline."""
from pathlib import Path
from collections import Counter
import json
import os
import sys
import tarfile
import tempfile

root=Path(__file__).resolve().parent
scratch=tempfile.TemporaryDirectory()
work=Path(scratch.name)
# The measured wrapper expects the pinned public Gamma input tree at gamma/.
(work/'gamma').symlink_to(Path(sys.argv[1]).resolve(), target_is_directory=True)
(work/'campaign.py').write_bytes((root/'campaign.py').read_bytes())
sys.path.insert(0, str(work))
import campaign as c
import verify_independent as vi
from summarize import summarize

data=c.read_cases('panel')
questions=c.frozen_questions()
with tarfile.open(root/'receipts/panel.tar.gz') as bundle:
    bundle.extractall(work,filter='data')
panel=work/'results/panel'
assert len(list(panel.glob('*.json')))==len(data)==73
tally=Counter()
for row in [json.loads(p.read_text()) for p in sorted(panel.glob('*.json'))]+[json.loads((root/'receipts/a08.json').read_text())]:
    key=row['id']
    case=(c.read_cases('a08') if key=='A08' else data)[key]
    c.check_pins(case)
    p=case['programs']
    assert row['source_files']==case['files']
    assert row['budgets']==([70,71,72] if key=='A08' else sorted(questions[key]['budgets']))
    tally['groups']+=1
    for arm in ('sixbit','canzar'):
        r=row[arm]
        if r['checked_upper'] is not None:
            assert len(r['dictionary'])==r['checked_upper'] and c.verify(p,r['dictionary']),(key,arm)
            tally[arm+'_dictionaries']+=1
        lower=r['checked_lower']
        if lower is None:
            continue
        assert arm=='sixbit'
        cand=r['raw']['certificate']
        if cand is not None and lower>r['raw']['rank']:
            result=vi.verify_certificate(p,cand,enforce_caps=False)
            assert result['certified_lower_bound']>=lower,(key,result,lower)
            tally['stronger_proofs']+=1
        else:
            blocks=vi.compute_forced_blocks_w2(p)
            cols={ch:i for i,ch in enumerate(sorted(set(''.join(p))))}
            def rank(prime,base):
                vs=[]
                for b in blocks:
                    v=[0]*len(cols)
                    power=1
                    for ch in b:
                        j=cols[ch]
                        v[j]=(v[j]+power)%prime
                        power=power*base%prime
                    vs.append(v)
                return len(vi.rref_rows(vs,prime))
            assert max(rank(1000000007,2),rank(998244353,3))==lower,key
            tally['rank_bounds']+=1
summary=summarize(panel)
assert summary==json.loads((root/'receipts/summary.json').read_text())
assert sum(len(x['budgets']) for x in questions.values())==225
assert all('CONTRADICTION' not in v['all']['outcomes'] for v in summary['comparisons'].values())
print(json.dumps(dict(tally,panel_questions=225,solver_calls=0),indent=2))
