"""Rebuild generated controls without kernel timing claims."""
import sys,json
from pathlib import Path
import statistics
from program12 import require


def validate(d):
    require(d['task']=='generated' and d['matrix_bytes']==28311552,'geometry')
    require(list(d['packet_bytes'].values())==[10036]*3,'packet')
    require(set(d['states'])=={'','B','BC','ABC','AB','BA'} and len(set(d['states'].values()))==6,'permutation')
    records=d['log']
    goals=('B','','BC','','ABC','BC','B','','AB','BA','AB','B','')
    prev=''
    for r,goal in zip(records,goals,strict=True):
        require(r['goal']==goal and r['states']==d['states'][goal],'state')
        common=0
        while common<min(len(prev),len(goal)) and prev[common]==goal[common]:common+=1
        require(r['steps']==len(goal)+len(prev)-2*common,'composition')
        require(r['source_count']==len(prev) and r['count']==len(goal),'stack')
        require(r['packet_bytes']==10036*len(goal),'source dependence')
        a,b,skip,moved=r['counts']['17']
        require(a==b==0 and 0<skip<4000*r['steps'] and 7000000<moved<7077888,'coverage')
        times=[r[n+'_ns'] for n in ('decode','pre','write','hash_in','hash_out')]
        require(min(times)>=0 and sum(times)==r['total_ns'],'timing')
        prev=goal
    results=[r for r in records if r['steps']==1]
    return {k:statistics.median(r[k+'_ns'] for r in results)/1e6
            for k in ('pre','write','hash_in','hash_out','total')}


if __name__=='__main__':
    d=json.loads(Path(sys.argv[1]).read_bytes())
    medians=validate(d)
    print('Generated transition medians (ms)',medians)
    if len(sys.argv)>2:
        repeat=json.loads(Path(sys.argv[2]).read_bytes())
        validate(repeat)
        require(d['states']==repeat['states'],'different bytes')
        for a,b in zip(d['log'],repeat['log'],strict=True):
            require(a['counts']==b['counts'],'different counts')
        print('Identical words and coverage on replay.')
