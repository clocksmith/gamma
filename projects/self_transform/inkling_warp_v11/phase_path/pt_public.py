"""Fit the fixed menu to the original verified public factor pairs. No task decisions."""
from pathlib import Path
import argparse,hashlib,math,sys,time,resource
import numpy as np
import torch as t
import budget_map as bm
import fit_budget as ft
import fit_real as cx
from fit_real import read,write
from complex_map import sha
from train_functions import svd
from pt_code import MODES,SIZE,load_table
from path_dp import require
import pt_packet as pkt
import pt_fit as fit

SITES=(11,17,23)
def baseline(q,s,site,root,u,v,options,field,ss,prior):
    tic=time.perf_counter()
    terms,angle,trace=ft.solve(u,v,options,'phase',True)
    program=bm.encode(site,root,terms,angle)
    fit_s=time.perf_counter()-tic
    result=bm.pair(q,s,site,root,program,field,ss)
    second=bm.pair(q,s,site,root,program,field,ss)
    require(prior['apply']['sha']==result['apply']['sha']==second['apply']['sha'] and
            prior['packet_sha']==result['packet_sha'] and second['undo']['sha']==root,'baseline replay')
    return dict(**result,repeat=second['apply'],back=second['undo'],fit_s=fit_s,trace=trace)

def check_readback(program,mode,body,site,root,terms,angle):
    a,b=pkt.unpack(program,site,root,mode,body)
    u,v=ft.factors(terms)
    if angle.any():v=ft.rotate(v,-angle)
    require(np.array_equal(a,u) and np.array_equal(b,v),'encoded coefficient mismatch')

def one(j,row,site,files,ab,base,library):
    start=time.perf_counter()
    prior=read(Path('../complex_budget/measured')/str(site)/f'{j:02d}.json')
    q,s,root=base
    a,b=ab
    weight=row['alpha']/row['rank']
    require(prior['initial']==root and prior['factor_sha']==sha(a,b),'original state')
    name=f'model.layers.{site}.'+cx.MOD
    r=read(cx.SOURCE/'spectra'/f'{j:02d}.json')
    require(files['model']['sha256']==r['file_sha']==prior['source']['model']['sha256'],'adapter identity')
    field=((b.double()@a.double())*weight).numpy()
    ss=float(np.square(field).sum())
    require(np.isfinite(field).all() and math.isclose(prior['ss'],ss,rel_tol=1.e-9),'source energy')
    tic=time.perf_counter()
    u,v,d=svd(a,b,weight)
    t.testing.assert_close(d,t.tensor(r['singular'][name],dtype=t.float64),atol=1.e-12,rtol=1.e-8)
    u,v=u.numpy(),v.numpy()
    options=ft.prepare(u,v)
    common=time.perf_counter()-tic
    report=dict(index=j,site=site,repo=row['repo'],commit=row['commit'],initial=root,ss=ss,
                public=files['model']['sha256'],factor_sha=sha(a,b),common_s=common,arms={})
    report['arms']['earlier']=baseline(q,s,site,root,u,v,options,field,ss,prior['arms']['phase_turn'])
    for mode,body in library.items():
        tic=time.perf_counter()
        book=load_table(body,mode)
        terms,angle,trace=fit.optimize(u,v,options,book)
        program=pkt.encode(site,root,mode,body,terms,angle)
        fit_s=time.perf_counter()-tic
        check_readback(program,mode,body,site,root,terms,angle)
        out=pkt.run(q,s,site,root,mode,body,program,field,ss)
        measure=[x for pair in terms for x in pair if x.alphabet==fit.PATH]
        report['arms'][mode]=dict(**out,trace=trace,fit_s=fit_s,terms=len(terms),
            rates=[z[0].bits for z in terms],angles=angle.tolist(),
            descriptors=[[z.desc() for z in pair] for pair in terms],
            paths=len(measure),pairs=sum(z.ids.size for z in measure),
            dependency=hashlib.sha256(body).hexdigest())
        del book,terms,measure
    require(tuple(report['arms'])==('earlier',*MODES),'roster')
    report['elapsed_s']=time.perf_counter()-start
    return report

def go(args):
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    require(sys.byteorder=='little','endianness')
    tic=time.perf_counter()
    train=read(args.source/'comparison.json')
    require(bm.alphabet_bytes('phase')==Path('../complex_budget/alphabet.bin').read_bytes(),'shared baseline')
    library={k:(args.source/(k+'.bin')).read_bytes() for k in MODES}
    for k,z in library.items():
        require(len(z)==SIZE[k] and hashlib.sha256(z).hexdigest()==train['methods'][k]['sha'],'changed model')
    require(train['selection']['choice']==read('synthetic.json')['chosen'],'selection')
    args.out.mkdir()
    cx.PINS.clear()
    for site in SITES:
        cx.PINS[site]=read(Path('../complex_budget/measured')/str(site)/'01.json')['projector_sha']
    data=cx.acquire()
    load_s=time.perf_counter()-tic
    for site in SITES:
        folder=args.out/str(site)
        folder.mkdir()
        q,s,start=cx.grid(site,args.pipe)
        base=(q.numpy(),s.numpy(),start)
        for j,row,files,store in data:
            require(time.perf_counter()-tic<7130,'time ceiling')
            item=one(j,row,site,files,store[site],base,library)
            write(folder/f'{j:02d}.json',item)
            print('site',site,'release',j,'seconds',round(item['elapsed_s'],3),flush=True)
        del q,s,base
    write(args.out/'timing.json',dict(elapsed_s=time.perf_counter()-tic,load_s=load_s,
           platform=sys.platform,torch=str(t.__version__),numpy=np.__version__,
           peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))

if __name__=='__main__':
    arg=argparse.ArgumentParser()
    arg.add_argument('--public-factors',action='store_true',required=True)
    arg.add_argument('--pipe',action='store_true')
    arg.add_argument('--source',type=Path,default=Path('learned'))
    arg.add_argument('--out',type=Path,required=True)
    go(arg.parse_args())
