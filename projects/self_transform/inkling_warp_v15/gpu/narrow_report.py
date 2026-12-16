"""Recount a six-expert outer decode trial against the equivalent full-width run."""
from contextlib import redirect_stdout
from io import StringIO
import sys
from warm_report import ARMS, RAW, load, read, report


def audit(x):
    r=x['count']-1
    assert r>=0 and x['page']['narrow']==12*r
    assert x['page']['readback']==4*12*(8*x['n']+6*r)
    return r


def runs(label,small):
    with redirect_stdout(StringIO()):
        report(label)
    rows=load(RAW/label/'events.jsonl')
    assert (rows[0].get('variant')=='outer6')==small
    p={r['arm']:r for r in rows if r['event']=='prefix'}
    q={(r['arm'],r['index'],r['round']):r for r in rows if r['event']=='serve'}
    for r in rows:
        if r['event']=='serve':
            if small:
                audit(r)
            else:
                assert r['page']['readback']==4*12*8*(r['n']+r['count']-1)
        elif 'page' in r:
            assert r['page'].get('narrow',0)==0
    return p,q


def outcome(full,small):
    gains=set(k for k,v in small.items() if v['pass_native'] and not full[k]['pass_native'])
    losses=set(k for k,v in full.items() if v['pass_native'] and not small[k]['pass_native'])
    return gains,losses


def recount(label,ref):
    partial=label.endswith('check')
    p,q=runs(label,True)
    b,u=runs(ref,False)
    assert len(q)==(3 if partial else 96) and set(q)<=set(u)
    for a in ARMS:
        assert all(p[a][k]==b[a][k] for k in ('source','digest','reference','p','size','meta'))
    for k,v in q.items():
        assert all(v[x]==u[k][x] for x in ('prompt','entry','case','n','length'))
    print('# Six outer experts during decoding only')
    print(f'\nAll {len(q)} initial score vectors match the eight-expert run. All 64 probe traces reproduced.')
    if partial:
        print('One complete request per method exercised narrower decoding. No score or time decision.')
        return
    print('\n| Arm | Native 8 | Native 6 | Gained | Lost | Texts changed | Output tokens 8 / 6 | Upload GB 8 / 6 | Uploaded MB per tail step 8 / 6 | Total s 8 / 6 | Peer ms 8 / 6 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    results={}
    for a in ARMS:
        old,new=[read(RAW/f'{name}_{a}.score.json')['items'] for name in (ref,label)]
        assert set(old)==set(new)
        gain,loss=outcome(old,new)
        ok=[sum(int(v['pass_native']) for v in arm.values()) for arm in (old,new)]
        assert ok[1]-ok[0]==len(gain)-len(loss)
        change=sum(new[k]['sha_text']!=v['sha_text'] for k,v in old.items())
        groups=[[g[a,i,j] for i in range(16) for j in range(2)] for g in (u,q)]
        def sums(fn):
            return [sum(fn(x) for x in block)/2 for block in groups]
        tokens=sums(lambda x:x['count'])
        upload=sums(lambda x:x['page']['upload']/1e9)
        wall=sums(lambda x:x['wall']/1e3)
        peer=[sum(sum(x['other']) for x in group)/1e6 for group in groups]
        assert all(n>16 for n in tokens)
        ratio=[v*1000/(n-16) for n,v in zip(tokens,upload)]
        line=' | '.join(' / '.join(f'{v:.2f}' for v in values) for values in (tokens,upload,ratio,wall,peer))
        print(f'| {a} | {ok[0]} | {ok[1]} | {len(gain)} | {len(loss)} | {change} | {line} |')
        results[a]=(ok,100*(1-upload[1]/upload[0]),100*(1-ratio[1]/ratio[0]))
    print('\nEach width ran in a different session. Upload per tail step includes the varying prefill suffix. Times are descriptive. The probe tests end at first logits.')
    print('\n| Arm | Upload reduction % | Per tail step % | Eligible |')
    print('|---|---:|---:|---|')
    passed=[]
    for a,(ok,total,unit) in results.items():
        eligible=ok==[16,16] and min(total,unit)>=10
        if eligible:passed.append(a)
        print(f"| {a} | {total:+.2f} | {unit:+.2f} | {'yes' if eligible else 'no'} |")
    print('\n'+('No eligible transfer saving.' if not passed else 'Eligible for new comparisons include '+', '.join(passed)+'.'))


if __name__=='__main__':
    recount(*sys.argv[1:])
