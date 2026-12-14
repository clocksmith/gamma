"""Register the full menu. In timed mode, replay both orders plus a separate full-source audit."""
import gc,json,os,hashlib,platform,sys,resource
from owner import np,live,check,read,expected,native,tick,Owner,flat,WORDS,HERE


def one(owner,sequence,audit,label):
    check(owner.state=='','source')
    # Reject an unregistered state with no write before the clock starts.
    try:owner.move('VV',audit)
    except ValueError:pass
    else:raise RuntimeError('accepted unknown menu entry')
    check(owner.state=='' and flat(owner.x)==owner.anchors[''],'refusal changed weight')
    gc.collect()
    records=[]
    start=tick()
    for t in sequence:
        old=owner.state
        tx=tick()
        read_ns=owner.move(t,audit)
        ns=tick()-tx
        records.append(dict(source=old,destination=t,ns=ns,read_ns=read_ns,
            hashes=owner.root.tobytes().hex()))
    elapsed=tick()-start
    check(owner.state=='' and flat(owner.x)==owner.anchors[''],'flat return')
    return dict(index=owner.mode,label=label,checks=audit,elapsed_ns=elapsed,records=records)


def run(timed):
    api=native()
    n=api.team()
    check((n==6 and api.width_fast()==512) if timed else n==1,'CPU')
    start=tick()
    f,digests=live.packets()
    anchors=expected()
    path=read(HERE/'../narrow_merge/schedule.json')
    x=np.empty(WORDS,'<u2')
    allocation=x.ctypes.data
    ready=tick()
    check(sys.stdin.buffer.readinto(x)==x.nbytes and not sys.stdin.buffer.read(1),'load')
    after=tick()
    check(flat(x)==anchors[0]['']==anchors[1][''],'source')
    modes=[0,1]
    reg=[]
    # Registered mode need not keep any lookup table of numeric exceptions.
    # Keep only digest commitments and the active cursor. The two independent
    # comparisons time-share one live buffer after a verified return to base.
    owners=[]
    for m in modes:
        first=tick()
        owner=Owner(api,x,f,m,anchors[m])
        reg.append(dict(index=m,states=owner.registry,ns=owner.ns,root_ns=owner.root_ns,
                        create_ns=tick()-first))
        check(owner.x.ctypes.data==allocation and owner.state=='','ownership')
        owners.append(owner)
        print('registration',m,owner.ns/1.e9,file=sys.stderr,flush=True)
    logs=[]
    if timed:
        for j,order in enumerate(((0,1),(1,0),(0,1))):
            for idx in order:
                # Before giving control to the next owner verify that the
                # only mutable model object is again its approved root.
                owner=owners[idx]
                check(flat(x)==anchors[idx][''] and allocation==owner.x.ctypes.data and
                      owner._hash()==owner.states[''],'ownership transfer')
                raw=one(owner,path,j==2,('forward','reverse','audited')[j])
                logs.append(raw)
                print(idx,raw['label'],raw['elapsed_ns']/1.e9,file=sys.stderr,flush=True)
    else:
        for owner in owners:
            logs.append(one(owner,['H','HC','HCV','CV','CD','HCVD','D',''],True,'smoke'))
    for owner in owners:owner.close()
    end=tick()
    return dict(threads=n,bits=api.width_fast(),menu=reg,runs=logs,roots=flat(x),packets=digests,
                host=platform.machine(),platform=platform.system(),weights=x.nbytes,preparation=ready-start,
                transfer=after-ready,total=end-start,active_factors=f.nbytes,stream_bank=api.slices_bytes(),
                hot=api.fast_bytes(),proof=api.reference_bytes(),leaf_bytes=owner.leaves.nbytes,
                root_bytes=owner.root.nbytes,shared=True,library=os.stat(os.environ['LIB_FAST']).st_size,
                rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

if __name__=='__main__':
    check(sys.argv[1:] in (['--smoke'],['--time']),'mode')
    print(json.dumps(run(sys.argv[1]=='--time'),sort_keys=True,indent=1,allow_nan=False))
