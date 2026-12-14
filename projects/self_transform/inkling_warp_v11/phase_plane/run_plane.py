"""Learn the ordinary phase field. Evaluate reversible deployment without target access."""
import argparse,gc,hashlib,resource,sys,time
from pathlib import Path
import numpy as np
import torch as t
import fit_real as cx
import fit_budget as ft
import budget_map as bm
from complex_map import sha
from fit_real import read,write
from measure import grid
from train_functions import svd
from dense import check,hashit,parts
import dense as dp
import oracle as ref
LAYERS=(4,6,7,8,9,10,13,14,16,18,19,20,22)
ORDER=('direct','plane','fixed','wide','full','normalized')
PAST=Path('../radius/measured')

def construct(a,b,gain,site,root,axis):
    start=time.perf_counter()
    u,v,_=svd(a,b,gain)
    u,v=u.numpy(),v.numpy()
    opts=ft.prepare(u,v)
    times=dict(common_s=time.perf_counter()-start)
    packets={}
    for k in ['direct','wide']:
        tic=time.perf_counter()
        with dp.width(k=='wide'):
            codes,angles,info=ft.solve(u,v,opts,'phase',True)
            bc=bm.encode(site,root.hex(),codes,angles,False)
        for kind in (('direct','plane','fixed') if k=='direct' else ('wide',)):
            packets[kind]=dp.make_packet(bc,axis,kind,root)
        times[k]=dict(seconds=time.perf_counter()-tic,terms=len(codes),
                      units=sum(info['rates']),accepted=info['accepted'])
    return packets,times

def observe(q,s,site,root,axis,kind,payload,source):
    if kind=='full':
        factors=source
    else:
        name='direct' if kind=='normalized' else kind
        factors=dp.restore_field(payload,site,root,axis,name)
    return ref.score(q,s,dp.expand(axis,root,site),kind,factors,source,dp.field,parts)

def one(site,j,row,files,ab,base,axis):
    start=time.perf_counter()
    q,s,root,raw=base
    a,b=ab
    old=read(PAST/str(site)/f'{j:02d}.json')
    check((site,j,row['repo'],row['commit'],files['model']['sha256'],sha(a,b),root.hex(),raw)==
          (old['site'],old['index'],old['repo'],old['commit'],old['source']['model']['sha256'],
           old['factor_sha'],old['initial'],old['raw']),'reference binding')
    ref0=old['arms']['phase_turn']
    gain=row['alpha']/row['rank']
    rows=(b.double().numpy()*gain,a.double().numpy())
    for piece in rows:piece.flags.writeable=False
    pk,fit=construct(a,b,gain,site,root,axis)
    check(hashit(pk['direct']).hex()==ref0['packet_sha'],'BC01 mismatch')
    meta=dict(site=site,index=j,repo=row['repo'],commit=row['commit'],source=files['model']['sha256'],
              source_factor_bytes=sum(z.nbytes for z in (a,b)),factor=sha(a,b),initial=root.hex(),
              raw=raw,axis=hashit(axis).hex(),target=old['target_sha'],energy=old['bounds']['target'],
              bits=old['bounds']['bits'],fit=fit,arms={})
    for kind in ORDER:
        tick=time.perf_counter()
        code=pk.get('direct' if kind=='normalized' else kind)
        o=observe(q,s,site,root,axis,kind,code,rows)
        if o['rejected'] is None:
            check((o['bits'],o['energy'],o['target'])==(meta['bits'],meta['energy'],meta['target']),'target changed')
        if kind=='direct':
            check(o['sha']==ref0['apply']['sha'] and o['error']==ref0['exact'],'ordinary reference')
        m=meta['arms'][kind]=dict(reference=o,reference_s=time.perf_counter()-tick,
              packet_bytes=0 if code is None else len(code),packet_sha=None if code is None else hashit(code).hex())
        if kind=='normalized':continue
        def apply(before,sg):
            return dp.move(q,s,site,root,before,None if kind in ('direct','wide') else axis,kind,
                           code,sg,rows if kind=='full' else None)
        state,m['install']=apply(root,1)
        check(m['install']['rejected']==o['rejected'],'different preflight')
        if o['rejected'] is not None:
            check(state==root,'write after overflow')
            continue
        check(state.hex()==o['sha'],'different deployed grid')
        back,m['undo']=apply(state,-1)
        check(back==root,'unwind')
    meta['seconds']=time.perf_counter()-start
    return meta,(pk['plane'],meta['arms']['plane']['install']['sha'])

