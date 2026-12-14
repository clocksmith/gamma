"""Verify the finite partition, charged capacities and strengthened group opponents."""
from pathlib import Path
import os,sys,json
sys.path.insert(0,'../phase_many')
import assess as old
sys.path.insert(0,'../phase_groups')
import check_prices as groups
from partitions import pins,CHOICES

need=old.need
read=old.read

def profiles():
    prev=Path.cwd()
    try:
        os.chdir('../phase_groups')
        ref=read('enumeration.json')
        need(len(ref['groups'])==14)
        curves=[]
        for t,p in enumerate(ref['profiles'],2):
            need(p['t']==t)
            price,floor=groups.check(t,p)
            need(min(floor)>=23 and (t<4 or floor[40]==23))
            curves.append((price,floor))
        return curves
    finally:
        os.chdir(prev)

def price(hist,curves,tariff):
    need(len(hist)==171 and all(type(x) is int and x>=0 for x in hist))
    index=0;single=oracle=phase=0;center=0
    witness=[]
    for t,((books,low),(_,table,*_)) in enumerate(zip(curves,tariff,strict=True),2):
        h=hist[index:index+len(low)]
        def dot(x):return sum(k*n for k,n in zip(x,h,strict=True))
        amount,record=min((dot(q),j) for j,q in enumerate(books))
        single+=amount
        oracle+=dot(low)
        phase+=dot(table)
        witness.append(record)
        if t==4:center=h[40]
        index+=len(low)
    n=sum(hist)
    need(index==171 and 23*n<=oracle<=single<=32*n and 22*n<=phase<=32*n)
    return dict(digits=n,phase=phase,single=single,oracle=oracle,parity=32*n,
                middle=center,witness=witness)

def each(choice,curves,tariff):
    old.PATH=Path('observed',choice)
    inv,order,ex=old.inventory()
    source=Path('../phase_many/observed')
    start=read(source/'inventory.json')
    need(inv['layout']==pins(choice) and set(inv)==set(start)|{'layout'})
    for key in ['initial','sha','hashes','volume','strips','length']:
        need(inv[key]==start[key])
    evaluated=[]
    for m in range(1,16):
        x=old.check(m,inv,order,ex,tariff)
        name='s%02d.json'%m
        now=read(old.PATH/name)
        prior=read(source/name)
        need(now['ordinary']==prior['ordinary'])
        if choice=='left':
            need(all(now[k]==v for k,v in prior.items() if k not in ('rss','wall_s')))
            need((old.PATH/now['lengths']).read_bytes()==(source/prior['lengths']).read_bytes())
        r=dict(mask=m,capacity=x['pass_size'],spare=x['spare'],origin=x['origin'])
        if x['pass_size']:
            h=now['histogram']
            idle=now['unchanged']
            affected=[k-n for k,n in zip(h,idle,strict=True)]
            totals=price(h,curves,tariff)
            inactive=price(idle,curves,tariff)
            active=price(affected,curves,tariff)
            need(all(inactive[k]+active[k]==totals[k] for k in ('digits','phase','oracle','parity','middle')))
            need(totals['phase']==x['phase'] and totals['single']<=x['group'] and totals['oracle']<=x['free'])
            if choice=='left':
                base=read('../phase_groups/physical.json')['rows'][m-1]
                need(base['single']==totals['single'] and base['free']==totals['oracle'])
            r.update(**totals,unchanged=inactive,changed=active)
        evaluated.append(r)
    return evaluated,inv

def grade():
    curves=profiles()
    tariff=old.vectors()
    samples={};measurements={}
    for choice in CHOICES:
        samples[choice],inv=each(choice,curves,tariff)
        measurements[choice]={k:inv[k] for k in ('elapsed_s','prepare_s','fetch_s','rss','layout')}
    payload=inv['length']*2
    fits=all(x['capacity'] for rows in samples.values() for x in rows)
    need(measurements['left']['elapsed_s']<measurements['center']['elapsed_s']<measurements['right']['elapsed_s'])
    scores=[]
    for left,c,right in zip(*(samples[p] for p in CHOICES),strict=True):
        rows=[left,c,right]
        if not all(r['capacity'] for r in rows):continue
        need(left['mask']==c['mask']==right['mask'])
        q=c['phase']
        scores.append(dict(mask=c['mask'],other=min(left['phase'],right['phase'])-q,
                   parity=min(r['parity'] for r in rows)-q,center_product=c['single']-q,
                   product=min(r['single'] for r in rows)-q,oracle=min(r['oracle'] for r in rows)-q,
                   universal=23*payload-q,joint=22*payload-q,
                   changed_only=c['changed']['single']-c['changed']['phase'],
                   unchanged_only=c['unchanged']['single']-c['unchanged']['phase']))
    def pass_all(*fields):
        return fits and all(s[k]>=16000000 for k in fields for s in scores)
    return dict(fits=fits,placement=pass_all('other','parity'),product=pass_all('product'),
                oracle=pass_all('oracle'),changed_only=pass_all('changed_only'),
                below_product_floor=[s['mask'] for s in scores if s['universal']>0],
                costs=samples,savings=scores,measured=measurements,message=inv['length'])

if __name__=='__main__':print(json.dumps(grade(),indent=2,sort_keys=True,allow_nan=False))
