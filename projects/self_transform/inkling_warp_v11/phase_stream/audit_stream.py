"""Recount the isolated numerical channel trial without any runtime or writer.
Checks of physical values themselves require repeating the registered operations.
"""
import hashlib,math,json,sys,statistics
from pathlib import Path
sys.path.insert(0,'../phase_channel')
from check_bound import certify
from limits import cost

names=('binary','multilevel','carry','phase','coupled')
controls=('binary','multilevel','carry')
N=644087808
B=71500900
P=1064
T=4080
path=(0,1,3,7,15,14,12,8,10,11,9,13,5,4,6,2,0)

def check(b):
    if not b:raise ValueError('bad numerical channel receipt')
def distinct(pairs):
    out=dict(pairs)
    check(len(pairs)==len(out))
    return out
def load(name):
    return json.loads(Path(name).read_bytes(),object_pairs_hook=distinct)
def fingerprint(x):
    return type(x)==str and len(x)==64 and x==bytes.fromhex(x).hex()
def natural(x):
    return type(x)==int and x>=0
def finite(x):
    return type(x) in (int,float) and math.isfinite(x) and x>=0
def dist(x):
    return dict(median=statistics.median(x),total=sum(x),maximum=max(x))

def check_boundaries(count,n,legs,squares):
    check(n*2<=24*count and n>=8*count>0 and legs==(count+15)//16)
    # Sum lengths and sum of squares via the two possible whole-leg lengths.
    # The short leg at the end has a known cumulative remainder.
    u,v=divmod(count,16)
    floor=16*n//count
    last=n-(16*u*n//count)
    check(8*v<=last<=12*v and (0 if not v else 1)<=legs)
    larger=n-last-floor*u
    check(0<=larger<=u and
          squares==floor**2*(u-larger)+(floor+1)**2*larger+last**2)

def assess_layout(r):
    layout=r['layout']
    check(len(layout)==T and all(len(x)==5 and all(map(natural,x)) for x in layout))
    room=sum(n//8-b for n,b,_,_,_ in layout)
    check(room>=B and room-B==r['available'])
    seen=used=squares=total_legs=0
    for n,b,p,m,sq in layout:
        check(n//8>=b)
        seen+=n//8-b
        used+=p
        check(used==seen*B//room)
        check_boundaries(p+b,n,m,sq)
        squares+=sq
        total_legs+=m
    check(seen==room and used==B)
    return total_legs,squares

def measure(x,previous,chosen,binary):
    n=x['new']
    check(len(x['details'])==144)
    segments,total=assess_layout(x)
    charge=math.isqrt(6*total)+1
    lengths=(16,48,36,48,6,16)*24
    strips=(2304,2304,3072,2304,2304,2304)*24
    one=two=index=data=size=place=0
    arms={name:dict(header=0,body=0,uniform=0,path_s=0.,sample_s=0.,
                  squared=0.,error=0.,peak=0.,max_step=0) for name in names}
    total_error=0.
    for r,h,w in zip(x['details'],lengths,strips,strict=True):
        tile=x['layout'][place:place+h];place+=h
        check(r['size']==64*h*w and r['one']+r['two']==sum(a[0]+P for a in tile))
        check(r['data']==sum(a[2] for a in tile) and r['origin']==sum(a[1] for a in tile))
        check(0<=8*r['origin']-r['bits']<=7*h and finite(r['loss']) and all(
            natural(r[k]) for k in ['one','two','origin','data','bits']))
        one+=r['one']
        two+=r['two']
        data+=r['data']
        index+=r['origin']
        size+=r['size']
        total_error+=r['loss']
        check(r['one']+r['two']<=r['size'] and set(r['arms'])==set(names))
        for k,y in r['arms'].items():
            check(set(y)==set(arms[k]) and all(map(finite,y.values())))
            check(0<=y['header']<=h*P and y['max_step']==int(y['header']+y['body']>0))
            check(max(y['body'],y['uniform'])<=8*(r['data']+r['origin']))
            check(y['error']+1.e-17>=r['loss'] and y['squared']+1.e-17>=y['peak']**2)
            for item,m in y.items():
                if item in ('peak','max_step'):arms[k][item]=max(arms[k][item],m)
                else:arms[k][item]+=m
    check(place==T and size==N and data==B and len(x['installed'])==144)
    limit=cost(one,two)
    certify(limit)
    for k,y in arms.items():
        y['moves']=y['header']+y['body']
        y['upper']=y['uniform']+charge+P*T
        y['below_binary']=y['upper']*20*binary['unit']<=19*binary['lower']
        check(y['upper']*limit['unit']>=limit['lower'])
    item=previous[n]
    prior={g:item[g] for g in ('joint','product','parity')}
    check(n==item['mask'] and all(total_error==prior[g]['ordinary_error'] for g in prior))
    control={a:arms[a] for a in controls}
    control.update(prior)
    closest=min(control,key=lambda k:control[k]['moves'])
    strongest=min(arms[k]['moves'] for k in controls[1:])
    proposed=arms[chosen]
    return dict(mask=n,one=one,two=two,origin=index,free=x['available'],legs=segments,
           sum_squared_length=total,allowance=charge,limit=limit,arms=arms,other=closest,
           saved=control[closest]['moves']-proposed['moves'],against_nonbinary=strongest-proposed['moves'],
           all_phase=proposed['moves']<=min(arms[k]['moves'] for k in ('coupled','phase')),
           one_percent=100*proposed['moves']<=99*strongest,
           improved_error=all(proposed[m]<=min(other[m] for other in control.values())
               for m in ('squared','error')),ordinary_error=total_error)


def grade():
    end=load('archive/conclusion.json')
    size=load('../phase_many/observed/inventory.json')
    choice=load('../phase_channel/decision.json')
    binary=load('../phase_channel/limits.json')['binary']
    check(certify(binary)==196865817)
    h,chosen=choice['winner']
    check(chosen==end['method'] and chosen in ('phase','coupled') and
        choice['meets_modelled_movement_limit'] and not choice['requires_speed'])
    bits=bytes([names.index(chosen),int(h)])+bytes.fromhex(choice['rows'][h][chosen]['parameters'])
    check(len(bits)==50 and bits==Path('decoder.bin').read_bytes()
          and end['decoder']==hashlib.sha256(bits).hexdigest())
    check(end['initial']==size['initial'] and end['length']==size['length']==B and
          end['sha']==size['sha'] and 0<end['total_s']<14400 and 0<end['rss']<6*2**30)
    old=load('../phase_fleet/verdict.json')
    previous={y['mask']:y for y in old['rows']}
    check(old['pass_paths'] and len(previous)==15 and load('projected.json')['pass_time'])
    columns='read_s unpack_s plan_s preflight_s commit_s total_s'.split()
    elapsed={c:[] for c in columns}
    peaks={c:0 for c in ('parent','child','combined','rank_buffer')}
    rows=[]
    seen=set()
    expected=0
    for i,(a,b) in enumerate(zip(path,path[1:])):
        x=load('archive/%02d.json'%i)
        check(x['old']==a and x['new']==b and x['frame']==end['sha'] and
              x['adapters']==size['hashes'] and x['rank_buffer']==expected)
        check(all(finite(x[c]) for c in columns) and abs(x['total_s']-sum(x[c] for c in columns[:-1]))<1.e-5)
        check(0<x['parent']<=end['rss'] and bool(a)==bool(x['child']))
        x['combined']=x['parent']+x['child']
        check(x['combined']<6*2**30)
        for k in columns:elapsed[k].append(x[k])
        for k in peaks:peaks[k]=max(peaks[k],x[k])
        if not b:
            check(x['ordinary']==x['installed']==end['initial'] and not x['details'] and
                  not x['layout'] and x['available']==0)
            continue
        check(all(map(fingerprint,x['installed'])) and
              x['ordinary']==load('../phase_many/observed/s%02d.json'%b)['ordinary'])
        seen.add(tuple(x['installed']))
        r=measure(x,previous,chosen,binary)
        expected=r['origin']+36*T
        rows.append(r)
    check(len(seen)==len(rows)==15 and sorted(x['mask'] for x in rows)==list(range(1,16)))
    check(sum(elapsed['total_s'])+end['acquire_s']+end['library_s']<=end['total_s']+.0001)
    return dict(chosen=chosen,states=int(h),exact=True,uniform=all(
        r['arms'][chosen]['below_binary'] for r in rows),bank=all(x['saved']>0 for x in rows),
        one_percent=all(x['one_percent'] for x in rows),best_turn=all(x['all_phase'] for x in rows),
        improves_error=all(x['improved_error'] for x in rows),
        peak=peaks,seconds={k:dist(v) for k,v in elapsed.items()},rows=rows)

if __name__=='__main__':print(json.dumps(grade(),indent=1,sort_keys=True,allow_nan=False))
