"""No tensor libraries required to rescore the recorded projected errors."""
import hashlib,json,statistics,math,sys
from pathlib import Path
NONLINEAR=('cayley','harmonic','radial')
ALTERNATIVES=('half2','byte4','four8','two16','fit4','linear','fit16','field')
ALL=ALTERNATIVES+NONLINEAR
def check(ok,msg):
    if not ok:raise ValueError(msg)
def read(f):return json.loads(f.read_bytes())
def inspect(folder):
    site=int(folder.name)
    rows=[]
    pins=read(Path('../peft_check/pins.json'))
    for j in range(1,10):
        rec=read(folder/f'{j:02d}.json')
        ref=read(Path('../peft_live/spectra')/f'{j:02d}.json')
        ds=ref['singular'][f'model.layers.{site}.self_attn.o_proj.linear.weight']
        ss=math.fsum(d*d for d in ds)
        check((rec['site'],rec['index'],rec['repo'],rec['commit'])==(site,j,ref['repo'],ref['commit']),'identity')
        check(rec['source']['model']['sha256']==ref['file_sha']==pins[j-1]['files']['adapter_model.safetensors']['sha256'],'file')
        check(math.isclose(ss,rec['ss'],rel_tol=1e-8,abs_tol=1e-18),'norm')
        check(math.isclose(rec['best_rank8'],math.sqrt(math.fsum(d*d for d in ds[8:])/ss),rel_tol=1e-7),'rank bound')
        arms=rec['arms']
        check(set(arms)==set(ALL),'arm coverage')
        for name,a in arms.items():
            check(a['packet_bytes']==21760 and a['undo']['sha']==rec['initial'],'inverse')
            check(0<a['apply']['changed']<=2304*3072 and a['apply']['sha']!=rec['initial'],'empty change')
            check(a['apply']['peak']<=32768 and len(a['packet_sha'])==64,'integrity')
            check([r['step'] for r in a['trace']]==([] if name in ALTERNATIVES[:4] else [0,48,95]),'training')
            check(all(0<v<1.e10 for row in a['trace'] for v in row['factor_grad']),'missing gradient')
            check(all(-4<=c<=4 for c in a['fn']),'coefficient')
            check(abs(math.sqrt(a['apply']['sse']/rec['ss'])-a['relative'])<1e-10
                  and a['relative']>=rec['floor']-1e-10,'distance or lower bound')
        rows.append(rec)
    check(len({r['initial'] for r in rows})==1,'starting state')
    return rows
def choose(folder):
    rows=inspect(folder)
    mean={a:statistics.mean(r['arms'][a]['relative'] for r in rows) for a in ALL}
    return dict(winner=min(NONLINEAR,key=mean.get),mean=mean,
                binding=hashlib.sha256(b''.join(f.read_bytes() for f in sorted(folder.glob('*.json')))).hexdigest())
def compare(folder):
    picked=choose(folder/'17')
    check(read(folder/'selection.json')==picked,'selection')
    out=dict(selection=picked,results={})
    for site in (17,23):
        rows=inspect(folder/str(site))
        outcomes=[]
        ratios={}
        for r in rows:
            losses={a:r['arms'][a]['relative'] for a in ALL}
            best=min(ALTERNATIVES,key=losses.get)
            chosen=picked['winner']
            group=r['repo'].split('/')[0]
            relative=losses[chosen]/losses[best]
            ratios.setdefault(group,[]).append(math.log(relative))
            outcomes.append(dict(index=r['index'],name=r['repo'],winner=min(losses,key=losses.get),best_control=best,
                                 best_complex=min(NONLINEAR,key=losses.get),ratio=relative,
                                 vs_trained_translation=losses[chosen]/losses['linear'],
                                 vs_field=losses[chosen]/losses['field'],errors=losses,floor=r['floor'],
                                 rank8=r['best_rank8']))
        ratio={g:math.exp(statistics.mean(v)) for g,v in ratios.items()}
        check(len(ratio)==7,'source groups')
        out['results'][str(site)]=dict(items=outcomes,by_source=ratio,passing=sum(v<=.99 for v in ratio.values()),
                mean=choose(folder/str(site))['mean'],inverses=len(rows)*len(ALL))
    out['transfer']=out['results']['23']['passing']==7
    return out

if __name__=='__main__':
    print(json.dumps(compare(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
