"""Recompute the timings and the requested state at every generated switch."""
import json,sys,math,statistics
from pathlib import Path


def need(v,k):
    if not v:raise ValueError(k)


def analyze(data):
    z=data
    need(z['startup']==z['final'] and len(bytes.fromhex(z['final']))==32,'flat digest')
    h={tuple(r['order']):r['digest'] for r in z['roots']}
    a,b=z['packet_sha']
    need(set(h)=={(),(a,),(b,),(a,b),(b,a,)} and len(set(h.values()))==5,'states')
    need(z['bytes']==84934656 and z['leaf_rows']==16 and z['leaf_bytes']==13824,'arrays')
    need(len(z['events'])==200,'events')
    shape=[0,1,2,1,0]
    groups={}
    for j,r in enumerate(z['events']):
        loop=j//8
        step=j%4
        prior=(j//4+loop)%2==0
        need(r['iteration']==loop and step==r['step'] and prior==r['full'],'clock order')
        u,v=(a,b) if loop%2==0 else (b,a)
        dest=[(u,),(u,v),(v,),()][step]
        need(r['digest']==h[dest] and len(dest)==r['next'] and r['stack']==shape[step],'expected state')
        need(r['encoded']==sum(z['lengths'][i] for i,x in enumerate([a,b]) if x in dest),'menu')
        ms=r['total_call_ns']/1e6
        need(ms>=r['total_ns']/1e6>0 and sum(r[k] for k in (
                'prepare_ns','input_ns','preflight_ns','write_and_leaf_ns'))<=r['total_ns'],'cost')
        groups.setdefault('double' if prior else 'single',[]).append(r)
    summary={}
    for title,ev in groups.items():
        samples=sorted(r['total_call_ns']/1e6 for r in ev)
        summary[title]=dict(n=len(samples),passes=sum(s<20 for s in samples),static=sum(r['static'] for r in ev),
            median=statistics.median(samples),p99=samples[98],max=max(samples),
            by_step=[statistics.median(r['total_call_ns']/1e6 for r in ev if r['step']==i) for i in range(4)],
            params=max(r['params'] for r in ev),
            median_input=statistics.median(r['input_ns']/1e6 for r in ev),
            median_write=statistics.median(r['write_and_leaf_ns']/1e6 for r in ev))
    return summary


if __name__=='__main__':
    records=[json.loads(Path(k).read_bytes()) for k in sys.argv[1:]]
    for i,r in enumerate(records):
        if i and r['source']==records[0]['source']:
            for k in ('roots','startup','packet_sha','final','bytes'):need(r[k]==records[0][k],'host mismatch '+k)
    print(json.dumps([analyze(r) for r in records],sort_keys=True,indent=1))
