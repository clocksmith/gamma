"""Give the optimizer only the feedback region and teacher-forced prefixes."""
import argparse
import json
from pathlib import Path

from model import BYTES, MODEL
from chronology import packed, digest, order
from verify import MODES, FILES
from score import read

N=320


def prepare(out,packet,local):
    proof=read(out/'audit.json')
    assert proof['local']['valid']
    mode=proof['mode']
    assert mode in ('plain','cache')
    key=digest(packet.read_bytes())
    assert key==proof['input']==FILES[MODES.index(mode)]
    raw=read(packet)
    labels=raw['feedback']
    assert len(labels)==N and all(set(s)<={'0','1'} and len(s)==2 for s in labels)
    with (out/'events.jsonl').open('rb') as f:
        events=[]
        for line in f:
            v=json.loads(line)
            if v['event']=='fork':
                events.append(v)
            if v['event']=='checkpoint':
                assert v['count']==N
                break
    assert len(events)==N
    actual=order()
    spec=dict(mode=mode,bank=key,profile=raw['profile'],jobs=raw['jobs'],model=MODEL,points=[])
    local.mkdir(parents=True,exist_ok=False)
    with (out/'samples.f32').open('rb') as src,(local/'train.f32').open('xb') as dest:
        for i,(v,label) in enumerate(zip(events,labels,strict=True)):
            assert v['i']==i and v['job']==actual[i][1] and not v['repeat']
            b=src.read(BYTES*3)
            assert len(b)==BYTES*3 and digest(b)==v['tag']
            rows=[]
            for m in [0,1+int(label[0])]:
                lo=m*BYTES
                part=b[lo:lo+BYTES]
                point=v['answers'][m]
                assert digest(part)==point['hash']
                dest.write(part)
                rows.append(dict(hash=point['hash'],scores=point['reply']['scores']))
            spec['points'].append(dict(job=v['job'],label=label,rows=rows))
    assert (local/'train.f32').stat().st_size==N*2*BYTES
    payload=packed(spec)
    with (local/'training.json').open('xb') as f:f.write(payload)
    print(mode,N,'strictly prior feedback points',digest(payload))


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    cli=argparse.ArgumentParser()
    for name in ('out','packet','dest'):cli.add_argument(name,type=Path)
    a=cli.parse_args()
    prepare(a.out,a.packet,a.dest)
