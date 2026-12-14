"""Read every result and count row capacities again using an independent power series."""
import gzip,hashlib,json,math,sys
from pathlib import Path
from statistics import median
ROOTS={17:"97a41bc4f38e33dcdfaee7315ff22a027e017d9809624f4b73f09f100be054c3",
       23:"51e490207c57a547e6e3c4e10857bf19cfc0ac8a200900f00ce7c5de9e92bdd8"}
ARMS=('external','scalar','single','straight','pairs','phase')
TAGS=tuple(g+'-'+r for g in ('solo-S2','solo-S4') for r in ('plain_lora','svd_lora'))+tuple(f'public-{i:02d}' for i in range(1,10))
def check(v,msg):
    if not v:raise ValueError(msg)
def pin(h):return len(h)==64 and len(bytes.fromhex(h))==32
def read(p):return json.loads(Path(p).read_bytes())
def capacity(groups,t,n=3072):
    """Number of assignments at most t swaps away.
    Pack all coefficients into different fields of one integer. Through degree t each
    coefficient is bounded by n**(2*t). Truncation discards only higher degrees."""
    if t<0:return 0
    width=1+2*t*n.bit_length()
    mod=1<<(width*(t+1))
    digit=(1<<width)-1
    x=1
    for m,k,r in groups:
        poly=sum(math.comb(m,i)*math.comb(k,i)<<(width*i) for i in range(min(t,m,k)+1))
        x=(x*pow(poly,r,mod))&(mod-1)
    return sum((x>>(i*width))&digit for i in range(t+1))

def verify_min(groups,T,K,free):
    check(len(groups)==len(set((a,b) for a,b,v in groups)) and
          all(1<=a<=b<=3072 and v>0 for a,b,v in groups) and
          sum((a+b)*v for a,b,v in groups)<=free,'bin sizes')
    if T is None:
        check(math.prod(math.comb(a+b,a)**v for a,b,v in groups)<K,'false rejection')
    else:
        check(type(T) is int and 1<=T<=sum(v*a for a,b,v in groups) and
              capacity(groups,T-1)<K<=capacity(groups,T),'inexact rotation bound')

