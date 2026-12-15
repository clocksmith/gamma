"""Offline recount from public fitting metadata and the raw spectrum and length records.
No autograd, PyTorch, model checkpoint, development outputs or reserve inputs required.
"""
from __future__ import annotations
import csv,gzip,hashlib,json,math,re,struct,sys
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROLES=HERE.parent/"call_gradients"
RUNS=("base","r4","r32")
SHAPES={"q_proj":[3072,2304],"k_proj":[1024,2304],"v_proj":[1024,2304],
        "o_proj":[2304,3072],"mlp.gate":[128,2304]}
RANKS=(1,2,4,8,16,32)
LIMIT=math.sqrt(512.)
VISITS=[j if j<18 else 6+(j-18)%12 if j<42 else j-24 for j in range(48)]
KINDS=dict(q=24,k=8)


def read(path):return json.loads(path.read_bytes())


def need(ok,msg):
    if not ok:raise ValueError(msg)


def close(x,y,tol=1.e-4):
    need(math.isfinite(x) and math.isfinite(y) and abs(x-y)<=tol*max(abs(x),abs(y),1.e-30),
         ("numeric",x,y))


def expected():
    data=HERE.parent/"slot_calls"
    a=read(data/"slot-layout.json")["cases"]["fit"]
    order=read(data/"schedule.json")["fit"]["0"]
    ix={z["case"]:z for z in a}
    need(len(ix)==len(a)==256 and len(order)==32 and
         sorted(ix)==sorted(i for b in order for i in b["keys"]),"training partition")
    for row in order:
        need(len(row["keys"])==8 and row["n"]==sum(ix[i]["length"] for i in row["keys"]),"length")
    pop=dict(nodes=sum(b["nodes"] for b in order),prompt=sum(q["prefix"] for q in a),
             predictions=sum(b["n"] for b in order))
    need(list(pop.values())==[8081,17311,3611],"population")
    return pop


def clip(pop,rows):
    need(len(rows)==96,"visit count")
    out={}
    for r in rows:
        step,kind=r["step"],r["kind"]
        need(type(step)==int and 0<=step<48 and r["layer"]==VISITS[step] and kind in KINDS,"schedule")
        key=step,kind
        width=KINDS[kind]
        need(r["heads"]==width and key not in out,"head count")
        out[key]={}
        for p,n in pop.items():
            g=r[p]
            hits,avg,top=g["hits"],g["mean"],g["maximum"]
            need(g["positions"]==n and len(hits)==len(avg)==len(top)==width,"width")
            for b,m,x in zip(hits,avg,top,strict=True):
                need(type(b)==int and 0<=b<=n and math.isfinite(x) and 0<=m<=x+1.e-7,"cap range")
                need((x<=LIMIT+1.e-5 if b==0 else x>=LIMIT-1.e-5) and
                     m+1.e-5>=LIMIT*b/n and m<=((n-b)*LIMIT+b*x)/n+1.e-5,"cap feasibility")
            out[key][p]=dict(count=sum(hits),n=n*width,rate=sum(hits)/(n*width),
                             mean=math.fsum(avg)/width,maximum=max(top))
            if p!="nodes":
                need(all(x<=y for x,y in zip(top,r["nodes"]["maximum"],strict=True)),"subpopulation")
    return out


def fraction(values,norm):
    need(all(math.isfinite(s) and s>=0 for s in values) and
         all(a>=b for a,b in zip(values,values[1:])),"sorted nonnegative spectrum")
    s2=[s*s for s in values]
    total=math.fsum(s2)
    close(math.sqrt(total),norm)
    if total==0:
        return dict(d90=None,d99=None,captured={str(r):None for r in RANKS})
    def rank(q):
        x=0.
        for j,w in enumerate(s2,1):
            x+=w
            if x>=q*total:return j
        raise ValueError("unreachable rank")
    return dict(d90=rank(.90),d99=rank(.99),captured={str(r):math.fsum(s2[:r])/total for r in RANKS})


