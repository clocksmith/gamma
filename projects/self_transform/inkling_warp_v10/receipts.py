"""Verify optimizer trace and lifecycle accounting independently of the runner."""
import math,hashlib,json,struct
from pathlib import Path
from validate import rows
events=list(map(json.loads,Path('mapped.jsonl').read_text().splitlines()))
report=rows('verdict')
assert len(events)==2+3*4+16
load,parity=events[:2]
assert load['event']=='loaded' and load['threads']==6 and load['mapped']>15_000_000_000
deltas=[abs(x-y) for x,y in zip(parity['solo'],parity['shared'])]
assert len(deltas)==2 and max(deltas)<=.10
assert [x>0 for x in parity['solo']]==[x>0 for x in parity['shared']]
records={}
for name in rows('train'):
    batch=[e for e in events if e.get('task')==name and e['event'] in ('update','frozen')]
    updates=batch[:-1]
    assert [x['step'] for x in updates]==[0,1,2]
    for u in updates:
        assert math.isfinite(u['loss']) and set(u['grads'])=={'11','17','23'}
        for a,b in u['grads'].values():
            assert math.isfinite(a) and math.isfinite(b) and b>0 and (a>0 or u['step']==0)
    data=Path(name+'.f32').read_bytes()
    assert len(data)==batch[-1]['bytes']==3*4*(3072+2304)*4
    assert hashlib.sha256(data).hexdigest()==batch[-1]['sha']
    v=struct.unpack('<'+str(len(data)//4)+'f',data)
    assert all(map(math.isfinite,v))
    sites={}
    for i,s in enumerate(('11','17','23')):
        aa=v[i*21504:i*21504+12288];bb=v[i*21504+12288:(i+1)*21504]
        sites[s]=dict(input_norm=math.sqrt(sum(x*x for x in aa)),output_norm=math.sqrt(sum(x*x for x in bb)))
        assert min(sites[s].values())>0
    records[name]=dict(sites=sites,seconds=sum(u['seconds'] for u in updates),
                       losses_before_steps=[u['loss'] for u in updates],bytes=len(data))
score=events[-16:]
assert all(e['event']=='scored' and 0<e['max_tokens']<=512 and e['nodes']<=900 for e in score)
assert len({(e['arm'],e['task']) for e in score})==16
for arm in ('base','rank4','icl4','icl8'):
    assert {e['task'] for e in score if e['arm']==arm}==set(rows('prompts'))
totals={arm:{k:sum(e[k] for e in score if e['arm']==arm) for k in ('seconds','tokens','nodes')} for arm in ('base','rank4','icl4','icl8')}
assert totals['base']['tokens']==totals['rank4']['tokens']
assert not report['unseal_authorized']
print(json.dumps(dict(max_compare_gap=max(deltas),training=records,
                      peak_reported_rss_kib=max(e['rss_kib'] for e in events),
                      evaluation=totals,pass_all_four=report['pass_all_four']),indent=2))
