"""Rebuild the validation choice and compare against the exact original edit."""
import sys
from hashlib import sha256
import json
from factors import ARMS,MODEL,GRID,encode,decode
from recount import RAW,digest,logits,base,read
from paths_report import parse,heading


def report(name):
    heading('Selection and mixing inside the learned logit intervention')
    events,get,score=parse(name,ARMS)
    src=RAW/'router01_logit1.bin'
    assert digest(src)==get('treatment')['source']==MODEL
    prev=[json.loads(q) for q in (RAW/'router01.jsonl').read_text().splitlines()]
    study,=[r for r in prev if r['event']=='study']
    assert get('treatment')['inputs']==study['inputs']
    assert events[-1]['seconds']<32*60 and events[-1]['peak_kib']<52*2**20
    original={r['event']:r for r in prev if r.get('arm')=='logit1'}
    for k,f in [('active','sha'),('closed','orders'),('decode','sha')]:
        assert get(k,'both')[f]==original[k][f]
    assert read(RAW/f'{name}_both.score.json')==read(RAW/'router01_logit1.score.json')
    attempts=[q for q in events if q['event']=='select']
    best=min((r['loss'],r['index']) for r in attempts)[1]
    print('\n| Quantized order / weight gain | Validation hits | Loss |')
    print('|---|---:|---:|')
    for i,(v,r) in enumerate(zip(GRID,attempts,strict=True)):
        assert (r['order'],r['blend'])==v and i==r['index']
        blob=encode(src.read_bytes(),*v)
        assert len(blob)==3160 and decode(blob)[1:]==v
        assert sha256(blob).hexdigest()==r['sha']
        print(f"| {v[0]} / {v[1]}{' (selected)' if i==best else ''} | {r['hits']}/{r['total']} | {r['loss']:.5f} |")
    assert (get('restored','selection')['model'],get('restored','selection')['sha'])==(base,logits)
    print('\n| Arm | Order / weight gain | B | Changed sets | Local total variation | Parsed | Time s |')
    print('|---|---|---:|---:|---:|---:|---:|')
    for a,v in zip(ARMS,(*GRID[:3],GRID[0],GRID[best]),strict=True):
        u,z=get('active',a),get('closed',a)
        assert v==(u['order'],u['blend'])
        if a in ARMS[:3]:
            assert u['packet']==MODEL and u['bytes']==12328
        else:
            file=RAW/f'{name}_{a}.bin'
            assert file.read_bytes()==encode(src.read_bytes(),*v) and digest(file)==u['packet'] and u['bytes']==3160
        assert z['calls']%48==0 and 0<=z['different']<=z['changed']<=z['rows']
        assert z['different']<=z['replaced']<=8*z['different'] and 0<=z['deviation']<=z['rows']
        assert v[0] or z['changed']==0
        assert v[1] or z['deviation']==0
        s=read(RAW/f'{name}_{a}.score.json')['totals']
        print(f"| {a} | {v[0]} / {v[1]} | {u['bytes']:,} | {z['different']/z['rows']:.2%} | "
              f"{z['deviation']/z['rows']:.4f} | {s['native_grammar']} | {z['seconds']:.1f} |")
    if best==0:
        for k,f in [('active','sha'),('closed','orders'),('decode','sha')]:
            assert get(k,'byte')[f]==get(k,'calibrated')[f]
    print(f"\nTotal {events[-1]['seconds']:.1f} s. Maximum process RSS {events[-1]['peak_kib']:,} KiB.")


if __name__=='__main__':
    report(sys.argv[1])
