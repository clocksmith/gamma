"""Recount paired advice on a second device without pooling it as new test data."""
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile
import sys,json
from build import ROOT,digest,read,save
from check import verify,stat
from compare import compare,unpack
from records import extract
sys.path.insert(0,str(ROOT/'labels'))
from score import score,read_pairs


def check_source(src,dest,stamp):
    left=src/('practice-plain.zip'if stamp=='toy'else'main-plain.zip')
    right=dest/f'cross-{stamp}.zip'
    host=dest/f'host-{stamp}.json'
    with TemporaryDirectory()as tmp:
        work=Path(tmp)/'recording'
        extract(right,work)
        audit=verify(work,dest/f'{stamp}.json',dest/f'{stamp}.sha256')
        assert read(work/'audit.json')==audit
    assert compare(left,right,host)==read(dest/f'travel-{stamp}.json')
    source=read(host)['records']
    original,info=unpack(left,'AMD')
    received,_=unpack(right,'NVIDIA')
    assert len(original)==len(received)==len(source)
    paired={k:''.join(v[p]['decision']for p in 'AB')for k,v in source.items()}
    target={v['id']:v['output']for v in received}
    raw_a={v['id']:v['prediction']for v in original}
    raw_b={v['id']:v['answer']['chosen']for v in received}
    assert set(raw_a)==set(raw_b)==set(target)==set(source)
    assert all(len(x)==2 and set(x)<=set('01')for r in [raw_a,raw_b,paired,target]for x in r.values())
    assert info['decisions']==(6 if stamp=='toy'else 480)
    with ZipFile(right)as z:
        events=[json.loads(x)for x in z.read('events.jsonl').splitlines()]
    start=float((dest/f'startup-{stamp}.txt').read_text().split()[0])*1000
    first=received[0]['at']
    staged=events[0]['at']
    assert start<=staged<first<=events[-1]['at']
    times=dict(staging_to_first=first-start,setup_to_first=first-staged,staging_to_end=events[-1]['at']-start,
               paired_requests=stat([v['ms']for v in received]),
               input_and_model=stat([v['readMS']for v in received]),
               file_and_decision=stat([v['learnedMS']for v in received]))
    return {'source_raw':raw_a,'receiver_raw':raw_b,'source':paired,'receiver':target},times


def grade_transfer(src,dest,key):
    assert digest(key.read_bytes())=='595d49ee046b3f06b35a0ea2f703db6ccca1c05d17eabb90414f506367b9a30e'
    y=read_pairs(key)
    v,times=check_source(src,dest,'main')
    predictions=read(src/'predictions.json')['stream']
    for k,method in [('source','plain-change8'),('source_raw','plain')]:
        assert v[k]=={i:predictions[method][i]for i in y}
    original=v['source']
    peer=v['receiver']
    changed=[dict(id=i,expected=y[i],source=original[i],receiver=peer[i],
                  changed=''.join(p for p,a,b in zip('AB',original[i],peer[i],strict=True)if a!=b),
                  raw_changed=v['source_raw'][i]!=v['receiver_raw'][i])
             for i in y if original[i]!=peer[i]]
    scores={k:score(y,x) for k,x in v.items()}
    assert len(changed)==len(y)-read(dest/'travel-main.json')['identity']
    return dict(times_ms=times,scores=scores,changed=changed,
                won=sum(e['receiver']==e['expected']for e in changed),
                lost=sum(e['source']==e['expected']for e in changed))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    if sys.argv[1:]==['--practice']:
        data,t=check_source(ROOT/'practice',ROOT/'bridge','toy')
        assert data['source']==data['receiver'] and len(data['source'])==2
        print(t)
    else:
        src,dest,key,out=map(Path,sys.argv[1:])
        print(save(out,grade_transfer(src,dest,key)))
