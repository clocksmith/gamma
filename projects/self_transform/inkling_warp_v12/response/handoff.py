"""Pack only three pre-provisioned BF16 matrices to a pipe. Never publish this stream."""
from __future__ import annotations
import hashlib,sys,json
from pathlib import Path


def need(b,x):
    if not b:raise ValueError(x)


def send(folder,out):
    base=Path(folder)
    blob=(base/'manifest.json').read_bytes()
    need(hashlib.sha256(blob).hexdigest()=="ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17","revision")
    m=json.loads(blob)
    for i in (11,17,23):
        col=m["tensors"]["model.layers.%s.self_attn.o_proj.linear.weight"%i]
        need(col["dtype"]=="BF16" and col["shape"]==[2304,3072],"shape")
        length=0
        for p in col.get("spans",[col]):
            j=p.get("shardIndex",p.get("shard"))
            with (base/m["shards"][j]["filename"]).open("rb") as stream:
                stream.seek(p["offset"])
                data=stream.read(p["size"])
                need(len(data)==p["size"],"size")
                length+=len(data)
                out.write(data)
                del data
        need(length==14155776,"total")


def receive(source,ref):
    import numpy as np
    m={}
    for k in (11,17,23):
        q=source.read(14155776)
        need(len(q)==14155776,"short")
        arr=np.frombuffer(q,"<u2").astype("<u4")
        arr<<=16
        del q
        dest=arr.view("<f4").reshape(2304,3072)
        need(hashlib.sha256(memoryview(dest).cast("B")).hexdigest()==ref["matrices"][str(k)]["word_sha"],"word hash")
        m[k]=dest
    need(not source.read(1),"oversize")
    return m


if __name__=="__main__":
    if len(sys.argv)==3 and sys.argv[1]=='--send' and not sys.stdout.isatty():
        send(sys.argv[2],sys.stdout.buffer)
    elif sys.argv[1:]==["--recheck"]:
        import domain_check,words12
        ref=json.loads(Path("domain.json").read_bytes())
        m=receive(sys.stdin.buffer,ref)
        domain_check.validate(m,ref)
        again=words12.inspect(m)
        need(json.loads(json.dumps(again))==ref,"energy change")
        print(json.dumps(dict(membership=True,energy=True,sites=list(m),start=again["sha"])))
    else:raise ValueError("specify --send MODEL or --recheck")
