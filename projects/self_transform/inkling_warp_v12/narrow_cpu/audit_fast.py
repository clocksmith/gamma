"""Independent recount of the menus, ordered transitions, clocks and reserved bytes."""
from __future__ import annotations
import hashlib,json,math,statistics,sys
from pathlib import Path

def require(ok,text):
    if not ok:raise ValueError(text)

def read(p):return json.loads(Path(p).read_bytes())

def stat(times):
    v=sorted(t/1.e6 for t in times)
    return dict(n=len(v),median=statistics.median(v),p99=v[math.ceil(.99*len(v))-1],min=min(v),
                maximum=max(v),under5=sum(t<5 for t in v),under20=sum(t<20 for t in v))

def audit(d,cpu=False):
    data=read('../narrow_merge/direct.json')
    sites=('11','17','23')
    path=read('../narrow_merge/schedule.json')
    reference=read('arm.json') if cpu else None
    require(d['weights']==42467328 and d['active_factors']==1032192 and d['shared'],'allocation')
    require((d['bits'],d['threads'])==((512,6) if cpu else (0,1)),'hardware')
    require(d['roots']==[data['roots'][i] for i in sites],'root')
    require(d['packets']==[t.split('|')[3].strip() for t in Path('../float_merge/PLAN.md').read_text().splitlines() if '.bin |' in t],'factors')
    require(d['stream_bank']==6*4104 and d['leaf_bytes']==6912 and d['root_bytes']==128,'checks')
    require(len(d['menu'])==2 and len(set(path))==16,'coverage')
    storage=[]
    deadline=True
    for m,r in enumerate(d['menu']):
        require(r['index']==m and set(r['states'])==set(path),'states')
        worst=needed=0
        for name,z in r['states'].items():
            require(len(z['sizes'])==6 and all(0<=n<=32768 for n in z['sizes']),'capacity')
            require(len(bytes.fromhex(z['hash']))==128 and (int(z['hash'][-64:],16)!=0)==bool(m),'digests')
            expected=[data['sites'][i][name]['fp16']['ordinary' if m else 'encoded'] for i in sites] if name else d['roots']
            require(expected==z['flat'],'reference')
            if name:
                relevant=[data['sites'][i][name]['fp16'] for i in sites]
                require(len(z['margin'])==6 and min(z['margin'])==min(k['min_margin'] for k in relevant),'bounds')
                require(sum(z['sizes'])==m*sum(k['idx_bits'] for k in relevant),'state bytes')
            else:require(not sum(z['sizes']),'stream at root')
            if cpu:
                published=reference['menu'][m]['states'][name]
                require(all(z[k]==published[k] for k in ('flat','hash','sizes')),'off-host replay')
            worst=max(worst,max(z['sizes']))
            needed=max(needed,sum((q+7)//8 for q in z['sizes']))
        require(len(set(v['hash'] for v in r['states'].values()))==16,'colliding digests')
        require(r['create_ns']>=r['ns']>=sum(t.get('proof_ns',0)+t.get('rehearsal_ns',0) for t in r['states'].values()),'registration')
        storage.append(dict(index=m,actual=2*m*d['stream_bank'],per_bank_peak=needed+48*m,
            two_fixed_capacity_min=2*6*((worst+7)//8+8*m),startup_s=r['create_ns']*1.e-9,
            proof_s=sum(x.get('proof_ns',0) for x in r['states'].values())*1.e-9))
    require(d['total']>=sum(x['create_ns'] for x in d['menu'])+sum(u['elapsed_ns'] for u in d['runs']),'overall clock')
    require([z['index'] for z in d['runs']]==([0,1,1,0,0,1] if cpu else [0,1]),'counterbalancing')
    results=[]
    for k,row in enumerate(d['runs']):
        idx=row['index']
        tag=('forward','reverse','audited')[k//2] if cpu else 'smoke'
        require(row['label']==tag and row['checks']==(tag in ['smoke','audited']),'regime')
        days=path if cpu else ['H','HC','HCV','CV','CD','HCVD','D','']
        reg=d['menu'][idx]['states']
        stamps=row['records']
        require(len(stamps)==len(days) and row['elapsed_ns']>=sum(r['ns'] for r in stamps),'durations')
        peeled=0
        for j,z in enumerate(stamps):
            require(z['destination']==days[j] and z['source']==days[j-1],'path')
            require(z['hashes']==reg[days[j]]['hash'],'destination')
            require(0<=z['read_ns']<z['ns'],'source clock')
            peeled+=z['source']=='HCV' and z['destination']=='CV'
        require(peeled and stamps[-1]['destination']=='','peel')
        r=stat(t['ns'] for t in stamps)
        results.append(dict(index=idx,mode=tag,peel=peeled,all_ms=r,first_ms=stamps[0]['ns']/1e6,
            pull_ms=stat(t['ns'] for t in stamps if t['source']=='HCV' and t['destination']=='CV'),
            undo_ms=stat(t['ns'] for t in stamps if t['destination']==''),
            source_ms=stat(t['read_ns'] for t in stamps)))
        if cpu and idx==0 and not row['checks']:deadline&=r['under20']==len(path)
    return dict(registration=storage,measures=results,verified_changes=sum(u['all_ms']['n'] for u in results),
                same_digest=True,millisecond_gate=deadline if cpu else None,
                roots_bytes=16*4*32,hot_workspace=d['hot']*d['threads'],
                registration_workspace=d['proof']*d['threads'],peak_rss_bytes=d['rss']*(1024 if cpu else 1))

if __name__=='__main__':
    require(sys.argv[1:] in (['arm.json'],['amd.json']),'file')
    print(json.dumps(audit(read(sys.argv[1]),sys.argv[1]=='amd.json'),sort_keys=True,indent=1,allow_nan=False))
