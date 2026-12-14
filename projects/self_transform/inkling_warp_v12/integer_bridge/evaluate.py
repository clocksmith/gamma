"""Score the clock without the switching implementation or shadow arrays."""
import hashlib,json,sys,math
from pathlib import Path
from audit import SETS,load,audit,check,LAYERS

ORDER=['grid','embedded','stream','embedded-bf','stream-bf']


def stats(t):
    if not t:return None
    z=sorted(t)
    def ms(p):return z[math.ceil(p*len(z))-1]/1e6
    return dict(n=len(z),sum=sum(t)/1e6,p50=ms(.5),p90=ms(.9),p99=ms(.99),maximum=z[-1]/1e6,
                first=t[0]/1e6,under_20=sum(a<20_000_000 for a in t))


def score(order,method):
    ref=load('checked-mac.json')
    s=load('grouped.json')['sites']
    z=load(order+'/'+method+'.json')
    d=z['account']
    raw=method.endswith('-bf')
    tag='plain' if method=='grid' else 'inside' if method.startswith('embedded') else 'side'
    table=ref['modes'][tag]
    cpu=order!='mac'
    names=load('../narrow_merge/schedule.json')
    if not cpu:names=names[:10]
    check((z['order'],z['method'],z['inputs'])==(order,method,ref['packets']),'manifest')
    check((z['threads'],z['width'])==((6,512) if cpu else (1,0)),'CPU')
    for key in ('payload','external','offset','exponents','factors','merkle','entry_exit_per_worker',
                'preflight_per_worker','extrema'):check(d[key]==table[key],key)
    check(d['registry']==17*128 and d['decoder']>0 and z['peak_bytes']>d['payload']+d['external'],'allocation')
    saved=tag!='plain'
    check(z['true_source']==saved and (z['entry_ns']==0)==raw and (z['exit_ns']>0)==(saved and not raw),'type')
    final=[s[t]['source'] if saved else s[t]['targets']['']['grid'] for t in LAYERS]
    check(z['final']==final,'flat exit')
    ids=[-1 if raw else 0]+[-1 if raw and not k else SETS.index(k) for k in names]
    if saved and not raw:ids.append(-1)
    trace=hashlib.sha256()
    for mask in ids:trace.update(bytes.fromhex(table['roots'][str(mask)]))
    check(z['trace']==trace.hexdigest(),'ordered trace')
    t=z['times']
    check(len(t)==len(names) and all(type(v) is int and v>0 for v in t),'samples')
    start=z['load_ns']+z['prepare_ns']+z['source_ns']
    cost=sum(t)+z['exit_ns']+(z['entry_ns'] if saved else 0)
    check(z['elapsed_ns']>=start+cost+z['exit_check_ns'] and 0<d['bounds_ns']<z['prepare_ns'],'clock')
    def subset(f):return stats([u for a,b,u in zip(['']+names[:-1],names,t,strict=True) if f(a,b)])
    return dict(changes=stats(t),first_activation=subset(lambda a,b:not a),
                returns=subset(lambda a,b:not b),peels=subset(lambda a,b:a=='HCV' and b=='CV'),
                active=subset(lambda a,b:a and b),registration_ms=z['prepare_ns']/1e6,
                actual_elapsed_ms=z['elapsed_ns']/1e6,peak_bytes=z['peak_bytes'],
                entry_ms=z['entry_ns']/1e6,exit_ms=z['exit_ns']/1e6,
                boundaries_ms=(sum(t)+z['exit_ns']+z['entry_ns'])/1e6,
                raw_restored=saved,all_boundary_calls_under_20=saved and
                   max(t+[z['entry_ns'],z['exit_ns']])<20_000_000)


def compare():
    audit()
    mac=sys.argv[1]=='mac'
    orders=['mac'] if mac else ['first','second']
    rows={x:{m:score(x,m) for m in ORDER} for x in orders}
    if mac:return rows
    gate={m:all(r[m]['raw_restored'] and r[m]['changes']['under_20']==100 for r in rows.values()) for m in ORDER}
    h={}
    for a,b in (('embedded','stream'),('stream','embedded'),('embedded-bf','stream-bf'),('stream-bf','embedded-bf')):
        left=[v[a]['changes'] for v in rows.values()]
        right=[v[b]['changes'] for v in rows.values()]
        h[a+' vs '+b]=all(x['sum']<=.95*y['sum'] and x['maximum']<=y['maximum']
                          for x,y in zip(left,right,strict=True))
    return dict(orders=rows,strict_speed=gate,faster=h)


if __name__=='__main__':
    check(sys.argv[1:] in (['mac'],['both']),'mode')
    print(json.dumps(compare(),indent=1,sort_keys=True,allow_nan=False))
