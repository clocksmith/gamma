"""Count decisions and charge each program including names and scales."""
from itertools import product
from desks import DESKS,METHODS
from desk_report import verified
from desk_full import alternatives
from recount import RAW,read,require


def report():
    order=('local','weight','response')
    entries=read(RAW/'taps.json')
    arms=[d+'_'+m for d in DESKS for m in METHODS]
    domains,panel=alternatives(verified('desk01',arms)[1])
    best=set.intersection(*panel['near'])
    full={q[0] for q in read(RAW/'ranges.json')[1]['rows'] if q[1] and q[2]}
    require(len(full)==60 and len(best)==59,'original comparisons')
    table={}
    for r,(method,d) in zip(entries,product(order,DESKS),strict=True):
        require((r['rule'],r['desk'])==(method,d),'order')
        records=r['grades']
        cases={k for k,v in domains.items() if v==d}
        require({q[0] for q in records}==cases and len(records)==len(cases),'population')
        require(all(len(q[3])==64 and q[1] in (0,1) and q[2] in (0,1) for q in records),'grading')
        a={q[0] for q in records if q[1]}
        b={q[0] for q in records if q[2]}
        if method=='local':require(r['sha'] is None,'float')
        else:require(len(r['sha'])==64 and r['bytes']<=16384,'packet')
        table[method,d]=a,b,r['bytes']
    for d in DESKS:require(table['weight',d][2]==table['response',d][2],'size match')
    print('# Shared sign vectors across word positions')
    print('\nThe last row for each method sums its six programs. Local counts FP32 arrays only. Both compact rows include the full packet.')
    print('\n| Fit | Desk | B | Actions | Fields | Exact | Won vs full | Lost | Won vs retrieval | Lost |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    done=[]
    for m in order:
        for d in (*DESKS,'all'):
            z=[table[m,t] for t in DESKS if d in (t,'all')]
            action=set.union(*(r[0] for r in z))
            args=set.union(*(r[1] for r in z))
            n=sum(r[2] for r in z)
            here={k for k,v in domains.items() if d in (v,'all')}
            hit=action&args
            print('|',m,'|',d,'|',f'{n:,}','|',' | '.join(str(len(s)) for s in
                (action,args,hit,hit-full,(full&here)-hit,hit-best,(best&here)-hit)),'|')
        done.append(hit)
    l,w,r=done
    print(f'\nResponse fitting fixes {len(r-w)} and loses {len(w-r)} vs weight fitting.')
    print(f'The largest compact packet is {max(table["response",d][2] for d in DESKS):,} bytes.')
    print('Check live serving.' if len(r)>=max(59,len(l)-2,len(w)+4) else 'Stop this representation before live service.')


if __name__=='__main__':
    report()
