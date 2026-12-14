"""Exact immutable factors, public numerical components only. No persisted output streams."""
from pathlib import Path
import json,numpy as np,sys,time,resource,subprocess,hashlib,os,gc,shutil
import codec as f
from codec import require


def rss(who=resource.RUSAGE_SELF):
    return resource.getrusage(who).ru_maxrss*(1 if sys.platform=='darwin' else 1024)


def sizes():
    path=Path('../native_library/measured/input.json')
    return json.loads(path.read_bytes())['source']


def raw(index):
    import torch
    from public_data import read_public,roster,sites
    torch.set_num_threads(1);torch.set_grad_enabled(False)
    inventory=roster(Path('../peft_check'))
    a=inventory[index-1]
    catalog={'model.layers.'+str(i)+'.'+k:dict(dtype='BF16',shape=list(s)) for (i,k),s in sites(inventory[5][1]).items()}
    x,proof=read_public(*a,catalog)
    meta=sizes()[f.BOOK.index(index)]
    require(proof['model']['sha256']==meta['digest'],'public body')
    data=bytearray()
    for k in sites(a[1]):
        for part in x[k]:
            q=part.contiguous().numpy().view('<u4')
            if index==6:
                require(not np.any(q&65535),'rounding')
                q=(q>>16).astype('<u2')
            data.extend(q.tobytes())
    require(f.digest(data).hex()==meta['factor_hash'] and len(data)==meta['source_bytes'],'numerical body')
    return bytes(data)


def histogram(p):
    def cost(x):
        v=np.bincount(x)
        mass=v[v>0].astype('f8')
        return float(-np.sum(mass*np.log2(mass/len(x)))/8)
    word=p[0]
    return dict(high_word=cost(word),sign=cost(word>>15),exponent=cost((word>>7)&255),
            fraction=cost(word&127),low_word=cost(p[1]) if len(p)>1 else 0.0)


def fields(v,parts,available):
    b=None;key=None;table=[]
    for kind in available:
        for scope in range(3):
            t=time.perf_counter()
            a=f.channel(v,parts,kind,scope)
            e=time.perf_counter()-t
            if b is None or len(a)<len(b):b=a;key=(kind,scope)
            table.append(dict(kind=kind,scope=scope,seconds=e,bytes=len(a),sha=f.digest(a).hex()))
    return key,b,table


def compare(data,index,parts,width,include_zstd=True,generic=True):
    best=None
    simple=[]
    if generic:
        for k in range(7 if include_zstd else 5):
            t=time.perf_counter()
            c=f.general(k,data,width)
            s=time.perf_counter()
            require(f.unpack_general(k,c,width,len(data))==data,'general inverse')
            t2=time.perf_counter()
            simple.append(dict(method=f.NAMES[k],bytes=len(c),sha=f.digest(c).hex(),prepare_s=s-t,return_s=t2-s))
            if best is None or len(c)<len(best[1]):best=k,c
    words=f.split(data,width)
    entropy=histogram(words)
    (kind,g),a,high=fields(words[0],parts,range(7))
    if width==4:
        (k,h),b,low=fields(words[1],parts,range(8,11))
    else:k,h,b,low=255,255,b'',[]
    payload=f.FIELD.pack(kind,g,k,h,len(a),len(b))+a+b
    t=time.perf_counter()
    require(f.unpack_body(payload,parts,width)==data,'field inverse')
    proof=dict(high=high,low=low,entropy=entropy,fields=dict(high=[kind,g],low=[k,h],bytes=len(payload),
        sha=f.digest(payload).hex(),decode_and_compare_s=time.perf_counter()-t),general=simple)
    if best is None or len(payload)<len(best[1]):best=7,payload
    return best,proof


def single(index,with_zstd):
    start=time.perf_counter()
    data=raw(index)
    begin=time.perf_counter()
    parts,width=f.dimensions(index)
    (k,b),proof=compare(data,index,parts,width,with_zstd)
    prior=sizes()[f.BOOK.index(index)]
    require([v['bytes'] for v in proof['general'][:5]]==[v['size'] for v in prior['stats']],'standard sizes')
    blob=f.frame(index,k,b,data)
    before=time.perf_counter()
    # Only the public schema, method implementation and the byte stream enter
    # this fresh process. No pointer to the encoder or adapter file is shared.
    got=subprocess.run([sys.executable,'-B','codec.py',str(index)],input=blob,stdout=subprocess.PIPE,
                          check=True,timeout=240).stdout
    end=time.perf_counter()
    require(got==data and f.digest(got).hex()==prior['factor_hash'],'recovery')
    return dict(index=index,parts=len(parts),words=int(parts.sum()),width=width,records=proof,
        input_sha=f.digest(data).hex(),output_sha=f.digest(got).hex(),selected=k,framed=len(blob),
        body_sha=f.digest(blob).hex(),read_s=begin-start,elapsed_s=end-start,selection_s=before-begin,
        verify_s=end-before,self_rss=rss(),child_rss=rss(resource.RUSAGE_CHILDREN))


def main(folder):
    folder.mkdir()
    start=time.perf_counter()
    zs=shutil.which('zstd') is not None
    config=dict(python=sys.version,os=sys.platform,numpy=np.__version__,
         zstd=subprocess.check_output(['zstd','--version']).decode().strip() if zs else None)
    def write(file,z):
        with (folder/file).open('x') as stream:
            json.dump(z,stream,sort_keys=True,indent=2,allow_nan=False)
            stream.write('\n')
    write('inputs.json',config)
    for i in f.BOOK:
        x=single(i,zs)
        write(f'{i}.json',x)
        print(i,f.NAMES[x['selected']],x['framed'],round(x['elapsed_s'],3),x['self_rss'],flush=True)
        require(x['self_rss']+x['child_rss']<3*1024**3 and time.perf_counter()-start<3600,'budget')
        gc.collect()
    write('end.json',dict(elapsed_s=time.perf_counter()-start,self_rss=rss(),
                            child_rss=rss(resource.RUSAGE_CHILDREN)))


if __name__=='__main__':
    require(len(sys.argv)==3 and sys.argv[1]=='--public-factors','explicit public reader option')
    main(Path(sys.argv[2]))