def stack_check(site,base,axis,stack):
    q,s,root,raw=base
    p=dp.expand(axis,root,site)
    result={}
    for j,k in [(6,8),(8,6)]:
        live=root
        trial=result[str(j)+str(k)]=[]
        for op,want in [(j,stack[j][1]),(k,None),(-k,stack[j][1]),(-j,root.hex()),(k,stack[k][1]),(-k,root.hex())]:
            code=stack[abs(op)][0]
            sign=1 if op>0 else -1
            ab=dp.restore_field(code,site,root,axis,'plane')
            h=hashlib.sha256()
            rejected=None
            for sl in parts():
                before,bad=ref.rotate(q[sl],dp.field(ab,s,sl),p[sl],False,sign)
                if bad.any():
                    rejected=int(sl.start+bad.argmax())
                    break
                h.update(before)
            del ab,before
            h.update(s)
            nxt,record=dp.move(q,s,site,root,live,axis,'plane',code,sign)
            trial.append(dict(op=op,before=live.hex(),**record))
            check(record['rejected']==rejected,'stack preflight')
            if rejected is not None:
                check(op>0 and nxt==live,'unsafe stack')
                if nxt!=root:
                    back,y=dp.move(q,s,site,root,nxt,axis,'plane',stack[j][0],-1)
                    check(back==root,'failed recovery')
                    trial.append(dict(op=-j,before=nxt.hex(),**y))
                break
            check(h.digest()==nxt and (want is None or want==nxt.hex()),'state disagreement')
            live=nxt
        check(hashit(q,s)==root,'stack teardown')
    return result

def main(args):
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    check(sys.byteorder=='little' and bm.alphabet_bytes('phase')==Path('../complex_budget/alphabet.bin').read_bytes(),'constants')
    cx.PINS.clear()
    cx.PINS.update({i:None for i in LAYERS})
    args.out.mkdir()
    tic=time.perf_counter()
    entry=read(cx.SOURCE/'receipts/start.json')['projection']
    datasets=cx.acquire()
    prep=time.perf_counter()-tic
    for site in LAYERS:
        out=args.out/str(site)
        out.mkdir()
        q,s,r,raw=grid(site,args.pipe,entry[f'model.layers.{site}.'+cx.MOD])
        root=bytes.fromhex(r)
        base=q,s,root,raw
        begin=time.perf_counter()
        axis=dp.choose(q,root,site)
        axis_s=time.perf_counter()-begin
        ref.ref_axis(q,dp.expand(axis,root,site))
        stack={}
        for j,row,files,store in datasets:
            check(time.perf_counter()-tic<7100,'time ceiling')
            z,pair=one(site,j,row,files,store[site],base,axis)
            if j in (6,8):stack[j]=pair
            write(out/f'{j:02d}.json',z)
            print('site',site,'source',j,'seconds',round(z['seconds'],3),
                  'rejections',sum(v['reference']['rejected'] is not None for v in z['arms'].values()),flush=True)
            del z,pair
            gc.collect()
        transitions=stack_check(site,base,axis,stack)
        write(out/'stack.json',dict(site=site,axis_bytes=len(axis),axis_s=axis_s,initial=r,raw=raw,
                                   axis_sha=hashit(axis).hex(),transitions=transitions,final=hashit(q,s).hex()))
        del q,s,base
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-tic,acquisition_s=prep,platform=sys.platform,
          torch=str(t.__version__),numpy=np.__version__,peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--public-factors',action='store_true',required=True)
    parser.add_argument('--pipe',action='store_true')
    parser.add_argument('--out',type=Path,required=True)
    main(parser.parse_args())
