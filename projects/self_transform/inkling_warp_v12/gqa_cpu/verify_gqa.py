"""Replay the move list and every timing decision without a model installation."""
import json,sys,math,statistics
from pathlib import Path
from measure_gqa import order,menu
from handoff import need


def quant(v):
    a=sorted(v)
    return dict(median=statistics.median(a)/1e6,p99=a[math.ceil(.99*len(a))-1]/1e6,
                maximum=max(a)/1e6,below=sum(x<20000000 for x in a),count=len(a))


def check(q,expected,origin):
    need(q['origin']==origin and q['menu']==expected and q['bytes']==84934656,'identity')
    roots=q['states']
    need(set(order())==set(roots) and len(set(roots.values()))==len(roots),'states')
    need([z['both'] for z in q['traces']]==[False,True],'streams')
    checks=[]
    for stream in q['traces']:
        r=stream['records']
        need(stream['sha']==origin and stream['leaves']==13824,'return')
        need([z['start'] for z in r]==['']+order()[:-1] and [z['dest'] for z in r]==order(),'moves')
        for z in r:
            a,b=z['start'],z['dest']
            common=0
            while common<min(len(a),len(b)) and a[common]==b[common]:common+=1
            need(z['operations']==len(a)+len(b)-2*common and z['digest']==roots[b],'state')
            need(z['encoded']==4092*len(b) and z['params']==3*(7424+24)*z['operations'],'parameters')
            times=[z[k] for k in ('prepare_ns','input_ns','preflight_ns','write_and_leaf_ns')]
            need(0<=min(times)<=sum(times)<=z['total_ns']<=z['wall_ns'],'clock')
        wall=[z['wall_ns'] for z in r]
        need(sum(wall)<=stream['wall_ns'],'clock sum')
        peel=[z for z in r if len(z['start'])==3 and z['dest']==z['start'][1:]]
        need(len(peel)==14 and all(z['operations']==5 for z in peel),'peels')
        checks.append(dict(both=stream['both'],wall=quant(wall),removed=quant([z['wall_ns'] for z in peel]),
            proof=sum(z['static'] for z in r),max_parameters=max(z['params'] for z in r),
            median_parts_ms={k:statistics.median(z[k] for z in r)/1e6
                         for k in ('prepare_ns','input_ns','preflight_ns','write_and_leaf_ns')},
            passed=max(wall)<20000000))
    return dict(host=q['host'],bits=q['bits'],sets=len(roots),checks=checks,root=origin,
                measured_setup_s=(q['packets_ns']+q['register_ns']+q['traces'][0]['open_ns'])/1e9)


if __name__=='__main__':
    load=lambda p:json.loads(Path(p).read_bytes())
    print(json.dumps(check(load(sys.argv[1]),menu(Path(sys.argv[2]))[1],load(sys.argv[3])['sha']),sort_keys=True,indent=1))
