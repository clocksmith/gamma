"""Recount every operation and clock from the installed images."""
from pathlib import Path
import statistics,sys,json
from handoff import need
from verify_gqa import quant


def scheduled():
    pieces=['A AB ABC BC C','B BA BCA CA A','C CB CBA BA A','A AC ABC BC B','B BC BAC AC C',
            'C CA CAB AB A','A AB B','B BA A','A AB ABC BC C']
    return [s for o in pieces for s in o.split()+['']]*2


def summary(q):
    need(len(q)==100 and sum(len(v) for v in q)>100,'schedule')
    return q


def check(raw,prior):
    history=[json.loads(row) for row in Path(prior).read_text().splitlines()]
    q=json.loads(Path(raw).read_bytes())
    need(q['original']==history[0]['origin']==q['flat'][''] and q['live_bytes']==84934656 and
         q['bits']==512 and q['threads']==6 and q['tree_bytes']==13824,'conditions')
    need(set(q['descriptions'])==set('ABCQU') and all(q['descriptions'][s]==history[0]['packets'][s]
         for s in 'ABCQU'),'packets')
    for name in 'A AB ABC BC BA B C Q U'.split():
        need(history[-1]['singles'][name]['install']['sha']==q['flat'][name],'image')
    if q['reg_errors']:return dict(pass_primary=False,failed=q['reg_errors'])
    streams=[]
    special={}
    late=[]
    need(len(q['runs'])==3 and set(q['states'])==set(scheduled()+['Q','U']) and
         len(set(q['states'].values()))==len(q['states']),'destinations')
    for i,job in enumerate(q['runs']):
        need(job['both']==(i==1) and job['final']==q['original'],'final integrity')
        records=job['records']
        if i<2:trail=summary(scheduled())
        else:trail=[tag for order in ['AQU','QUA','UAQ']*3+['AQU'] for name in order for tag in [name,'']]
        need([r['dest'] for r in records]==trail and [r['start'] for r in records]==['']+trail[:-1],'order')
        for j,r in enumerate(records):
            m=r['start'];n=r['dest']
            p=0
            while p<min(len(m),len(n)) and m[p]==n[p]:p+=1
            ops=len(m)+len(n)-2*p
            need(r['operations']==ops and r['digest']==q['states'][n],'registered path')
            dims={'Q':80640,'U':793344}
            need(r['encoded']==sum(2388 if d=='U' else 4092 for d in n) and
                 r['params']==dims.get(m+n,22344*ops),'parameters')
            times=[r[k] for k in ('lookup_ns','prepare_ns','input_ns','write_and_leaf_ns')]
            need(0<=min(times)<=sum(times)<=r['total_ns']<=r['wall_ns'],'timing')
            if r['wall_ns']>=20_000_000:late.append(dict(run=i,index=j,change=[m,n],ns=r['wall_ns']))
        wall=[r['wall_ns'] for r in records]
        need(sum(wall)<=job['wall_ns'],'total')
        if i<2:
            peeled=[v['wall_ns'] for v in records if len(v['start'])==3 and v['dest']==v['start'][1:]]
            need(len(peeled)==14,'removals')
            parts={k:statistics.median(r[k] for r in records)/1e6 for k in
                   ('lookup_ns','prepare_ns','input_ns','write_and_leaf_ns')}
            streams.append(dict(full=job['both'],all=quant(wall),peeled=quant(peeled),median_ms=parts,
                             strict=max(wall)<20000000))
        else:
            for code in 'AQU':
                special[code]={k:quant([z['wall_ns'] for z in records if z[k]==code]) for k in ('dest','start')}
                need(all(v['count']==10 for v in special[code].values()),'replications')
    return dict(pass_primary=streams[0]['strict'],traces=streams,individual=special,late=late,
                registration_s=q['register_ns']/1e9,open_s=q['open_ns']/1e9,states=len(q['states']),
                peak_kib=q['peak_kib'],input_s=q['receive_ns']/1e9,total_s=q['elapsed_ns']/1e9,root=q['original'])


if __name__=='__main__':print(json.dumps(check(*sys.argv[1:]),sort_keys=True,indent=1))
