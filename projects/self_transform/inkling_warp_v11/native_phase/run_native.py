"""Measure numerical edits on approved public factors. Never run third-party code."""
import argparse,sys,resource,gc,time,json,hashlib,gzip
from pathlib import Path
import numpy as np
import torch as t
from matrix import matrix
from fit_real import read,write,PINS,MOD,acquire
from complex_map import sha as torch_hash
from audit import audit
from native import sha,move,METHODS
from choices import need

HALF={17:'97a41bc4f38e33dcdfaee7315ff22a027e017d9809624f4b73f09f100be054c3',
      23:'51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8'}
FIT=Path('../duel/runs')
def base(s,pipe):
    raw=sys.stdin.buffer.read(14155776) if pipe else matrix(s)
    need(sha(raw)==PINS[s],'BF16 source')
    x=np.frombuffer(raw,'<u2').astype('<u4')<<16
    w=x.view('<f4').astype('<f2').view('<u2').reshape(2304,3072)
    need(sha(w)==HALF[s],'FP16 pin')
    return w

def freeze(a,b):
    ab=(np.ascontiguousarray(a,dtype='<f4'),np.ascontiguousarray(b,dtype='<f4'))
    for v in ab:v.flags.writeable=False
    return ab

def items(s,data):
    for group in ['solo-S2','solo-S4']:
        for arm in ['plain_lora','svd_lora']:
            folder=FIT/group
            payload=(folder/(arm+'.f32')).read_bytes()
            need(sha(payload)==read(folder/'locked.json')[arm] and len(payload)==172032,'training')
            v=np.frombuffer(payload,'<f4').reshape(2,-1)[int(s==23)]
            ab=freeze(v[12288:].reshape(2304,4),v[:12288].reshape(4,3072))
            yield dict(tag=group+'-'+arm,cohort='trained',pin=sha(payload),bytes=86016,rank=4),ab
    for j,row,files,store in data:
        a,b=store[s]
        gain=row['alpha']/row['rank']
        need(gain in (1.,2.),'factor scale')
        prev=read(Path('../radius/measured')/str(s)/f'{j:02d}.json')
        need(torch_hash(a,b)==prev['factor_sha'] and row['repo']==prev['repo'] and
             row['commit']==prev['commit'] and files['model']['sha256']==prev['source']['model']['sha256'],'reference')
        yield dict(tag=f'public-{j:02d}',cohort='public',pin=prev['factor_sha'],repo=row['repo'],
                   revision=row['commit'],bytes=a.nbytes+b.nbytes,rank=row['rank']),freeze(
                   (b.float()*gain).numpy(),a.float().numpy())

def one(w,s,meta,ab):
    tic=time.perf_counter()
    start=sha(w)
    need(start==HALF[s],'initial')
    f=sha(*ab)
    out=audit(w,ab)
    need(sha(w)==start,'audit changed the model')
    for k in METHODS:
        v=out['arms'][k]
        if 'rejected' in v:continue
        side,v['install']=move(w,ab,f,k,start,v['sha'])
        unused,v['undo']=move(w,ab,f,k,v['sha'],start,True,side)
        need(unused is None and sha(w)==start,'restoration')
        del side
    out.update(meta,site=s,raw=PINS[s],initial=start,source=f,decoded=sum(p.nbytes for p in ab),
               elapsed_s=time.perf_counter()-tic)
    return out

def main(a):
    t.set_num_threads(1)
    t.use_deterministic_algorithms(True)
    t.set_grad_enabled(False)
    need(sys.byteorder=='little','byte order')
    begin=time.perf_counter()
    a.out.mkdir()
    data=acquire()
    fetch=time.perf_counter()-begin
    for s in (17,23):
        w=base(s,a.pipe)
        for entry,ab in items(s,data):
            need(time.perf_counter()-begin<7050,'time limit')
            info=one(w,s,entry,ab)
            name=str(s)+'-'+entry['tag']
            certs=info.pop('certificates')
            raw=b''.join((json.dumps(v,sort_keys=True,separators=(',',':'))+'\n').encode('ascii') for v in certs)
            with (a.out/(name+'.jsonl.gz')).open('xb') as fp:fp.write(gzip.compress(raw,mtime=0))
            info.update(proof_sha=hashlib.sha256(raw).hexdigest(),multiple=len(certs))
            write(a.out/(name+'.json'),info)
            print(name,round(info['elapsed_s'],3),'rows',len(certs),'rejections',
                  [k for k,r in info['arms'].items() if 'rejected' in r],flush=True)
            del info
            gc.collect()
        del w
    write(a.out/'environment.json',dict(elapsed_s=time.perf_counter()-begin,acquisition_s=fetch,
       platform=sys.platform,torch=str(t.__version__),numpy=np.__version__,
       peak_rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss))

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    parser.add_argument('--pipe',action='store_true')
    parser.add_argument('--public-factors',action='store_true',required=True)
    main(parser.parse_args())
