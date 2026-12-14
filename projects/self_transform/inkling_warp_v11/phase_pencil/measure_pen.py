"""Acquire the nine fixed files in memory and retain only scores and proofs."""
import argparse,json,math,resource,sys,time
from pathlib import Path
from itertools import combinations
import numpy as np
import scipy
import torch as t
from complex_map import sha
import fit_real as source
from fit_real import read,write
from planes import trial,check

SITES=(11,17,23)
OUT=Path('results')
now=time.perf_counter


def peak():return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)


def guard(start):
    check(time.perf_counter()-start<3600 and peak()<6*2**30,'resource limit')


def anchors(s,j):
    file=read(source.SOURCE/'spectra'/f'{j:02d}.json')
    key=f'model.layers.{s}.'+source.MOD
    old=read(Path('../phase_path/measured')/str(s)/f'{j:02d}.json')
    return old,np.asarray(file['singular'][key])


def normalize(s,data):
    j,release,files,store=data
    a,b=store[s]
    old,ref=anchors(s,j)
    check(sha(a,b)==old['factor_sha'] and files['model']['sha256']==old['public'] and
          release['commit']==old['commit'] and release['repo']==old['repo'],'prior identity')
    alpha=release['alpha']/release['rank']
    norm=np.linalg.norm(ref)
    c=b.double().numpy()*alpha
    d=a.double().numpy()
    singular=np.linalg.svd(np.linalg.qr(c,mode='r')@np.linalg.qr(d.T,mode='r').T,compute_uv=False)
    diff=float(np.max(np.abs(singular-ref))/norm)
    check(diff<1.e-8 and norm>0 and math.isclose(norm**2,old['ss'],rel_tol=1.e-9),'old spectrum')
    return (c/norm,d),dict(site=s,index=j,norm=norm,gap=diff,public=old['public'],factor=old['factor_sha'])


def main():
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.use_deterministic_algorithms(True)
    start=now()
    OUT.mkdir()
    source.PINS.clear()
    source.PINS.update({s:None for s in SITES})
    data=source.acquire()
    checked=now()
    for site in SITES:
        factors={}
        acquisition=[]
        for item in data:
            f,r=normalize(site,item)
            acquisition.append(r)
            factors[r['index']]=f
        check(sorted(factors)==list(range(1,10)),'roster')
        grade=[]
        for a,b in combinations(range(1,10),2):
            guard(start)
            g=trial(factors[a],factors[b])
            grade.append(dict(a=a,b=b,**g))
            print(site,a,b,'elapsed',round(now()-start,2),'peak',peak(),flush=True)
        write(OUT/f'{site}.json',dict(site=site,checks=acquisition,rows=grade))
    guard(start)
    write(OUT/'summary.json',dict(seconds=now()-start,acquisition_s=checked-start,peak=peak(),
          numpy=np.__version__,scipy=scipy.__version__,torch=str(t.__version__),python=sys.version))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('--public-factors',action='store_true',required=True)
    p.parse_args()
    main()
