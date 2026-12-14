"""One in-memory model, no input arrays on disk and no forwarding of requests."""
import argparse,sys,time,json,gc,resource
from pathlib import Path
import torch
import numpy as np
import library as bank,change as tr,cells as c,codes
from coords import require
from project import label,provisioned

VOLUME=622854144
PATHS=[[1,3,7,6,4,0],[6,2,5,0]]
def save(path,x):
    with path.open('x') as f:
        json.dump(x,f,indent=2,sort_keys=True,allow_nan=False)
        f.write('\n')
def load(pipe):
    known=json.loads(Path('../native_gauge/measured/projections.json').read_bytes())
    sites=[]
    provider=None if pipe else provisioned()
    for i,key in enumerate(bank.KEYS):
        v=known[i];s=v['dimensions']
        n=2*s[0]*s[1]
        buf=sys.stdin.buffer.read(n) if pipe else next(provider)
        require(len(buf)==n and label(key)==v['key'] and c.sha(buf)==v['raw'],'base source')
        w=np.empty(s,'u2')
        data=np.frombuffer(buf,'<u2').reshape(s)
        for sl in c.tiles(s[0]):
            w[sl]=(data[sl].astype('u4')<<16).view('f4').astype('f2').view('u2')
        require(c.sha(w)==v['initial'],'base conversion')
        sites.append(w)
        del data,buf
        if (i+1)%10==0:print('received',i+1,'rss',tr.rss(),flush=True)
    require((not pipe or not sys.stdin.buffer.read(1)) and sum(w.size for w in sites)==VOLUME,'inputs')
    return sites

def main(args):
    start=time.perf_counter()
    torch.set_num_threads(1);torch.set_grad_enabled(False)
    out=args.out;out.mkdir()
    # Read the checkpoint first so the streaming peer can finish immediately.
    sites=load(args.pipe)
    base=tr.pin(sites)
    first=time.perf_counter()
    payload,meta=bank.pack_releases()
    sig=[q['factor_hash'] for q in meta]
    # All compression and numerical checks are charged at preparation.
    identity=c.sha(payload)
    modes=list(codes.MODES)
    sizes=codes.sizes()
    save(out/'input.json',dict(base=base,source=meta,decoder_bytes=sizes,modes=modes,volume=VOLUME,
                   sha=identity,bytes=len(payload),fetch_s=first-start,prepare_s=time.perf_counter()-first,
                   rss=tr.rss(),numpy=np.__version__,torch=str(torch.__version__),machine=sys.platform))
    standby=[payload]
    del payload
    gc.collect()
    roots={}
    expected={}
    for mode in modes:
        old=0;keys=base
        for j,new in enumerate(PATHS[0]+PATHS[1]):
            require(time.perf_counter()-start<21240 and tr.rss()<5*1024**3,'budget')
            print('move',mode,old,new,'age',round(time.perf_counter()-start),flush=True)
            try:
                if old:
                    require(not standby,'adapter retained')
                    keys,standby,a=tr.change(sites,mode,old,new,keys,base,sig,external=False)
                else:
                    keys,standby,a=tr.change(sites,mode,old,new,keys,base,sig,standby,external=False)
            except ValueError as err:
                safe=tr.pin(sites)==keys
                save(out/f'{mode}-{j}-rejection.json',dict(mode=mode,index=j,old=old,new=new,
                     issue=str(err),unchanged=safe,elapsed_s=time.perf_counter()-start))
                require(safe,'write occurred')
                if str(err)!='capacity':raise
                # Reject on any placement failure. Restore via sole active representation.
                if old:
                    keys,standby,recovery=tr.change(sites,mode,old,0,keys,base,sig)
                    save(out/f'{mode}-recovery.json',recovery)
                require(keys==base and c.sha(standby[0])==identity,'recovery')
                break
            require(a['compressed']==identity and a['adapter']==sig,'changed library')
            require(roots.setdefault((mode,new),keys)==keys,'history dependent')
            observed=[p['ordinary'] for p in a['proof']]
            require(expected.setdefault(new,observed)==observed,'wrong reference')
            require((new and not standby) or
                    (not new and keys==base and c.sha(standby[0])==identity),'root')
            old_receipt=json.loads(Path(f'../native_library/measured/3-{j}.json').read_bytes())
            require(observed==[p['ordinary'] for p in old_receipt['proof']],'old target')
            if new==4:
                old6=json.loads(Path('../native_gauge/measured/projections.json').read_bytes())
                require(observed==[q['ordinary'] for q in old6],'different single release')
            save(out/f'{mode}-{j}.json',a)
            old=new
            print('checked',j,round(a['seconds'],2),a['rss'],flush=True)
    require(tr.pin(sites)==base and len(expected)==8,'last state')
    end=time.perf_counter()-start
    peak=tr.rss()
    require(end<=21600 and peak<5*2**30,'budget')
    save(out/'end.json',dict(base=base,elapsed_s=end,rss=peak,library_sha=identity))

if __name__=='__main__':
    a=argparse.ArgumentParser()
    a.add_argument('--public-factors',action='store_true',required=True)
    a.add_argument('--pipe',action='store_true')
    a.add_argument('--out',type=Path,required=True)
    main(a.parse_args())
