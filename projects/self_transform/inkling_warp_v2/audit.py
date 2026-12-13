"""Verify raw logs against frozen v1 sources. Does not execute a model."""
import hashlib
import importlib.util
import json
from pathlib import Path
from statistics import median
import sys

V=Path('../inkling_warp_v1')
def load(name):
    spec=importlib.util.spec_from_file_location(name,V/'fresh'/f'{name}.py')
    obj=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def rows(f):
    return [json.loads(l) for l in Path(f).read_bytes().splitlines()]

def export():
    import os
    import tempfile
    from validate import verify
    verify()
    raw=Path('fresh/responses.jsonl').read_bytes().splitlines(keepends=True)
    segment=b''.join(raw[:113])
    assert hashlib.sha256(segment).hexdigest()==Path('checkpoint.sha256').read_text().split()[0]
    assert sum(json.loads(r)['type']=='answer' for r in raw[:113])==108
    assert json.loads(raw[113])['type']=='open'
    check=load('check')
    root=Path.cwd()
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        (tmp/'fresh').mkdir()
        for item in ('first','confirm.mjs','fresh/choices.json'):
            (tmp/item).symlink_to((V/item).resolve())
        for item in ('fresh/responses.jsonl','fresh/prompts.jsonl'):
            (tmp/item).symlink_to((root/item).resolve())
        os.chdir(tmp/'fresh')
        try:
            answers=check.extract()
        finally:
            os.chdir(root)
    for r in answers:
        print(json.dumps(r,ensure_ascii=False))

def matched():
    log=rows('matched.jsonl')
    assert log[-1]==dict(kind='done',directions=65,cloud=0)
    assert sum(r['kind']=='prefix' for r in log)==8
    train=next(r['loss'] for r in log if r['kind']=='warmup')
    test=next(r['loss'] for r in log if r['kind']=='query')
    ds=[r for r in log if r['kind']=='direction']
    assert [r['seed'] for r in ds]==[None,*range(1789368711,1789368775)]
    for r in ds:
        assert abs(r['norm']-1)<1e-5
        sign=1 if r['train_slope']<=0 else -1
        assert [s*sign for s,_,_ in r['grid']]==[0,1/64,1/16,1/4,1,4]
        assert min(r['grid'],key=lambda x:x[1])[0]==r['step']
        assert r['grid'][0][1]==train and len(r['per_row'])==4
    results={}
    for metric in ['train_slope','query_slope','query_loss']:
        a,*rand=[r[metric] for r in ds]
        results[metric]=dict(anchor=a,seed_min=min(rand),seed_median=median(rand),
                             seed_max=max(rand),anchor_lower=sum(a<x for x in rand),
                             anchor_larger_absolute=sum(abs(a)>abs(x) for x in rand))
    return dict(train=train,query=test,step=ds[0]['step'],query_per_record=ds[0]['per_row'],
                random_improved=sum(r['query_loss']<test for r in ds[1:]),**results)

