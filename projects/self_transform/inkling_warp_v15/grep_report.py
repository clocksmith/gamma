"""Check the full support fit and its active facts. No model required."""
from hashlib import sha256
from pathlib import Path
import json
import math
import sys
from recount import RAW,base,logits


def training(label):
    assert __debug__
    data=[json.loads(x) for x in (RAW/(label+'.jsonl')).read_text().splitlines()]
    def get(event):return [x for x in data if x['event']==event]
    def one(event):
        o,=get(event)
        return o
    assert one('runtime')['threads']==6 and one('runtime')['device']=='cpu'
    assert (one('open')['model'],one('open')['logits'])==(base,logits)
    s=one('support')
    assert s['source']=='c2abc04ed344c710f1b92bf5c28f1d7d663609d644cf334325ec3492c7983875'
    assert s['order']=='f1ab38f918ec5be4d3a523a350cf8f92ca19e9a3c8b74732d00ffe34c3d8040c'
    assert s['seed']==151959
    steps=get('update')
    assert [x['step'] for x in steps]==list(range(1,19))
    assert steps[0]['adjoint_check']['relative']<1.e-4
    for r in steps:
        assert r['original']==s['root'] and r['arm']=='grep' and r['tokens']==6
        assert math.isfinite(r['loss']) and math.isfinite(r['gradient']) and 0<=r['hits']<=6
    assert [(x['arm'],x['model'],x['sha']) for x in get('restored')]==[
        (a,base,logits) for a in ('training','release')]
    end=one('complete')
    assert data[-1]==end and end['train_s']<1500 and end['seconds']<1800 and end['peak_kib']<52*2**20
    packet=(RAW/(label+'.bin')).read_bytes()
    assert len(packet)==12360 and sha256(packet[:-32]).digest()==packet[-32:]
    active=one('active')
    assert sha256(packet).hexdigest()==active['packet']
    refs=[r['greedy'] for r in map(json.loads,(RAW/'part01/events.jsonl').read_text().splitlines())
          if r['event']=='query' and r['arm']=='base']
    assert len(refs)==len(active['top'])==16
    assert active['kept']==sum(i!=2 and x==y for i,(x,y) in enumerate(zip(active['top'],refs,strict=True)))
    return steps,active,end


def report(label):
    steps,active,end=training(label)
    print('# Support fit for two versions of Reploid Grep\n')
    print('| Epoch | Mean token loss | Training hits /36 | Elapsed s |')
    print('|---|---:|---:|---:|')
    for i in range(3):
        part=steps[6*i:6*i+6]
        print(f"| {i+1} | {sum(q['loss'] for q in part)/6:.5f} | {sum(q['hits'] for q in part)} |"
              f" {sum(q['seconds'] for q in part):.2f} |")
    print(f"\n12,360 B. Kept {active['kept']}/15 on CPU. RMS change {active['rms']:.5f}.")
    print(f"Fit through packet save {end['train_s']:.2f} s, total {end['seconds']:.2f} s, peak {end['peak_kib']:,} KiB.")
    print('Both checkpoint and logit checks matched. Training scores include the terminator.')


if __name__=='__main__':
    report(sys.argv[1])
