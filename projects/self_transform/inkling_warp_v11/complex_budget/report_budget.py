"""Independent decision rule. Reads only numeric receipts and public pins."""
import hashlib,json,math,statistics,sys
from pathlib import Path
STRATEGIES=('uniform','scalar','vector','phase','vector_turn','phase_turn')
CONTROL=('byte4','four8','uniform','scalar','vector','vector_turn','vector_turn_live')
CHALLENGER=('phase','phase_turn')
ALL=(*CONTROL,*CHALLENGER,'phase_turn_live')
def read(path):return json.loads(Path(path).read_bytes())
def require(x,msg):
    if not x:raise ValueError(msg)
def rows(folder,site):
    folder=Path(folder)/str(site)
    pins=read('../peft_check/pins.json')
    states=set()
    out=[]
    for j in range(1,10):
        r=read(folder/f'{j:02d}.json')
        ref=read(Path('../peft_live/spectra')/f'{j:02d}.json')
        ds=ref['singular'][f'model.layers.{site}.self_attn.o_proj.linear.weight']
        ss=math.fsum(d*d for d in ds)
        require((r['site'],r['index'],r['repo'],r['commit'])==(site,j,ref['repo'],ref['commit']),'source')
        require(r['source']['model']['sha256']==ref['file_sha']==pins[j-1]['files']['adapter_model.safetensors']['sha256'],'pin')
        require(math.isclose(ss,r['ss'],rel_tol=1e-8,abs_tol=1e-18),'spectrum')
        require(set(r['arms'])==set(ALL),'coverage')
        states.add(r['initial'])
        for name,v in r['arms'].items():
            f=v['apply']
            require(v['packet_bytes']==21760 and len(v['packet_sha'])==64,'format')
            require(f['sha']!=r['initial'] and v['undo']['sha']==r['initial'],'rollback')
            require(0<f['changed']<=2304*3072 and f['peak']<=32768,'displacement')
            require(math.isclose(math.sqrt(f['sse']/r['ss']),v['relative'],rel_tol=1.e-10)
                    and v['relative']>=r['floor']-1.e-10,'distance')
            if name in ('byte4','four8'):
                if site!=11:
                    original=read(Path('../complex_lora/measured')/str(site)/f'{j:02d}.json')
                    require(f['sha']==original['arms'][name]['apply']['sha'],'prior control')
                continue
            rates=[n for n in v['rates'] if n]
            require(len(v['rates'])<=28 and v['code_bytes']==672*sum(rates)<=21504,'rate')
            require([a%8 for a,b in v['descriptor']]==[b%8 for a,b in v['descriptor']]==rates,'descriptor')
            require(len(v['angles'])==24 and set(v['angles'])<={0,-4,4,-8,8,-12,12},'phase')
            require('turn' in name or not any(v['angles']),'unexpected phase')
            require(len(v['sse'])==6 and len(v['accepted'])==5 and
                    all(0<=y<=x+1.e-11 for x,y in zip(v['sse'],v['sse'][1:])),'response')
            if name.endswith('_live'):
                ctrl=r['arms'][name[:-5]]
                require(all(v[k]==ctrl[k] for k in ('angles','rates','descriptor','sse','accepted')),'conjugation')
        out.append(r)
    require(len(states)==1,'ambiguous base')
    return out

def pick(folder):
    tbl=rows(folder,17)+rows(folder,23)
    mean={name:statistics.mean(z['arms'][name]['relative'] for z in tbl) for name in ALL}
    bind=hashlib.sha256()
    for k in (17,23):
        for j in range(1,10):bind.update((Path(folder)/str(k)/f'{j:02d}.json').read_bytes())
    return dict(seal=bind.hexdigest(),mean=mean,winner=min(CHALLENGER,key=mean.get))

def summarize(folder):
    folder=Path(folder)
    choice=pick(folder)
    require(read(folder/'selection.json')==choice,'frozen selection')
    winner=choice['winner']
    result=dict(training=choice,results={},total_restorations=0)
    for layer in (17,23,11):
        entries=[]
        sources={}
        for r in rows(folder,layer):
            arms=r['arms']
            vals={name:v['relative'] for name,v in arms.items()}
            best=min(CONTROL,key=vals.get)
            ratio=vals[winner]/vals[best]
            weight=vals['phase_turn_live']/vals['phase_turn']
            group=r['repo'].split('/')[0]
            sources.setdefault(group,[]).append([math.log(ratio),math.log(weight)])
            cohort=dict(index=r['index'],repo=r['repo'],relative=vals,control=best,ratio=ratio,live_ratio=weight,
                        winner=min(vals,key=vals.get),alphabet_histogram={
                            n:sum(x//8 in (4,5) for pair in arms[winner]['descriptor'] for x in pair if x%8==n)
                            for n in range(1,7)})
            entries.append(cohort)
        groups={name:[math.exp(statistics.mean(p)) for p in zip(*s)] for name,s in sources.items()}
        require(len(groups)==7,'incomplete group')
        result['results'][str(layer)]=dict(entries=entries,source_ratios=groups,
            means={m:statistics.mean(z['relative'][m] for z in entries) for m in ALL},
            groups_passing=sum(r<=.99 for r,w in groups.values()),
            live_wins=sum(w<1. for r,w in groups.values()),
            live_progress=sum(w<=.99 for r,w in groups.values()))
        result['total_restorations']+=len(entries)*len(ALL)
    test=result['results']['11']
    result['transfer']=test['groups_passing']==7
    result['live_advantage']=test['live_wins']==7
    return result
if __name__=='__main__':print(json.dumps(summarize(sys.argv[1]),indent=2,allow_nan=False))