def lattice():
    raw=rows('inverse.jsonl')
    assert raw[0]['source']==sha('inverse.mjs') and raw[-1]['type']=='done'
    assert raw[-1]['engine']==raw[0]['start']
    meta=next(r for r in raw if r['type']=='lattice')
    assert meta['original']==next(r['baseline'] for r in rows(V/'first/walks.jsonl') if r['type']=='sites')
    base=meta['base']
    assert raw[-2]['type']=='verified' and raw[-2]['base']==base
    assert raw[-2]['scores']==80
    pairs=[([0],1),([0],-1),([1],1),([1],-1),([0,1],1),([0,1],-1),([1],1),([1],-1)]
    trans=[r for r in raw if r['type']=='transition']
    assert [(r['ids'],r['sign']) for r in trans]==pairs
    all_steps=[r for r in raw if r['type']=='step']
    partial=[r for r in rows('interrupted/inverse.jsonl') if r['type']=='step']
    assert len(partial)==19
    for a,b in zip(partial,all_steps):
        assert a['direction']==b['direction'] and a['hashes']==b['hashes']
    steps=iter(all_steps)
    seen={}
    directions={}
    state=base
    for r in trans:
        ids,sign=r['ids'],r['sign']
        assert r['passes']==8*len(ids)
        for l in ([23,22] if sign==1 else [22,23]):
            for i in ids:
                s=next(steps)
                assert (s['ids'],s['id'],s['l'],s['sign'])==(ids,i,l,sign)
                assert s['count']>0 and s['max']<=32768
                sig=(s['direction'],s['factor'])
                assert directions.setdefault((i,l),sig)==sig
                after=s['hashes']
                assert state[23-l]==after[23-l]
                assert state[l-22]['scale']==after[l-22]['scale']
                assert state[l-22]['q']!=after[l-22]['q']
                state=after
        assert r['now']==state
        if sign==-1:
            assert state==base
        else:
            assert seen.setdefault(tuple(ids),state)==state
    assert next(steps,None) is None
    probes=json.loads(Path('probe.json').read_text())
    out={}
    for label in ['native','lattice','active0','active1','reset']:
        rr=[r for r in raw if r.get('label')==label]
        expected=probes if not label.startswith('active') else (probes[:2] if label=='active0' else probes[2:])
        assert [r['id'] for r in rr]==[r['id'] for r in expected]
        out[label]=[r['text'] for r in rr]
    assert out['reset']==out['lattice']
    assert meta['equal']==[a==b for a,b in zip(out['native'],out['lattice'])]
    assert all(x['gpu']!=y for x,y in zip(base,meta['original']))
    expected={x['id']:x['expected'] for group in json.loads((V/'first/targets.json').read_text()).values() for x in group}
    correct=sum(load('score').primary(t,expected[p['id']])['exact'] for p,t in zip(probes,out['active0']+out['active1']))
    return dict(active_correct=correct, native_parity=sum(meta['equal']),reset_parity=4,packet_bytes=meta['packetBytes'],
                integer_bytes=meta['weights'],scales_bytes=meta['scales'],support_passes=raw[-2]['scores'],
                peak_RSS_KiB=raw[-2]['peakRSSKiB'],steps=20,
                transitions_ms=[round(r['ms'],2) for r in trans],answers=out)

def diagnostic():
    raw=rows('diagnose.jsonl')
    fragment=b''.join(Path('diagnose.jsonl').read_bytes().splitlines(keepends=True)[:66])
    assert hashlib.sha256(fragment).hexdigest()=='eba1522a368f33c58ef9e9d57a010fc3b899b3cd6365328ea0a3d6f9abe9d03b'
    assert raw[66]['type']=='open'
    assert sum(r['type']=='answer' for r in raw[:66])==53
    assert raw[-1]['type']=='done'
    assert all(r['source']==sha('diagnose.mjs') for r in raw if r['type']=='open')
    records=json.loads(Path('diagnostic.json').read_text())['records']
    assert len(records)==16 and len({p['id'] for p in records})==16
    roles=['base','lora','trajectory','icl']
    score=load('score')
    totals={}
    leak={}
    for role in roles:
        data=[r for r in raw if r.get('arm')==role and r['type']=='answer']
        assert len(data)==16 and {r['id'] for r in data}=={p['id'] for p in records}
        metrics={}
        for r in data:
            i,c,a,u=map(int,r['id'])
            start=28700000+9000000*i+16000+64000*c
            metrics[r['id']]=score.primary(r['text'],f'bytes={start}-{start+32767}')
        totals[role]={}
        for field in ['exact','valid_bare_range','ordered_endpoints','unquoted_raw_range']:
            res=[k for k,m in metrics.items() if m[field]]
            totals[role][field]=dict(ids=sorted(res),by_system_input={s:sum(k[2:]==s for k in res)
                for s in ['00','01','10','11']},by_carry=[sum(k[1]==c for k in res) for c in '01'])
        totals[role]['generate_ms']=round(sum(r['ms'] for r in data),3)
        totals[role]['prompt_tokens']=sum(r['promptTokens'] for r in data)
    for r in raw:
        if r['type']=='leak':
            assert r['arm'] not in leak
            leak[r['arm']]=[r['text'],r['diff']]
    assert set(leak)=={'base','lora','trajectory','dropClosing'}
    return dict(arms=totals,retention_03=leak)

if __name__=='__main__':
    assert __debug__
    cmd=sys.argv[1]
    if cmd=='export':
        export()
    else:
        print(json.dumps({'matched':matched,'inverse':lattice,'diagnose':diagnostic}[cmd](),indent=2,allow_nan=False))
