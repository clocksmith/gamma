"""Lock the two installed arrays using only the previously measured numerical ledger."""
from pathlib import Path
import hashlib,json,sys

def require(x,msg):
    if not x:raise ValueError(msg)
def read(p):return json.loads(p.read_bytes())
def pin(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def choose(v):
    arms=('direct','binary16','binary64')
    def ok(k):
        return v['methods'][k]['valid'] and v['methods'][k]['exact']==120 and all(
              m['results'][k]['passed'] for m in v['families'].values())
    if not ok('phase16'):return []
    options=[k for k in arms if ok(k)]
    if not options:return []
    return [min(options,key=lambda k:sum(u['results'][k]['cost'] for u in v['families'].values())),'phase16']

def pick(folder):
    verdict=read(folder/'verdict.json')
    inputs=read(folder/'measured/identity.json')
    generator=pin(folder/'learned/generators.bin')
    require(inputs['config']==generator and len(verdict['families'])==5,'training result')
    options=choose(verdict)
    result=dict(arms=options,sha=pin(folder/'verdict.json'),generator=generator,
                source=inputs['source'],sites=[])
    if not options:return result
    for i in range(120):
        site=read(folder/f'measured/{i:03d}.json')
        r=site['reference']
        require(site['site']==i,'projection order')
        roots={k:site['methods'][k]['install']['active'] for k in options}
        result['sites'].append(dict(site=i,name=site['key'],shape=site['shape'],
                     base=r['initial'],ordinary=r['target'],adapter=r['adapter'],
                     casts=r['casts'],**roots))
    return result
if __name__=='__main__':
    print(json.dumps(pick(Path(sys.argv[1])),sort_keys=True,indent=2))
