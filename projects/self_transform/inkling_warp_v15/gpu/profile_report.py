"""How specific to a specialist is the reuse in a cache profile?"""
import json
from pathlib import Path
import sys


def report(run):
    root=Path('receipts')
    def read(study):return json.loads((root/f'{run}.{study}.json').read_bytes())
    data,orig,bound=map(read,['profile','slots','residency'])
    assert len(data)==24 and len(orig)==len(bound)==48
    names=['local','decay','own','ownByte','other','prompt','joint','both','answer','prefill','program']
    controls=[k for k in names if k!='program']
    print('| Arm | Best local GB | Profile GB | Saving | Best history rule | Saving vs best history |')
    print('|---|---:|---:|---:|---|---:|')
    matrix=[]
    for arm in ('fresh','timed','shots'):
        z=[r for r in data if r['arm']==arm]
        src=[r for r in orig if r['arm']==arm]
        old=[r for r in bound if r['arm']==arm]
        assert [r['j'] for r in z]==list(range(8,16))
        assert len({r['profile'] for r in z})==1
        for r,v,f in zip(z,src[8:],old[8:],strict=True):
            assert r['source']==[x['order'] for x in src[:8]]
            assert r['order']==v['order']==f['order']
            q=r['policies']
            assert q['local']==v['even-freq']+v['extra'] and q['decay']==v['even-decay']+v['extra']
            assert set(q)==set(names) and min(q.values())>=f['future'] and max(q.values())<=f['cold']+v['extra']
        m={k:sum(r['policies'][k] for r in z) for k in names}
        matrix.append(m)
        local=min(m['local'],m['decay'])
        best=min(controls,key=m.get)
        print(f"| {arm} | {local/1e9:.3f} | {m['program']/1e9:.3f} | {1-m['program']/local:.2%} | "
              f"{best} | {1-m['program']/m[best]:.2%} |")
    print('\n| Rule | Fresh GB | Timed GB | Four examples GB |')
    print('|---|---:|---:|---:|')
    for k in names:print(f"| {k} | "+' | '.join(f'{m[k]/1e9:.3f}' for m in matrix)+' |')
    print('\nLast eight requests for each program. All totals include the rewritten ID uploads. '
          'Prior counts use the first eight requests only. No timing inference.')


if __name__=='__main__':
    report(sys.argv[1])