def matrix(r,layer,site,values,roles,start):
    shape=SHAPES[site]
    need((r["layer"],r["site"],r["shape"])==(layer,site,shape) and
         r["components"]==min(shape)==len(values) and re.fullmatch(r"[a-f0-9]{64}",r["gradient_sha"]),"gradient")
    close(math.hypot(*values),r["sv_norm"],1.e-9)
    result=fraction(values,r["norm"])
    if site=="o_proj" and str(layer) in roles:
        ref=roles[str(layer)]["energy"]["whole"]
        need(r["gradient_sha"]==ref["sha"],"different role gradient")
        close(r["norm"]**2,ref["norm_sq"],1.e-7)
        for a,b in zip(values[:32],ref["singular"],strict=True):
            # SVD without vectors can use a different eigensolver path.
            need(abs(a-b)<=1.e-4*values[0],"singular mismatch")
        for k,x in result["captured"].items():
            need(abs(x-ref["captured"][k])<1.e-4,"role fraction mismatch")
            if start:need(abs(x-start[str(layer)]["captured"][k])<1.e-4,"initial mismatch")
    return dict(layer=layer,site=site,norm=r["norm"],**result)


def one(label,pop,initial):
    obj=read(HERE/(label+".json"))
    need(obj["batches"]==32 and obj["state"]==label and len(obj["matrices"])==120 and
         obj["seconds"]>0,"gradient record")
    gz=HERE/(label+".csv.gz")
    need(hashlib.sha256(gz.read_bytes()).hexdigest()==obj["sha"],"spectrum payload")
    roles=read(ROLES/(label+".json"))["spectra"]
    need(set(roles)=={"11","17","23"},"sites")
    index=iter(obj["matrices"])
    results=[]
    with gzip.open(gz,"rt",encoding="ascii",newline="") as f:
        records=csv.reader(f)
        need(next(records)==["state","layer","site","index","singular_value"],"header")
        for i in range(24):
            for site,shape in SHAPES.items():
                values=[]
                for k in range(1,1+min(shape)):
                    row=next(records)
                    need(len(row)==5 and row[:4]==[label,str(i),site,str(k)],"spectrum order")
                    values.append(struct.unpack("<f",struct.pack("<f",float(row[-1])))[0])
                results.append(matrix(next(index),i,site,values,roles,initial if label=="base" else {}))
        need(next(records,None) is None and next(index,None) is None,"extra rows")
    inspected=clip(pop,obj["visits"])
    totals={}
    for p in pop:
        totals[p]={}
        for q,w in KINDS.items():
            entries=[inspected[j,q][p] for j in range(48)]
            n=sum(x["n"] for x in entries)
            hits=sum(x["count"] for x in entries)
            need(n==pop[p]*w*48,"cap denominator")
            totals[p][q]=dict(hits=hits,n=n,rate=hits/n,
                              mean=math.fsum(x["mean"] for x in entries)/48,
                              maximum=max(x["maximum"] for x in entries))
    return dict(caps=totals,matrices=results)


def judge(root):
    pop=expected()
    whole=read(root/"opening.json")["whole"]
    need(whole==read(root/"closing.json")["full"] and re.fullmatch("[a-f0-9]{64}",whole),"checkpoint")
    ev=[json.loads(line) for line in (ROLES/"trace.jsonl").read_text().splitlines()]
    need(ev[-1]["event"]=="closed" and ev[-1]["whole"]==whole,"restoration")
    need([(z["arm"],z["layer"]) for z in ev if z["event"]=="spectrum"]==
         [(label,i) for label in RUNS for i in range(24)],"SVD traversal")
    need([(z["arm"],z["step"]) for z in ev if z["event"]=="attribution"]==
         [(label,i) for label in RUNS for i in range(32)],"gradient traversal")
    states={k:one(k,pop,read(root/"initial.json")["energy"]) for k in RUNS}
    return dict(populations=pop,checkpoint=whole,matrices=360,
                singular_values=len(RUNS)*24*sum(map(min,SHAPES.values())),states=states)


if __name__=="__main__":print(json.dumps(judge(Path(sys.argv[1])),allow_nan=False,sort_keys=True,indent=1))
