"""Supplement exact state checks with quality of the actual answers that entered the chat."""
from pathlib import Path
from zipfile import ZipFile
import json
import sys
from statistics import median

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT))
from chronology import order,packed,digest
from score import read


def recount(file,truth):
    assert digest(truth.read_bytes())=='1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'
    labels=read(truth)
    with ZipFile(file) as z:
        raw=z.read('events.jsonl')
        assert digest(raw)+'  events.jsonl' in z.read('checks.sha256').decode().splitlines()
        data=list(map(json.loads,raw.splitlines()))
        audit=json.loads(z.read('audit.json'))
    assert audit['applications']==audit['matched']==40 and audit['turns']==30
    pick=lambda k:[r for r in data if r['event']==k]
    rows=pick('accepted')
    replay=pick('replay')
    assert len(rows)==len(replay)==30
    assert [r['bits'] for r in rows]==audit['answer_bits']
    turns=order()[320:360]
    w=0
    replies=[]
    for i,(r,v) in enumerate(zip(rows,replay,strict=True)):
        assert r['i']==v['i']==i and r['history']==v['history'] and r['length']==v['length']
        count=1+(i>=20)
        assert r['jobs']==[j for _,j,_ in turns[w:w+count]]
        assert len(r['bits'])==2*count
        correct=[]
        for j in range(count):
            _,job,identifier=turns[w+j]
            guess=r['bits'][2*j:2*j+2]
            correct.append(guess==labels[identifier])
        w+=count
        replies.append(dict(turn=i+1,verified=True,correct=correct,latency_ms=r['ms']))
    assert w==40
    active=pick('active')
    assert len(active)==22
    correct=[y for r in replies for y in r['correct']]
    mem=pick('released')[0]['peaks']['bufferBytes']
    last=pick('reconstructed')[0]
    assert last['bytes']==audit['verified_chat']
    probes={x['phase']:[r['chosen'] for r in x['report']] for x in pick('recall')}
    more={x['phase']:[r['chosen'] for r in x['report']] for x in pick('recent')}
    checks={k:probes[k]+more[k] for k in ('with-jobs','without-jobs','clean')}
    return dict(source=digest(file.read_bytes()),all_jobs=sum(correct),first_jobs=sum(correct[:20]),
                next_jobs=sum(correct[20:]),complete_pairs=sum(all(r['correct']) for r in replies[20:]),
                complete_turns=sum(all(r['correct']) for r in replies),
                replies=replies,history_matches=30,initial_activations_ms=sum(a['ms'] for a in active[:20]),
                middle_switch_ms=median(r['ask'] for r in rows[20:]),first_switch_ms=median(r['ask'] for r in rows[:20]),
                combined_buffers_before_release=audit['combined_high'],history_peak=mem,
                extra_replay_image=last['bytes'],restored_root_ms=pick('restored')[0]['ms'],
                cleared_ms=pick('removed')[0]['ms'],replay_setup_ms=pick('root')[0]['ms'],
                facts=checks,initial=probes['old'],back=probes['restored'])


if __name__=='__main__':
    if not __debug__:raise SystemExit('enable assertions')
    src,truth,dst=map(Path,sys.argv[1:])
    result=recount(src,truth)
    with dst.open('xb') as f:f.write(packed(result))
    print({k:v for k,v in result.items() if k!='replies'})
