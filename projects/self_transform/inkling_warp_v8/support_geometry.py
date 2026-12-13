"""Post hoc support geometry. No prediction or program is changed."""
import base64, json
import numpy as np
from recount import records

fit_log=records("raw1.jsonl")
fit_labels={c["id"]:c["gold"] for c in json.load(open("cases.json")) if c["part"]=="fit"}
packets=[r for r in records("d1.jsonl") if r["type"]=="packet"]
out={}
for task in ("schema","policy","time","missing"):
    demos=[r for r in fit_log if r["type"]=="decision" and r["id"].startswith(task+"-")]
    x=np.array([np.frombuffer(base64.b64decode(r["key"]),dtype="<f4") for r in demos],dtype=float)
    y=np.array([1 if fit_labels[r["id"]]=="YES" else -1 for r in demos])
    assert x.shape==(8,3072) and not y.reshape(4,2).sum(1).any()
    c=(x*y[:,None]).reshape(4,2,-1).sum(1)
    d=(c/np.linalg.norm(c,axis=1)[:,None]).sum(0)
    mean=x.mean(0)
    d-=mean*((d@mean)/(mean@mean))
    n=np.linalg.norm(d.reshape(-1,2),axis=1)
    order=np.argsort(-n,kind="stable")
    for p in packets:
        if p["t"]==task:
            buf=base64.b64decode(p["packet"])
            cols=np.frombuffer(buf[48:488],dtype="<i2").reshape(-1,5)[:,0]
            assert np.array_equal(order[:44],cols)
    f=np.cumsum(n[order]**2)/np.sum(n**2)
    out[task]=dict(fraction_top44=round(float(f[43]),6),
                   pairs_for_90pct=int(np.searchsorted(f,.90)+1),
                   pairs_for_99pct=int(np.searchsorted(f,.99)+1))
print(json.dumps(out,indent=2))
