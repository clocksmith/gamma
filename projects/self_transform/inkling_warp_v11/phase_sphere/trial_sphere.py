"""Tilewise reconstruction, comparison, charge projection reads to every switch."""
from collections import Counter
import math,time,hashlib,sys,resource,gc,platform
import argparse
from pathlib import Path
import numpy as np
import torch as pt
from field import (W,F,TILE,NAMES,WORK,costs,move,product,validate,freeze,sha,
    require,signed,undo_signed,sorted_signs,observer_inverse,slices,transition)
import fit_real as cx
from complex_map import sha as tens
from fit_real import write,read

METHODS=(*NAMES[:4],'signed','oracle')
LAYERS=(17,23)
# physical scale units common to all rows at a site
def units(s):
    m=[float(x).as_integer_ratio() for x in s[:,0]]
    den=max(t for _,t in m)
    require(den&(den-1)==0,'dyadic units')
    return [(n*(den//t))**2 for n,t in m],den

def memory():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)

def objective(r):
    return [int(lo)+(int(hi)<<64) for lo,hi in zip(r[:10:2],r[1:10:2],strict=True)]

def observe(q,s,rows):
    ceiling=validate(s,rows)
    weights,den=units(s)
    attempts={}
    start=time.perf_counter()
    field=hashlib.sha256()
    mark={k:hashlib.sha256() for k in METHODS}
    hsign=hashlib.sha256()
    checks=Counter()
    for k in METHODS:attempts[k]=Counter(dict(applied=0,changed=0,energy_wrong=0,
            energy_max=0,wrong_code=0,wrong_row=0,adjustments=0,failed=0,error=0,
            free=0,lower=0,pairs=0,adapter=0,rounding=0))
    def one(sl):
        x=q[sl];step=s[sl]
        norm=np.sum(x.astype(np.int64)**2,1)
        d=product(s,rows,sl);field.update(d)
        for k,record in attempts.items():
            label=np.zeros((len(x),3),np.int32)
            tick=time.perf_counter()
            if k=='signed':
                y,p=signed(x,d)
                require(np.array_equal(undo_signed(y,p),x),'signed undo')
                hsign.update(p)
            elif k=='oracle':
                y=sorted_signs(x,d)
                require(np.array_equal(np.sort(np.abs(y)),np.sort(np.abs(x))),'permutation')
            else:
                y,label=move(x,d,step,NAMES.index(k))
            record['processing_s']+=time.perf_counter()-tick
            bad=(label[:,0]!=0)
            # A failure of the inverse only leaves a valid mathematical
            # control output for modes 1 and 2. Keep those for the score.
            if k in ('nearest','repaired'):
                missed=(label[:,0]==11)
                label[missed,2]=W
                record['inverse_refusals']+=int(missed.sum())
                bad&=~missed
            if bad.any():
                record['failed']+=int(bad.sum())
                for code in label[bad,0]:
                    record[f'failure_{code}']+=1
                if 'first_failure' not in record:record['first_failure']=sl.start+int(bad.argmax())
            ok=~bad
            record['applied']+=int(ok.sum())
            if not ok.any():continue
            if k=='add':
                require(np.array_equal(y[ok],(x+(d+F//2)//F)[ok]),'integer add')
            if k=='turn':
                # Decode from the edited words alone by independent bisection.
                alt=observer_inverse(y[ok],d[ok],step[ok])
                record['independent_wrong']+=int(np.count_nonzero(alt!=x[ok]))
                recovered,cert=move(y[ok],d[ok],step[ok],4)
                require(not cert[:,0].any() and np.array_equal(recovered,x[ok]),'observed inverse')
            diff=(np.sum(y.astype(np.int64)**2,1)-norm)[ok]
            if k in ('signed','oracle','repaired','turn'):require(not diff.any(),'energy equality')
            mark[k].update(y[ok])
            record['adjustments']+=int(label[ok,1].sum())
            record['wrong_code']+=int(label[ok,2].sum())
            record['wrong_row']+=int(np.count_nonzero(label[ok,2]))
            record['changed']+=int(np.count_nonzero((x!=y)[ok]))
            record['energy_wrong']+=int(np.count_nonzero(diff))
            record['energy_max']=max(record['energy_max'],int(np.max(np.abs(diff))))
            t=costs(x,d,y)
            require(np.array_equal(t[:,10],norm) and np.array_equal(t[ok,11].astype(np.int64)-norm[ok],diff),'cost observer')
            for i in np.flatnonzero(ok):
                weight=weights[sl.start+int(i)]
                lo,pair,free,energy,error=objective(t[i])
                require(free<=lo<=pair and free<=error and free<=energy,'free bound')
                if k in ('turn','repaired','signed','oracle'):require(lo<=error,'energy bound')
                if k=='signed':require(pair<=error,'pair bound')
                if k=='add':require(free==error,'nearest free')
                for key,value in zip(('lower','pairs','free','adapter','error','rounding'),
                                     (lo,pair,free,energy,error,W),strict=True):
                    record[key]+=value*weight
                checks[k]+=1
    for sl in slices(len(q)):one(sl)
    out={}
    for k,r in attempts.items():
        mark[k].update(s)
        require(r['applied']==checks[k] and r['applied']+r['failed']==len(q),'coverage')
        out[k]=dict(r,digest=None if r['failed'] else mark[k].hexdigest())
    return dict(seconds=time.perf_counter()-start,denominator=(F*den)**2,product_limit=ceiling,
        step_sha=sha(s),field_sha=field.hexdigest(),signed_sha=hsign.hexdigest(),arms=out)

def fitted(site,data,root):
    sources={}
    fields={}
    for j,row,files,store in data:
        a,b=store[site]
        old=read(Path('../complex_lora/measured')/str(site)/f'{j:02d}.json')
        require((j,site,row['repo'],row['commit'],files['model']['sha256'],tens(a,b),root)==
            (old['index'],old['site'],old['repo'],old['commit'],old['source']['model']['sha256'],
              old['factor_sha'],old['initial']),'reference')
        gain=row['alpha']/row['rank']
        lo,hi=(b.double().numpy()*gain,a.double().numpy())
        fields[j]=freeze([(np.ascontiguousarray(lo),np.ascontiguousarray(hi))])
        sources[j]=dict(repo=row['repo'],revision=row['commit'],model=files['model']['sha256'],
                        factor=old['factor_sha'],gain=gain,rank=row['rank'],expanded=lo.nbytes+hi.nbytes,
                        fp32=(a.numel()+b.numel())*4,release_bytes=files['model']['bytes'])
    return fields,sources

def main(args):
    pt.set_num_threads(1)
    pt.set_grad_enabled(False)
    pt.use_deterministic_algorithms(True)
    started=time.perf_counter()
    args.out.mkdir()
    data=cx.acquire()
    require([r[0] for r in data]==list(range(1,10)) and sys.byteorder=='little','roster')
    write(args.out/'start.json',dict(python=sys.version,torch=str(pt.__version__),numpy=np.__version__,
            platform=sys.platform,machine=platform.machine(),tile=TILE,scratch=WORK,setup_s=time.perf_counter()-started))
    def budget():
        require(time.perf_counter()-started<5400 and memory()<3*2**30,'budget')
    for site in LAYERS:
        dest=args.out/str(site);dest.mkdir()
        x,sc,root=cx.grid(site,args.pipe)
        q,s=x.numpy(),sc.numpy()
        del x,sc
        s.flags.writeable=False
        require(q.shape==(2304,W) and sha(q,s)==root and int(np.abs(q).max())==16384,'grid')
        fields,sources=fitted(site,data,root)
        write(dest/'base.json',dict(site=site,root=root,scale=sha(s),raw=cx.PINS[site],sources=sources))
        def collect(key):
            return sum((fields[int(c)] for c in key),())
        outputs={'':root}
        for key in ('1','2','3','4','5','6','7','8','9','12','126','26'):
            budget()
            rows=collect(key)
            result=observe(q,s,rows)
            rec=result['arms']['turn']
            if not rec['failed']:
                install=transition(q,s,(),rows,root,rec['digest'])
                require(sha(q,s)==rec['digest'],'live state')
                undo=transition(q,s,rows,(),rec['digest'],root)
                require(sha(q,s)==root,'live base')
                outputs[key]=install['after']
                result.update(install=install,undo=undo)
            else:
                require(root==sha(q,s),'failure atomicity')
            write(dest/f'set-{key}.json',dict(site=site,active=key,root=root,peak=memory(),**result))
            print(site,key,'failed',rec['failed'],'bound ratio',round(math.sqrt(rec['error']/max(1,rec['lower'])),6),
                  'other decode misses',rec.get('independent_wrong'),'age',int(time.perf_counter()-started),flush=True)
        moves=[]
        schedule=['','1','12','126','26','6','']
        if all(k in outputs for k in schedule):
            for old,new in zip(schedule,schedule[1:]):
                budget()
                a=transition(q,s,collect(old),collect(new),outputs[old],outputs[new])
                require(sha(q,s)==outputs[new],'stack')
                moves.append(dict(old=old,new=new,**a))
        require(sha(q,s)==root,'teardown')
        write(dest/'stack.json',dict(site=site,live=moves,final=root))
        del q,s,rows,fields
        gc.collect()
    require(not args.pipe or not sys.stdin.buffer.read(1),'extra bytes')
    budget()
    write(args.out/'end.json',dict(wall_s=time.perf_counter()-started,peak=memory()))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--public-factors',required=True,action='store_true')
    p.add_argument('--pipe',action='store_true')
    p.add_argument('--out',type=Path,required=True)
    main(p.parse_args())
