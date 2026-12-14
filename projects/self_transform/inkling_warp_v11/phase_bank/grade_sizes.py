"""Tensor-free chain, motion, fidelity and control checks against prior ordinary merges."""
import json,math,sys
from collections import Counter
from statistics import median
from pathlib import Path

def require(v,msg):
    if not v:raise ValueError(msg)
def unique(pairs):
    require(len(dict(pairs))==len(pairs),'duplicate keys')
    return dict(pairs)
def read(p):
    return json.loads(Path(p).read_bytes(),object_pairs_hook=unique)
def valid(h):
    return len(h)==64 and all(a in '0123456789abcdef' for a in h)
def finite(t):
    return math.isfinite(t) and t>=0
def score(path):
    info=read(path/'input.json')
    end=read(path/'end.json')
    size=info['volume']
    prev=read('../native_library/measured/input.json')
    require(info['base']==prev['base']==end['base'] and len(info['base'])==120
            and size==prev['volume']==622854144,'start')
    require(end['elapsed_s']<=21600 and info['rss']<=end['rss']<5*2**30,'budget')
    require(info['modes']==list(range(1,8)) and valid(info['sha']) and info['sha']==end['library_sha'],'methods')
    require(info['decoder_bytes']==read('decoder.json'),'codebooks')
    ids=[];total=0
    for v,k,z in zip(info['source'],(1,2,6),prev['source'],strict=True):
        r=read(f'../factor_entropy/measured/{k}.json')
        require(k==v['index']==r['index']==z['index'] and v['bytes']==r['framed'] and
            v['sha']==r['body_sha'] and v['factor_hash']==r['input_sha']==z['factor_hash'],'factors')
        ids.append(v['factor_hash']);total+=v['bytes']
    require(total==info['bytes']==49893544,'frame length')
    order=[1,3,7,6,4,0,6,2,5,0]
    old=[read(f'../native_library/measured/3-{i}.json') for i in range(10)]
    outcomes={}
    for mode in range(1,8):
        states={0:info['base']};now=info['base'];rows=[];stopped=False
        for i,mask in enumerate(order):
            rejection=path/f'{mode}-{i}-rejection.json'
            if rejection.exists():
                r=read(rejection)
                require(r['unchanged'] and r['issue']=='capacity' and r['index']==i,'rejection')
                if i:
                    recovered=read(path/f'{mode}-recovery.json')
                    require(recovered['from_sha']==now and recovered['to_sha']==states[0],'recovery')
                stopped=True;break
            u=read(path/f'{mode}-{i}.json')
            require(u['from_sha']==now and u['mode']==mode and (u['old'],u['new'])==(order[i-1],mask),'chain')
            require(u['adapter']==ids and u['bytes']==total and u['compressed']==info['sha'],'material')
            now=u['to_sha']
            require(len(now)==120 and now==states.setdefault(mask,now),'path independence')
            times={f:u[f+'_s'] for f in ('pin','extract','preflight','write','check')}
            require(all(finite(v) for v in times.values()) and math.isclose(sum(times.values()),u['seconds'])
                    and u['rss']<=end['rss'],'cost')
            weight=Counter();weight['spare']=10**9
            cursor=0
            for j,(item,prior,active) in enumerate(zip(u['proof'],old[i]['proof'],now,strict=True)):
                require(item['site']==j==prior['site'] and item['ordinary']==prior['ordinary'] and
                    item['active']==active and valid(active) and item['shape']==prior['shape'],'site')
                p=item['metrics'];r=prior['metrics']
                if not mask:
                    require(not p and item['ordinary']==active,'root')
                    continue
                # Compare both streams to their respective fixed lengths. The older
                # result used a different lossless compressor.
                nxt=cursor+item['shape'][0]*item['shape'][1]
                require(p['body']==nxt*total//size-cursor*total//size,'trial bytes')
                prev_size=old[i]['bytes']
                require(prev_size==52441255 and r['body']==nxt*prev_size//size-cursor*prev_size//size,'old bytes')
                cursor=nxt
                for name in ('raw_words','pairs','strips','aliases','rank_bytes','ordinary_error','change'):
                    require(p[name]==r[name],'same evidence '+name)
                steps=4 if mode==6 else 6
                used=p['used'];strips=p['strips'];h=strips*133
                require(p['framed']==p['body']+p['rank_bytes']+h and used==steps*p['framed'] and
                    used<=p['pairs']<=p['raw_words']//2 and
                    0<=p['pairs']-steps*(p['capacity']+h)<steps*strips and
                    strips*p['spare']<=h+p['capacity']-p['framed'],'allocation')
                require(p['peak']<=1 and (not p['two'] or mode>=6) and
                    2*p['two']<=p['moves']<=used+p['two'] and p['error']>=p['ordinary_error'],'motion')
                for key,value in p.items():
                    require(finite(value),'finite measured costs')
                    if key in ('max_delta','peak','peak_error'):weight[key]=max(value,weight[key])
                    elif key=='spare':weight[key]=min(weight[key],value)
                    else:weight[key]+=value
            row=dict(index=i,mask=mask,seconds=u['seconds'],split=times)
            if mask:
                require(weight['raw_words']==size and weight['body']==total and weight['strips']==3936,'coverage')
                row.update(metrics=dict(weight),per_byte=weight['moves']/weight['framed'],
                     used_rate=weight['moves']/(2*weight['used']),all_rate=weight['moves']/size,
                     error_relative_to_update=math.sqrt(weight['error']/weight['change']),
                     multiple_of_rounding=math.sqrt(weight['error']/weight['ordinary_error']))
                if i==6:require(rows[3]['metrics']==row['metrics'],'BC metrics')
            rows.append(row)
        if stopped:outcomes[mode]=dict(rejected=True,index=len(rows));continue
        require(now==states[0] and len(states)==8,'all states')
        t=[r['seconds'] for r in rows]
        outcomes[mode]=dict(rejected=False,rows=rows,median=median(t),maximum=max(t),elapsed=sum(t))
    require(sum(v.get('elapsed',0) for v in outcomes.values())+info['fetch_s']+info['prepare_s']<=end['elapsed_s'],
            'times within session')
    all_ok=all(not v['rejected'] for v in outcomes.values())
    verdict=dict(all_verified=all_ok,binary_feasible=any(not outcomes[i]['rejected'] for i in (1,2,4)))
    if all_ok:
        which=(0,1,2,3,4,7,8)
        comp={}
        for i in (1,2,3,4,6,7):
            a=outcomes[5]['rows'];b=outcomes[i]['rows']
            parts=[]
            for j in which:
                p=a[j]['metrics'];q=b[j]['metrics']
                parts.append(dict(mask=a[j]['mask'],saving=1-p['moves']/q['moves'],
                    passes=100*p['moves']<=97*q['moves'],fidelity=p['displacement']<=q['displacement'],
                    displacement_ratio=p['displacement']/q['displacement'],error_ratio=p['error']/q['error']))
            comp[i]=parts
        matched=[row for i in (1,2,4) for row in comp[i]]
        verdict.update(minimum_saving=min(d['saving'] for d in matched),
            movement=all(d['passes'] for d in matched),fidelity=all(d['fidelity'] for d in matched),
            triple=all(outcomes[3]['rows'][j]['metrics']['moves']<outcomes[2]['rows'][j]['metrics']['moves']
                    for j in which),by_control=comp)
    return dict(outcomes=outcomes,tests=verdict,elapsed=end['elapsed_s'],peak=end['rss'],
                inputs=total,active_bytes=size*2,decoders=info['decoder_bytes'])

if __name__=='__main__':print(json.dumps(score(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
