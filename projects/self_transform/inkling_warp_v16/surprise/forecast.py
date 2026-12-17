"""Storage projection only. The learner makes new predictions in the physical test."""
import json
import sys
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile


def forecast(inputs,zfile):
    assert sha256(inputs.read_bytes()).hexdigest()=='909167cdca9ad3576d3df44f2e7c81ae32cfc113f0a4c1db5ff23626ec657e15'
    assert sha256(zfile.read_bytes()).hexdigest()=='e525be76883975a65519dc39160c04481a9f0e370e8fe89f8a9db1143bd30e95'
    p=json.loads(inputs.read_bytes())
    with ZipFile(zfile) as z:
        rows=[e for e in map(json.loads,z.read('stream/events.jsonl').splitlines()) if e['event']=='predicted' and e['i']<320]
    assert len(rows)==len(p['feedback'])==320
    g=p['grammar']
    width=sum(map(len,g['parts']))+len(g['end'])+2
    prior={}; retained=total=wrong=written=0
    for i,(r,target) in enumerate(zip(rows,p['feedback'],strict=True)):
        q=p['cases'][i]
        assert r['i']==i and r['job']==q['job'] and not r['repeat']
        values=prior.setdefault(r['job'],set())
        count=width+len(q['message'])
        total+=count
        if ''.join(v['chosen'] for v in r['fields'])!=target:
            wrong+=1
        elif target in values:
            continue
        retained+=count;written+=1
        values.add(target)
    assert len(prior)==20
    headers=sum(map(len,p['headers'].values()))
    return dict(seen=len(rows),jobs=len(prior),errors=wrong,kept=written,all_tokens=total,
                retained=retained,headers=headers,kv_bytes_avoided=(total-retained)*196608)


if __name__=='__main__':print(forecast(*map(Path,sys.argv[1:])))
