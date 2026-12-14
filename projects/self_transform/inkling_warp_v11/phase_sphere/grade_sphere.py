"""Grade receipts without importing the editor, Torch, NumPy, or any weight arrays."""
import math,json,sys
from pathlib import Path

W=3072
H=2304
STATES=('1','2','3','4','5','6','7','8','9','12','126','26')
METHODS=('add','nearest','repaired','turn','signed','oracle')
def need(x,name):
    if not x:raise ValueError(name)
def read(path):return json.loads(Path(path).read_bytes())
def digest(x):return isinstance(x,str) and len(x)==64 and len(bytes.fromhex(x))==32
def number(x):return isinstance(x,(int,float)) and math.isfinite(x) and x>=0
def check_live(x,before,after):
    need(x['before']==before and x['expected']==x['after']==after,'edits')
    need(all(number(v) for k,v in x.items() if k.endswith('_s')),'times')
    total=sum(x[k+'_s'] for k in ('preflight','write','verification','validation'))
    charged=sum(x[k+'_s'] for k in ('reconstruct','recover','solve','copy'))
    need(math.isclose(x['seconds'],total,abs_tol=1e-8) and
         0<charged<=x['preflight_s']+x['write_s']+1e-8,'accounting')

def below(x,label,mult=100,strict=True):
    # Exact radicands in common units. Weaken the dual and penalize achieved error.
    def root(k):return math.isqrt(x[k]<<64)
    e=root('rounding')+1
    left=100*(root('error')+1+e)
    right=mult*(root(label)-e)
    return left<right if strict else left<=right

def summarize(folder):
    start=read(folder/'start.json')
    end=read(folder/'end.json')
    need(start['tile']==32 and 0<start['scratch']<2**20 and 0<end['wall_s']<5400 and end['peak']<3*2**30,'runtime')
    cells=[]
    stacks=[]
    for site in (17,23):
        where=folder/str(site)
        base=read(where/'base.json')
        root=base['root']
        need(digest(root) and digest(base['scale']) and base['site']==site and len(base['sources'])==9,'base')
        for k in range(1,10):
            target=read(Path('../complex_lora/measured')/str(site)/f'{k:02d}.json')
            a=base['sources'][str(k)]
            need((root,base['raw'],a['factor'],a['model'],a['revision'],a['repo'])==
              (target['initial'],target['projector_sha'],target['factor_sha'],target['source']['model']['sha256'],
               target['commit'],target['repo']),'source')
            need(a['expanded']==2*a['fp32']==8*a['rank']*(W+H),'payload')
        outputs={'':root}
        for active in STATES:
            record=read(where/('set-'+active+'.json'))
            need(record['active']==active and record['site']==site and record['root']==root
               and record['step_sha']==base['scale'] and digest(record['signed_sha']) and
               digest(record['field_sha']) and record['peak']<=end['peak'],'identity')
            denom=record['denominator']
            need(denom>0 and 0==denom&(denom-1) and 0<record['product_limit']<2**23,'finite')
            costs=record['arms']
            need(sorted(costs)==sorted(METHODS),'arms')
            report={}
            a=costs['add']
            need(a['failed']==0 and a['error']==a['free'] and a['adapter']>0,'ordinary baseline')
            if len(active)==1:
                actual=read(Path('../complex_lora/measured')/str(site)/f'{int(active):02d}.json')['ss']
                need(abs(math.sqrt(a['adapter']/denom)-math.sqrt(actual))<=math.sqrt(a['rounding']/denom),'old real target')
            for method,v in costs.items():
                n=v['applied']
                need(all(number(item) for key,item in v.items() if key!='digest'),'numbers')
                need(n+v['failed']==H and v['changed']<=n*W and v['energy_wrong']<=n and v['wrong_code']<=n*W and
                    v['wrong_row']<=n and v['adjustments']<=W*n,'coverage')
                need(v['free']<=v['error'] and v['free']<=v['lower']<=v['pairs'] and
                     v['failed']==sum(nval for name,nval in v.items() if name.startswith('failure_')),'cost')
                if n==H:
                    need(digest(v['digest']) and all(v[k]==a[k] for k in ('free','lower','pairs','adapter','rounding')),'common target')
                else:need(v['digest'] is None,'no partial hash')
                if method in ('repaired','turn','signed','oracle'):
                    need(v['lower']<=v['error'] and v['energy_wrong']==v['energy_max']==0,'sphere')
                if method=='signed':need(v['pairs']<=v['error'],'pairs')
                report[method]=dict(percent=100*math.sqrt(v['error']/v['adapter']) if v['adapter'] else None,
                     wrong_length=v['energy_wrong'],wrong_code=v['wrong_code'],wrong_rows=v['wrong_row'],
                     steps=v['adjustments'],failed=v['failed'],changed=v['changed'])
            need(costs['signed']['failed']==costs['oracle']['failed']==0 and costs['oracle']['error']<=costs['signed']['error'],'isometry')
            t=costs['turn']
            exact=t['failed']==0 and not t['wrong_code'] and not t['independent_wrong']
            if t['failed']==0:
                outputs[active]=t['digest']
                check_live(record['install'],root,t['digest'])
                check_live(record['undo'],t['digest'],root)
            else:need('install' not in record and 'undo' not in record,'no partial deployment')
            tests=dict(exact=exact,near=exact and below(t,'lower',105,False),
                       beats_pair_limit=exact and below(t,'pairs'),
                       beats_signed=exact and below({**t,'permutation':costs['oracle']['error']},'permutation'))
            cells.append(dict(site=site,active=active,arms=report,
                   free=100*math.sqrt(a['free']/a['adapter']),
                   lower=100*math.sqrt(a['lower']/a['adapter']),pair=100*math.sqrt(a['pairs']/a['adapter']),
                   multiplier=math.sqrt(t['error']/t['lower']) if t['lower'] and exact else None,
                   install=record.get('install',{}).get('seconds'),undo=record.get('undo',{}).get('seconds'),
                   tests=tests))
        sequence=['','1','12','126','26','6','']
        x=read(where/'stack.json')
        need(x['site']==site and x['final']==root,'teardown')
        if all(k in outputs for k in sequence):
            need(len(x['live'])==6,'all moves')
            for rec,before,after in zip(x['live'],sequence[:-1],sequence[1:],strict=True):
                need(rec['old']==before and rec['new']==after,'stack order')
                check_live(rec,outputs[before],outputs[after])
                stacks.append(dict(site=site,old=before,new=after,seconds=rec['seconds']))
        else:need(x['live']==[],'rejected')
    main=[x for x in cells if len(x['active'])==1]
    extra=[x for x in cells if len(x['active'])>1]
    need(len(main)==18 and len(extra)==6,'panel')
    counts={key:sum(r['tests'][key] for r in main) for key in main[0]['tests']}
    qualified=all(counts[k]==18 for k in ('exact','near','beats_pair_limit')) and len(stacks)==12 and all(t['tests']['exact'] for t in extra)
    return dict(primary=main,combinations=extra,transitions=stacks,passes=counts,
         qualified=qualified,elapsed=end['wall_s'],peak=end['peak'],work=start['scratch'])

if __name__=='__main__':print(json.dumps(summarize(Path(sys.argv[1])),allow_nan=False,indent=2,sort_keys=True))
