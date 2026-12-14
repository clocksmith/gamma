"""Regrade the entire roster, placement arithmetic and movement comparisons.
No private weights, model code, shared arithmetic library or model calls.
"""
import hashlib,json,math,re,struct
from pathlib import Path

PATH=Path('observed')
COST=Path('../phase_prices')


def need(t):
    if not t:raise ValueError('audit discrepancy')


def read(p):return json.loads(Path(p).read_bytes())


def valid(v):return bool(re.fullmatch('[a-f0-9]{64}',v))


def inventory():
    x=read(PATH/'inventory.json')
    latest=read('../phase_fourth/fourth.json')
    old=read('../native_gauge/measured/projections.json')
    order=sorted(old+latest['projections'],key=lambda q:(int(q['key'].split('.')[2]),q['key']))
    need(latest['pass_size'] and latest['total']==x['length'] and x['volume']==644087808 and
         x['strips']==4080 and len(order)==144 and x['initial']==[z['initial'] for z in order])
    need(valid(x['sha']) and x['rss']<6*2**30 and x['elapsed_s']<7200)
    need(x['hashes']==[read(f'../factor_entropy/measured/{k}.json')['input_sha'] for k in (1,2,6)]+
        [latest['adapter']['input_sha']])
    expected={}
    for key in (0,1,2,3,4,7,8):
        prev=read(f'../native_library/measured/3-{key}.json')
        s=[p['ordinary'] for p in prev['proof']]
        a={u['key']:v for u,v in zip(old,s,strict=True)}
        expected[prev['new']]=[a.get(t['key'],t['initial']) for t in order]
    need(set(expected)==set(range(1,8)))
    return x,order,expected


def vectors():
    rows=read(COST/'profiles.json')
    costs=[]
    for t,v in enumerate(rows,2):
        n=2**(4-t)*3**t
        stamp=(COST/('profile%d.bin'%t)).read_bytes()
        need(t==v['t'] and len(stamp)==(2*n+1)*v['retained'] and
            hashlib.sha256(stamp).hexdigest()==v['sha256'])
        cur=[stamp[j+1:j+1+n] for j in range(0,len(stamp),2*n+1)]
        oracle=bytes(map(min,zip(*cur,strict=True)))
        need(len(oracle)==len(bytes.fromhex(v['price']))==n)
        costs.append((n,bytes.fromhex(v['price']),oracle,cur))
    need(len(costs)==3)
    return costs


def movements(hist,costs):
    def dot(v):return sum(b*w for b,w in zip(v,part,strict=True))
    start=0
    rows=[]
    for t,(n,price,oracle,cur) in enumerate(costs,2):
        part=hist[start:start+n]
        value,code=min((dot(v),k) for k,v in enumerate(cur))
        now=dict(t=t,groups=sum(part),phase=dot(price),free=dot(oracle),group=value,record=code,parity=32*sum(part))
        need(now['free']<=now['group']<=now['parity'])
        rows.append(now)
        start+=n
    need(start==len(hist))
    total={k:sum(x[k] for x in rows) for k in ('phase','free','group','parity')}
    total.update(saved_group=total['group']-total['phase'],saved_free=total['free']-total['phase'])
    return dict(shapes=rows,**total)


def check(mask,x,order,expected,prices):
    s=read(PATH/('s%02d.json'%mask))
    need(s['mask']==mask and s['arrays']==len(order)==len(s['ordinary']) and
        all(valid(h) for h in s['ordinary']) and (mask>=8 or s['ordinary']==expected[mask]))
    f='strips-%02d.bin'%mask
    v=(PATH/f).read_bytes()
    need(s['lengths']==f and len(v)==4080*12 and hashlib.sha256(v).hexdigest()==s['shape_sha'])
    take=[64*u['dimensions'][1] for u in order for _ in range(u['dimensions'][0]//64)]
    count=total=origin=0
    left=[]
    direct=[]
    length=x['length']
    for size,(words,room,n) in zip(take,struct.iter_unpack('<III',v),strict=True):
        need(words==size and room<=words//8 and n<=words*14)
        need_bytes=(n+7)//8
        left.append(room-133-need_bytes)
        direct.append(left[-1]-((count+size)*length//x['volume']-count*length//x['volume']))
        count+=size
        total+=n
        origin+=need_bytes
    fee=4080*133+origin
    valid_room=min(left)>=0 and sum(left)>=length
    need(count==x['volume'] and sum(left)-length==sum(direct)==s['spare'] and s['smallest']==min(left))
    need(s['equal']==dict(worst=min(direct),failures=sum(k<0 for k in direct)) and s['proportional']==valid_room)
    need(origin==s['origin'] and total==s['origin_bits'] and s['overhead']==fee and
         s['groups']==2*(sum(left)+fee))
    now=dict(state=mask,allocated=fee+length,equal_fails=s['equal']['failures'],pass_size=valid_room,
             groups=s['groups'],spare=s['spare'],origin=origin)
    if valid_room:
        pos=0
        extra=[]
        space=sum(left)
        for k in left:
            extra.append(k-((pos+k)*length//space-pos*length//space))
            pos+=k
        need(min(extra)==s['min_extra']>=0)
        hist=s['histogram']
        need(len(hist)==171 and sum(hist)==2*now['allocated'] and all(type(q)==int and q>=0 for q in hist))
        now.update(movements(hist,prices))
    else:
        need('histogram' not in s)
    return now


def grade():
    x,order,expected=inventory()
    price=vectors()
    results=[check(mask,x,order,expected,price) for mask in range(1,16)]
    sizes=all(s['pass_size'] for s in results)
    def pass_test(key):
        return sizes and all(s[key]>=16*10**6 for s in results)
    return dict(length=x['length'],all_fit=sizes,equal_fit=all(s['equal_fails']==0 for s in results),
              pass_group=pass_test('saved_group'),pass_free=pass_test('saved_free'),
              units='sum over sixteen conventions',rows=results)


if __name__=='__main__':
    print(json.dumps(grade(),indent=2,sort_keys=True))
