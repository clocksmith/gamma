"""Separate change in provider arithmetic from change in the transported reader."""
from zipfile import ZipFile
from statistics import median
from pathlib import Path
import json,sys,struct,math
from build import read,save,digest,unique


def unpack(src,typ):
    with ZipFile(src)as z:
        tape=z.read('events.jsonl')
        assert digest(tape)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        index=json.loads(z.read('audit.json'),object_pairs_hook=unique)
    seq=[json.loads(q,object_pairs_hook=unique)for q in tape.splitlines()]
    if typ=='AMD':
        assert index['mode']=='plain' and seq[0]['backend']=='amd'
        rows=[x for x in seq if x['event']=='advice' and x['kind']=='stream']
        return rows[4 if index['toy']else 320:],index
    assert seq[0]['backend']=='nvidia'
    return [x for x in seq if x['event']=='answer'and x['roles']=='AB'],index


def value(d):
    score=struct.unpack('<d',bytes.fromhex(d['bits']))[0]
    assert math.isfinite(score) and d['decision']==('1' if score>=0 else '0')
    return score


def compare(amd,nvidia,reference):
    source,first=unpack(amd,'AMD')
    other,second=unpack(nvidia,'NVIDIA')
    host=read(reference)
    assert host['wrong']==[]
    assert len(source)==len(other)==len(host['records'])==host['items']==second['replies']
    assert first['recall'][0]['chosen']==second['facts'][0]['chosen']=='unit'
    assert first['recall'][1]['chosen']==second['facts'][1]['chosen']=='local'
    assert host['negative']==14*host['items'] and host['reads']==5*host['items']
    assert set(host['records'])=={a['id']for a in source}
    assert len(source)==(2 if first['toy']else 160)
    choices=[]
    for a,b in zip(source,other,strict=True):
        assert a['i']==b['i'] and a['job']==b['job'] and a['id']==b['id']
        assert len(a['views'])==1
        raw=a['views'][0]
        key=a['id']
        x=host['records'][key]
        y=b['decision']
        assert set(x)==set(y)=={'A','B'}
        assert all(x[p]['file']==y[p]['file']for p in 'AB')
        pair=''.join(x[p]['decision']for p in 'AB')
        dest=''.join(y[p]['decision']for p in 'AB')
        assert dest==b['output']
        raw_equal=(a['prediction']==b['answer']['chosen'])
        choices.append(dict(id=key,job=a['job'],learned=pair,received=dest,same_raw=raw_equal,
                same_logits=raw['fields'][0]['hash']==b['answer']['hash'],
                same_routes=raw['routes']==b['traffic']['routes'],same_features=raw['feature']==b['feature'],
                drift=[abs(value(x[p])-value(y[p]))for p in 'AB']))
    drift=[z for r in choices for z in r['drift']]
    n=len(choices)
    return dict(n=n,identity=sum(v['learned']==v['received']for v in choices),
                per_role=[sum(v['learned'][i]==v['received'][i]for v in choices)for i in range(2)],
                same={k:sum(v[k]for v in choices)for k in ['same_raw','same_logits','same_routes','same_features']},
                max_drift=max(drift),median_drift=median(drift),changes=[v for v in choices if v['learned']!=v['received']],
                amd=digest(amd.read_bytes()),nvidia=digest(nvidia.read_bytes()),reference=digest(reference.read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    x,y,source,out=map(Path,sys.argv[1:])
    r=compare(x,y,source)
    print(r['n'],r['identity'],r['same'],r['max_drift'],save(out,r))
