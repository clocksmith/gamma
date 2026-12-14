"""Recompute eligibility, measured errors and the 100 transition verdict from receipts."""
from pathlib import Path
import hashlib,json,math,statistics,sys
from itertools import combinations

def require(v,text):
    if not v:raise ValueError(text)

def read(path):
    return json.loads(Path(path).read_bytes())

def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def valid(value):
    return isinstance(value,str) and len(value)==64 and len(bytes.fromhex(value))==32

def check_direct(d):
    tabs=[''.join(t) for k in range(1,5) for t in combinations('HCVD',k)]
    layers=['11','17','23']
    a=read('../float_merge/measured.json')['states']
    require(sorted(d['sites'])==layers==sorted(d['roots']),'sites')
    require(all(valid(v) for v in d['roots'].values()),'roots')
    for i in layers:require(set(d['sites'][i])==set(tabs),'direct coverage')
    out={}
    for mode in ('bf16','fp16'):
        table={}
        for t in tabs:
            rows=[]
            for i in layers:
                layer=d['sites'][i][t]
                r=layer[mode]
                n=r['words']
                require(valid(layer['sum']) and valid(r['ordinary']),'checksum')
                require(n==r['side_ok']==7077888 and r['rows']==2304,'denominator')
                require(0<=r['native_fail']<=n and 0<=r['source_fail']<=n and
                        0<=r['conversion']<=n,'mismatches')
                require(r['ambiguous']<=r['idx_bits']<=r['ambiguous']*15 and
                        0<=r['carriers']<=n-r['ambiguous'],'bits')
                require(r['side_B']==((r['idx_bits']+7)//8+(8 if r['idx_bits'] else 0)),'stream length')
                require(r['accepted_words']==r['recovered']==3072*(2304-r['failed_rows']),'carrier coverage')
                require((r['min_margin']<0)==(r['failed_rows']>0)==(r['encoded'] is None),'refusal')
                require(0<=r['flips']<=min(r['carriers'],r['idx_bits']) and
                        (r['failed_rows']>0 or valid(r['encoded'])),'embedded control')
                require(math.isclose(r['target_ss'],a[t][i]['delta_ss'],rel_tol=1e-9) and r['target_ss']>0,'FP32 norm')
                for field in ('render','stored','embedded'):
                    require(r['worst_'+field]**2<=r[field+'_ss']<=n*r['worst_'+field]**2,'range')
                rows.append(r)
            z={k:sum(row[k] for row in rows) for k in
               'native_fail source_fail conversion idx_bits side_B flips ambiguous failed_rows carriers recovered'.split()}
            energy=sum(row['target_ss'] for row in rows)
            z['min_margin']=min(row['min_margin'] for row in rows)
            z['peak_width']=max(row['peak_bits'] for row in rows)
            z['max_flipped_error']=max(row['worst_embedded'] for row in rows) if not z['failed_rows'] else None
            for fld in ('render','stored','embedded'):
                z[fld+'_error']=100*math.sqrt(sum(row[fld+'_ss'] for row in rows)/energy) if not z['failed_rows'] or fld=='render' else None
            z['cost_pp']=z['stored_error']-z['render_error'] if not z['failed_rows'] else None
            z['pass']=not z['failed_rows'] and z['stored_error']<=10. and z['cost_pp']<1.
            table[t]=z
        require(len(set(z['conversion'] for z in table.values()))==1 and
                (table['C']['conversion']==0)==(mode=='bf16'),'cast')
        out[mode]=dict(states=table,qualified=all(z['pass'] for z in table.values()),
                       applications=sum(z['recovered'] for z in table.values()),
                       native_fail=sum(z['native_fail'] for z in table.values()),
                       source_fail=sum(z['source_fail'] for z in table.values()),
                       accepted=sum(z['failed_rows']==0 for z in table.values()),
                       failed_rows=sum(z['failed_rows'] for z in table.values()),
                       minimum_spare=min(z['min_margin'] for z in table.values()))
    return out

def times(samples):
    values=sorted(samples)
    return dict(n=len(values),median=statistics.median(values),p99=values[math.ceil(.99*len(values))-1],
                largest=max(values),under20=sum(z<20 for z in values))

def check_moves(d,trace,out):
    schedule=read('schedule.json')
    first,*moves,end=trace
    require(first['event']=='loaded' and end['event']=='returned' and len(moves)==len(schedule)==100,'schedule')
    require(out['fp16']['qualified'] and not out['bf16']['accepted'],'trial eligibility')
    require(first['refusal_row']>0 and first['weights']==42467328 and first['active_factors']==1032192,'storage')
    require(first['code_hash']==sha('live.c') and first['work']>=d['record_bytes']+3072*12,'core')
    require(first['packets']==[sha('../'+item.split('|')[2].strip()) for item in
            Path('../float_merge/PLAN.md').read_text().splitlines() if '.bin |' in item],'factors')
    def expected(name):
        return [d['sites'][i][name]['fp16']['encoded'] if name else d['roots'][i] for i in ('11','17','23')]
    require(first['roots']==expected('')==end['root'],'startup and teardown')
    prior=''
    dropped=0
    for index,(step,name) in enumerate(zip(moves,schedule,strict=True)):
        require(step['index']==index and step['event']=='move' and step['old']==prior and step['new']==name,'sequence')
        require(step['input']==expected(prior) and step['output']==expected(name) and step['same_address'],'direct parity')
        require(step['read_ns']+step['op_ns']+step['verify_ns']==step['wall_ns'] and
                (step['pre_s']+step['write_s'])*1.e9<=step['op_ns']+1000,'clock')
        if (prior,name)==('HCV','CV'):dropped+=1
        prior=name
    require(not prior and dropped and set(schedule)==set(out['fp16']['states'])|{''},'coverage')
    measures={f:times(z[f]*scale for z in moves) for f,scale in
              [('pre_s',1e3),('write_s',1e3),('read_ns',1.e-6),('op_ns',1.e-6),('verify_ns',1.e-6),('wall_ns',1.e-6)]}
    return dict(count=len(moves),sites_verified=len(moves)*3,peel=dropped,full_returns=schedule.count(''),
                root=True,first_ms=moves[0]['wall_ns']*1.e-6,rss=end['rss'],worst_case_pass=measures['wall_ns']['under20']==100,
                ms=measures,work=first['work'])

if __name__=='__main__':
    d=read('direct.json')
    out=check_direct(d)
    if sys.argv[1:]==[]:
        out['motion']=check_moves(d,[json.loads(x) for x in Path('moves.jsonl').read_text().splitlines()],out)
    else:require(sys.argv[1:]==['--direct'],'usage')
    print(json.dumps(out,sort_keys=True,indent=1,allow_nan=False))
