"""Recompute test identity, order, products and return from the software run."""
import sys,json,math
from pathlib import Path


def require(ok,why):
    if not ok:raise ValueError(why)


def verify_events(raw,ref):
    r=iter(raw)
    def get(k):
        p=next(r)
        require(p['kind']==k,k)
        return p
    first=get('registration')
    a=first['record'].pop('seconds')
    require(a>=0 and first==ref,'registration')
    def record(k):return get(k)['record']
    note=record('ready')
    require('llvmpipe' in note['backend'].lower() or 'software' in note['backend'].lower() or
            'lavapipe' in note['backend'].lower(),'software backend')
    init=record('opened')
    roots=ref['record']['roots']
    names=ref['record']['names']
    original=ref['record']['flat']['']
    require(init['opening']==original and init['returnBytes']==100 and init['packetBytes']==3*4092,'bind')
    for rank in (1,4):
        q=get('loaded')
        require(q['name']=='r'+str(rank) and q['record']['bytes']==3*4*rank*(3072+2304),'factors')
    error=record('move')
    require(error['attempt']=='X' and error['code']==1 and error['after']==error['before']=='' and
            error['trees']==roots[''],'three-site atomicity')
    peak=0.
    by={}
    count=0
    costs=[]
    last=''
    for i,state in enumerate(('','A','AB','B','','B','BA','A','')):
        if i>0:
            step=record('move')
            idx=names[state]
            require(step['before']==last and step['after']==step['attempt']==state and step['current']==idx
                    and step['code']==0 and step['trees']==roots[idx],'switch')
            require(step['active']==4092*len(state) and step['total_ms']>0,'packet')
            costs.append(step['total_ms'])
            last=state
        for n in (1,7,64):
            for site in (11,17,23):
                for tags in ([[],['r1'],['r4'],['r1','r4']] if not i else [[]]):
                    p=get('product')
                    require((p['index'],p['state'],p['layers'],p['site'],p['rows'])==(i,state,tags,site,n),'product')
                    e=p['error']
                    require(math.isfinite(e) and 0<=e<.0001 and p['device_ms']>0,'accuracy')
                    name='+'.join(tags) if tags else 'matrix'
                    by[name]=max(e,by.get(name,0))
                    count+=1
                    peak=max(e,peak)
    end=get('finish')
    info=end['record']
    require(end['peak']==peak and count==end['count']==info['projections']==108,'extent')
    require(info['end']['closing']==original and not info['end']['unhandled'] and
            info['bound']==init and info['ready']==note and next(r,None) is None,'end')
    return dict(backend=note['backend'],max_relative=by,products=count,after=original,overflow=True,
                verified=len(costs),max_switch_software_ms=max(costs),time_s=info['elapsed_s'],
                active_bytes=3*4*3072*2304,auxiliary=init['resident'],workspace=note['workspace'])


if __name__=='__main__':
    q=[json.loads(s) for s in Path(sys.argv[1]).read_text().splitlines()]
    pins=json.loads(Path('shape-pins.json').read_bytes())
    print(json.dumps(verify_events(q,pins),indent=1,sort_keys=True))
