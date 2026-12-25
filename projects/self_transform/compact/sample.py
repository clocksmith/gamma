"""A few experts, still packed: python3 sample.py CHECKPOINT_FOLDER > ROWS.npz (only reads)."""
import json,os,sys,io,re
import numpy as np
root=sys.argv[1]
m=json.load(open(root+"/manifest.json")); T=m["tensors"]; Sh=m["shards"]
def rd(name,start,n):
    x=T[name]; out=b""; pos=0
    for sp in x.get("spans") or [x]:
        size=sp["size"]; a=max(start,pos); b=min(start+n,pos+size)
        if a<b:
            sh=Sh[sp.get("shardIndex",sp.get("shard"))]
            with open(root+"/"+sh["filename"],"rb") as f:
                f.seek(sp["offset"]+a-pos); out+=f.read(b-a)
        pos+=size
    assert len(out)==n; return np.frombuffer(out,np.uint8)
res={}
for l in (0,6,17,19,20,23):
    for part,cols in (("gate_up_proj",2304),("down_proj",1152)):
        p=f"model.layers.{l}.mlp.experts.{part}"; four=l<20
        rb=cols//2 if four else cols; sb=cols//16 if four else cols//32
        for e in (0,37,101):
            res[f"{l}.{part}.{e}.w"]=rd(p,e*2304*rb,2304*rb).reshape(2304,rb)
            res[f"{l}.{part}.{e}.s"]=rd(p+"_scale",e*2304*sb,2304*sb).reshape(2304,sb)
        if four:
            res[f"{l}.{part}.amax"]=rd(p+"_amax",0,512).view(np.float32)
            res[f"{l}.{part}.den"]=rd(p+"_outer_scale_denominator",0,4).view(np.float32)
b=io.BytesIO(); np.savez(b,**res); sys.stdout.buffer.write(b.getvalue())
