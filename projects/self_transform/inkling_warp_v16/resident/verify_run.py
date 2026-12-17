"""Keep the shared-history checker. Require all 128 experts resident and the same answers."""
from pathlib import Path
from zipfile import ZipFile
from hashlib import sha256
import sys
import json
import argparse

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'branch'))
from correct import corrected
from package import replace

WORKER='f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'
PRACTICE='d068b180075a5dfe0347e529000c1f82331600d7294caa7fafbfc60d8d22ab59'
GIB=2**30
LIMIT=13*GIB+7835222016


def checker():
    # Inputs, labels, worker path and correctness tests stay the same.
    src=corrected().decode()
    src=replace(src,'861296d40ffa8db999b8d53c01211cffc5ca0bc6d15a145fb80cdaa836c443ba',WORKER)
    src=replace(src,"x['peak']<=13*GIB","x['peak']<=13*GIB+7835222016")
    src=replace(src,'resident=7835222016,staged=7835222016','resident=15670444032,staged=0')
    src=replace(src,'bytes=7835222016','bytes=15670444032',3)
    name=str(HERE.parent/'branch/check.py')
    env=dict(__name__='check_resident',__file__=name)
    exec(compile(src,name,'exec'),env)
    return env


def check_traffic(full,quick):
    s=full[0]
    assert s['backend']=='amd' and s.get('limit')==LIMIT and s['maxBinding']>=679477248
    assert s['source']==WORKER
    events=[x.get('stored',x) for x in full if x.get('stored') or 'visits' in x]
    assert len(events)>=(14 if quick else 822)
    for x in events:
        assert x['upload']==0 and x['dispatchGroups']%48==0, x
        assert x['visits']==48*x['n'] and 0<x['dispatchGroups']<=x['visits']
    if quick:
        # No label or aggregate matching substitutes for comparing actual route and logit hashes.
        z=HERE.parent/'branch/amd-practice.zip'
        assert sha256(z.read_bytes()).hexdigest()==PRACTICE
        with ZipFile(z) as f:
            reference=[json.loads(x) for x in f.read('events.jsonl').splitlines()]
        def select(seq,name):
            return [x for x in seq if x['event']==name]
        for field,keys in dict(root='history routes',role='history routes',predicted='i job fields routes tag',
                               recall='phase report',feedback='i changed label',restored='history').items():
            for l,r in zip(select(reference,field),select(full,field),strict=True):
                for k in keys.split():assert l[k]==r[k],(field,k)
                if field=='feedback' and l['stored']:
                    for k in ['signature','routes','visits','prior','next']:assert l['stored'][k]==r['stored'][k]
    return {'visits':sum(x['visits'] for x in events),'upload':sum(x['upload'] for x in events),
            'groups':sum(x['dispatchGroups'] for x in events),'limit':s['limit'],'binding':s['maxBinding']}


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    p=argparse.ArgumentParser()
    p.add_argument('root',type=Path)
    p.add_argument('run',type=Path)
    p.add_argument('--original',action='store_true')
    p.add_argument('--smoke',action='store_true')
    p.add_argument('--truth',type=Path)
    p.add_argument('--out',type=Path)
    a=p.parse_args()
    env=checker()
    result=env['verify'](a.root,a.run,a.smoke,a.original,a.truth)
    result['traffic']=check_traffic(env['load'](a.run/'events.jsonl'),a.smoke)
    print({k:result[k] for k in ['backend','elapsed','attempts','traffic','peak_device','rss','request']})
    print(result.get('scores'))
    if a.out:
        with a.out.open('xb') as f:f.write(env['packed'](result))
