"""Charge the previous full short-interval workflow plus simulated extra work.
Starts from generated binary16 centers and spreads only within fixed runs."""
import sys,json,statistics,time,resource
import numpy as np
from ledger import Account
from screen import chosen,src,LO,LENGTH,require


def generated(rng,width,broad):
    # Normal-range synthetic starts. Do not include NaNs or infinities.
    m=rng.integers(256,3904,size=(64,width),dtype='<u2')
    y=(m*8).astype('<u2')
    if broad:
        y=LO[y]+(rng.random(y.shape)*LENGTH[y]).astype('<u2')
    y|=rng.integers(0,2,size=(64,width),dtype='<u2')<<15
    return y


def predict():
    r=chosen()
    prior=src.read('../phase_many/observed/inventory.json')
    estimate={}
    worst=0.
    rows=54
    for w in (2304,3072):
        for broad in (0,1):
            rng=np.random.default_rng(6323+2*w+broad)
            trial=Account(r)
            clocks=[]
            for j in range(rows):
                y=generated(rng,w,broad)
                t=time.monotonic()
                trial.add(y,47,375,j==0)
                clocks.append(time.monotonic()-t)
            a=trial.final()
            require(a['strips']==rows,'fixture')
            mid=statistics.median(clocks[-50:])
            extra=mid/(w*64)*src.VOLUME*15
            worst=max(worst,extra)
            estimate[f'{w}-{broad}']=dict(seconds=clocks,median=mid,old_run_plus_s=extra,
                                            card=a['intervals'],hash=a['sha'])
            print(w,broad,round(mid,5),round(extra,2),flush=True)
    elapsed=prior['elapsed_s']+worst
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
    require(rss<6*2**30,'memory')
    report=dict(samples=estimate,previous_s=prior['elapsed_s'],projected_s=elapsed,before=elapsed<7200,peak=rss)
    with open('generated.json','x') as f:json.dump(report,f,indent=1,sort_keys=True)
    print('Exposure allowed',report['before'],'projected seconds',round(elapsed,2))


if __name__=='__main__':predict()
