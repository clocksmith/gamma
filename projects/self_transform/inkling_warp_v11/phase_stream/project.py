"""Resource projection at the chosen decoder width. Only generated weights.
Do not read release data. Compare the precommitted four-hour ceiling."""
from pathlib import Path
import statistics,sys,json
import numpy as np
import experiment as e
import coords
from test_stream import sample,rare
from unittest.mock import patch

def project():
    method,bank=e.controls()
    inv=e.src.read('../phase_fleet/verdict.json')
    require=e.require
    require(inv['pass_paths'],'other deployment')
    core=inv['systems']['joint']['timings']
    # Full cold machine cycles are too small to estimate accurately from
    # fixture tensors. Charge the measured totals for old non-placement
    # work across all twenty states, with four extra transitions included.
    cost=sum(core[k]['total'] for k in ('read_s','plan_s','unpack_s'))
    end=e.src.read('../phase_fleet/archive/conclusion.json')
    cost+=end['acquire_s']+end['library_s']
    # Account for product separately below. The timing here includes computing
    # origin, reading the generated product, hashing, the unrounded target, five roundtrip audits,
    # all uniform costs, and rewriting one deployment. Use the slower median
    # of the two width regimes at fixed byte rate.
    results=[]
    for width in (1024,3072):
        tensor=[sample(197,64,width)]
        start=e.signatures(tensor)
        signature=[]
        timings=[]
        shared=Vector(width)
        for step in range(6):
            current=[tensor[0].copy()]
            rng=e.hashlib.shake_256(b'numerical-fixture-'+bytes([step])).digest(
                            int(current[0].size*71500900/644087808))
            with patch.object(e.src,'delta',shared):
                plan,spare,index=e.reserve(current,None,0,1,[None],len(rng),start)
                t=e.now()
                deployed,_,stats=e.run(current,None,0,1,[None],start,bank,method,rng,plan)
                e.run(current,None,0,1,[None],start,bank,method,rng,plan,commit=deployed)
                timings.append((e.now()-t)*15*644087808/current[0].size)
                signature.append(deployed[0])
        results.append(dict(width=width,projected=timings[1:],warmup=timings[0],signatures=signature))
    extra=sum(core[k]["total"] for k in ("preflight_s","commit_s"))
    estimate=cost+extra+max(statistics.median(x['projected']) for x in results)
    return dict(method=method,setup_and_reads_s=cost,previous_two_full_passes=extra,estimates=results,
                projected_s=estimate,pass_time=estimate<14400)

class Vector:
    def __init__(self,width):
        self.x=rare(1,0,slice(0,64),width)
    def __call__(self,arr,i,sl,w,m):
        return self.x.copy()

if __name__=='__main__':
    print(json.dumps(project(),indent=2))
