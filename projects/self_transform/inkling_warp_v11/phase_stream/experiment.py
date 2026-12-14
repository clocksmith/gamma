"""Prospective physical measurements on four published numerical releases.
Only the decoder fixed in the generated trial is ever committed.
"""
import gc,sys,hashlib
from pathlib import Path
import numpy as np
import sources as src
import reader,writer,deploy
from coords import tiles,require,digest,ordered
from deploy import now,rss,signatures,flatten,original,outside,save,within

STATES=(1,3,7,15,14,12,8,10,11,9,13,5,4,6,2,0)
deploy.LIMIT=4*3600


def controls():
    decision=src.read('../phase_channel/decision.json')
    require(decision['meets_modelled_movement_limit'] and not decision['requires_speed'],'eligibility')
    h,k=decision['winner']
    rules={name:bytes([j,int(h)])+bytes.fromhex(decision['rows'][h][name]['parameters'])
        for j,name in enumerate(writer.NAMES)}
    require(k in ('phase','coupled') and all(reader.Reader(v) for v in rules.values()),'selected')
    return k,rules


def reserve(sites,arr,old,new,rank,length,base):
    ends=[0]
    lengths=[]
    for i,site in enumerate(sites):
        check=hashlib.sha256()
        for sl in tiles(len(site)):
            q=original(site[sl],arr,i,sl,old,rank[len(ends)-1])
            check.update(q)
            d=src.delta(arr,i,sl,site.shape[1],new)
            y,_,r=ordered(q,d)
            n=len(writer.locations(y))-writer.HEADER
            residual=n//8-len(r)
            require(residual>=0,'strip headroom')
            lengths.append((n,len(r)))
            ends.append(ends[-1]+residual)
        require(check.hexdigest()==base[i],'wrong starting bytes')
    require(0<length<=ends[-1],'insufficient library capacity')
    pos=[x*length//ends[-1] for x in ends]
    layout=[]
    for start,stop,(n,b) in zip(pos[:-1],pos[1:],lengths,strict=True):
        meta=writer.legs(n,b+(stop-start))
        layout.append([n,b,stop-start,len(meta),int(np.square(meta[:,1].astype('i8')).sum())])
    require(pos[-1]==length,'assignment')
    return pos,ends[-1]-length,layout


def empty():
    return dict(header=0,body=0,squared=0.,error=0.,peak=0.,max_step=0,path_s=0.,
                sample_s=0.,uniform=0)


def run(sites,arr,old,new,ranks,base,params,kind,packet,order,commit=None):
    result=[]
    ordinary=[]
    traces=[]
    pos=0
    key=digest(packet)
    audit=commit is None
    rules=params if audit else {kind:params[kind]}
    witnesses={k:reader.Reader(rule) for k,rule in rules.items()} if new and audit else {}
    for i,site in enumerate(sites):
        a,b,c=[hashlib.sha256() for _ in range(3)]
        info=dict(size=site.size,one=0,two=0,origin=0,bits=0,data=0,loss=0.,arms={k:empty() for k in rules})
        for t,sl in enumerate(tiles(len(site))):
            q=original(site[sl],arr,i,sl,old,ranks[pos])
            a.update(q)
            if new:
                d=src.delta(arr,i,sl,site.shape[1],new)
                y,n,r=ordered(q,d)
                p=order[pos]
                qty=order[pos+1]-p
                x=writer.strip(y,q,i,t,new,packet,key,p,qty,n,r)
                if audit:
                    h,j=writer.endpoints(x)
                    info['one']+=h
                    info['two']+=j
                    info['data']+=qty
                    info['origin']+=len(r)
                    info['bits']+=n
                    target=q.view('<f2').astype('<f8')+d
                    require(np.array_equal(target.astype('<f2').view('<u2'),y),'ordinary arithmetic')
                    info['loss']+=float(np.square(target-y.view('<f2').astype('<f8')).sum())
                z=None
                for k,rule in rules.items():
                    out,row=writer.write(x,rule,audit)
                    if k==kind:z=out
                    if audit:
                        writer.check_words(x,out,target,row)
                        f,e=witnesses[k].extract(out,i,t)
                        require(f==packet[p:p+qty] and e==reader.INDEX.pack(n,digest(q))+r,'emitted data')
                        total=info['arms'][k]
                        for attr,val in row.items():
                            if attr in ('peak','max_step'):total[attr]=max(total[attr],val)
                            else:total[attr]+=val
                require(z is not None,'arm missing')
            else:
                y=z=q
            b.update(y)
            c.update(z)
            if not audit:site[sl]=z
            pos+=1
        require(a.hexdigest()==base[i],'source array')
        result.append(c.hexdigest())
        ordinary.append(b.hexdigest())
        if audit and new:traces.append(info)
        if not audit:
            require(commit[i]==result[-1] and digest(site).hex()==commit[i],'stability')
    require(len(ranks)==pos,'partition')
    for k,w in witnesses.items():
        require(w.key==(rules[k][0],new,len(packet),key) and w.records==pos and
                w.position==len(packet),'fully decoded')
    if not new:require(result==base,'base restoration')
    return result,ordinary,traces


def move(sites,base,active,old,new,rules,kind,identity,export,start):
    t=now()
    require((not old)==bool(export) and 0<=old<16 and 0<=new<16 and old!=new,'state')
    require(signatures(sites)==active,'active digest')
    peak=0
    if old:
        frame,ranks,peak=outside(sites,active,rules[kind][0],old,identity)
    else:
        frame=export.pop()
        ranks=[None]*src.COUNT
    t1=now()
    require(digest(frame).hex()==identity and not export,'stream identity')
    arrays,hashes=src.decode(frame)
    index=sum(len(r[2])+reader.INDEX.size for r in ranks if r is not None)
    t2=now()
    within(start,peak)
    pos,spare,layout=(reserve(sites,arrays,old,new,ranks,len(frame),base) if new else (None,0,[]))
    t3=now()
    result,ordinary,details=run(sites,arrays,old,new,ranks,base,rules,kind,frame,pos)
    if new:
        fixed=src.read('../phase_many/observed/s%02d.json'%new)['ordinary']
        require(ordinary==fixed,'common merge')
    require(signatures(sites)==active and digest(frame).hex()==identity,'preflight integrity')
    within(start,peak)
    t4=now()
    run(sites,arrays,old,new,ranks,base,rules,kind,frame,pos,commit=result)
    require(result==signatures(sites),'final digest')
    if not new:export.append(frame)
    t5=now()
    within(start,peak)
    rec=dict(old=old,new=new,read_s=t1-t,unpack_s=t2-t1,plan_s=t3-t2,preflight_s=t4-t3,
             commit_s=t5-t4,total_s=t5-t,child=peak,parent=rss(),rank_buffer=index,
             available=spare,layout=layout,frame=identity,adapters=hashes,
             ordinary=ordinary,installed=result,details=details)
    return result,rec


def main(pipe):
    import torch
    torch.set_num_threads(1)
    torch.set_grad_enabled(False)
    deploy.verify_cast()
    kind,params=controls()
    require(Path('decoder.bin').read_bytes()==params[kind] and
            tuple(src.fourth.SHAPES.values())==reader.SHAPES,'decoder or shapes')
    require(src.read('projected.json')['pass_time'],'prior timing')
    start=now()
    deploy.OUT.mkdir()
    sites=src.load(pipe)
    base=signatures(sites)
    t=now()
    export=[src.stream()]
    identity=digest(export[0]).hex()
    length=len(export[0])
    u=now()
    inv=src.read('../phase_many/observed/inventory.json')
    require(identity==inv['sha'] and length==inv['length'] and base==inv['initial'],'bank')
    within(start)
    active=base
    old=0
    for j,new in enumerate(STATES):
        active,rec=move(sites,base,active,old,new,params,kind,identity,export,start)
        require(len(export)==int(not new),'only at base')
        save('%02d.json'%j,rec)
        old=new
        print(j,new,flatten(active)[:12],{k:sum(r['arms'][k]['body']+r['arms'][k]['header']
              for r in rec['details']) for k in params},'time',round(rec['total_s'],2),
              'elapsed',round(now()-start,1),'RSS',rss(),flush=True)
        del rec
        gc.collect()
    require(active==base and digest(export[0]).hex()==identity,'exit')
    within(start)
    save('conclusion.json',dict(initial=base,length=length,sha=identity,
        library_s=u-t,acquire_s=t-start,total_s=now()-start,rss=rss(),python=sys.version,
        torch=str(torch.__version__),numpy=np.__version__,platform=sys.platform,
        method=kind,decoder=digest(params[kind]).hex()))


if __name__=='__main__':
    require(sys.argv[1:] in ([],['--pipe']),'expected --pipe or local MODEL')
    main(bool(sys.argv[1:]))