def verify_proof(p,z):
    raw=gzip.decompress(p.read_bytes())
    check(hashlib.sha256(raw).hexdigest()==z['proof_sha'],'certificate digest')
    rows=[json.loads(x) for x in raw.splitlines()]
    check(len(rows)==z['multiple']==len(set(v['row'] for v in rows)) and
          all(0<=v['row']<2304 for v in rows),'row list')
    hits=gap=miss=0
    worst=maximum=0
    for v in rows:
        K=v['K']
        check(K>1 and all(1<m<=8704 for m in v['m']) and K==math.prod(v['m']) and
              (K-1).bit_length()==v['bits'] and 0<=v['free']<=3072-len(v['m']),'source information')
        t=v['restricted'];l=v['unrestricted']
        verify_min(v['eligible'],t,K,v['free'])
        verify_min(v['all_bins'],l,K,3072)
        if t is not None:
            check(l is not None and t>=l,'invalid lower bound')
            hits+=t==l
            gap+=t-l
            worst=max(worst,t)
            maximum+=2*t
        else:miss+=1
    a=z['stats']
    check(sum(len(v['m']) for v in rows)==a['aliases'] and
          max([1]+[max(v['m']) for v in rows])==a['peak_alias'] and
          sum(v['bits'] for v in rows)==a['information_bits'] and
          sum((v['bits']+7)//8 for v in rows)==a['independent_row_bytes'] and
          a['joint_bytes']==(a['information_bits']+7)//8,'index lengths')
    r=z['arms']['phase']
    check(bool(miss)==('rejected' in r) and (miss or r['changed']<=maximum),'actual turns')
    return dict(rows=len(rows),sharp=hits,excess=gap,worst=worst,incapable=miss)

def verify_site(path,s,tag):
    key=f'{s}-{tag}'
    z=read(path/(key+'.json'))
    check(z['site']==s and z['tag']==tag and z['initial']==ROOTS[s] and pin(z['source']) and
          z['decoded']==z['rank']*5376*4 and z['elapsed_s']>z['audit_s']>0,'input')
    old=read(Path('../radius/measured')/str(s)/'01.json')
    check(z['raw']==old['raw'] and set(z['arms'])==set(ARMS),'roster')
    if tag.startswith('public'):
        r=read(Path('../radius/measured')/str(s)/(tag[-2:]+'.json'))
        check(z['cohort']=='public' and z['pin']==r['factor_sha'] and z['repo']==r['repo'] and
             z['revision']==r['commit'],'public pin')
    else:
        name,arm=tag.rsplit('-',1)
        check(z['cohort']=='trained' and z['pin']==read(Path('../duel/runs')/name/'locked.json')[arm],'trained pin')
    a=z['stats']
    check(a['energy']>0 and a['peak_shift']<=.25 and 0<=a['failed_subtraction']<=7077888 and
          0<=a['failed_snap']<=7077888,'plain')
    for k,v in z['arms'].items():
        if 'rejected' in v:
            check(k not in ('external','scalar') and 0<=v['rejected']<2304 and 'install' not in v,'rejected')
            continue
        for op in ('install','undo'):
            cost=v[op]
            check(cost['side_bytes']==(a['joint_bytes'] if k=='external' else 0) and
                 cost['elapsed_s']>=sum(cost[x] for x in ('pin_s','preflight_s','commit_s','verify_s'))>0,'timing')
        check(pin(v['sha']) and v['install']['sha']==v['sha'] and v['undo']['sha']==ROOTS[s],'inverse')
        check(0<=v['upper']<=v['changed']<=7077888 and 0<=v['histogram']<=v['rows_changed']<=2304 and
              math.isfinite(v['error']+v['disturbance']) and min(v['error'],v['disturbance'])>=0,'movement')
        if k!='scalar':check(v['upper']==0 and v['largest']<=1,'low bit')
        if k not in ('scalar','single'):check(v['histogram']==0 and v['changed']%2==0,'histogram')
        if k=='external':check(v['changed']==0 and v['disturbance']==0,'exact sum')
    return z,verify_proof(path/(key+'.jsonl.gz'),z)

def cohort(rows):
    def finished(k):return all('rejected' not in z['arms'][k] for z,_ in rows)
    def count(k):return sum(z['arms'][k]['changed'] for z,_ in rows) if finished(k) else None
    def totals(k):return sum(z['stats'][k] for z,_ in rows)
    v={}
    for k in ARMS:
        kept=[z['arms'][k] for z,_ in rows if 'rejected' not in z['arms'][k]]
        v[k]=dict(returned=len(kept),moved=count(k),histogram=sum(z['histogram'] for z in kept),
           elapsed_ms={op:1000*median(z[op]['elapsed_s'] for z in kept) for op in ('install','undo')} if kept else {})
    proofs={k:sum(x[k] for z,x in rows) for k in ('rows','sharp','excess','incapable')}
    deploy=finished('phase') and all(z['arms']['phase']['error']<=1.01**2*z['arms']['external']['error']
                   for z,_ in rows)
    reduced=all(finished(k) for k in ('phase','straight','pairs')) and 2*count('phase')<=count('straight') and count('phase')<count('pairs')
    sharp=proofs['rows']>0 and proofs['sharp']*100>=99*proofs['rows']
    return dict(sites=len(rows),methods=v,proof=proofs,totals={k:totals(k) for k in (
        'failed_subtraction','failed_snap','information_bits','joint_bytes','independent_row_bytes','aliases')},
        deploy=deploy,reduced=reduced,sharp=sharp,worst=max(x['worst'] for _,x in rows))
def grade(p):
    data=[verify_site(p,s,tag) for tag in TAGS for s in ROOTS]
    out={k:cohort([(z,x) for z,x in data if z['cohort']==k]) for k in ('trained','public')}
    timing=read(p/'environment.json')
    check(0<timing['acquisition_s']<timing['elapsed_s']<7200 and timing['peak_rss']>0,'resources')
    return dict(results=out,checks={k:all(q[k] for q in out.values()) for k in ('deploy','reduced','sharp')},
        sites={str(z['site'])+'-'+z['tag']:x for z,x in data})
if __name__=='__main__':print(json.dumps(grade(Path(sys.argv[1])),indent=2,sort_keys=True,allow_nan=False))
