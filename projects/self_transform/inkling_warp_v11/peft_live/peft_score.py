"""Independent, tensor-free receipt scorer. Read observed top tokens and binary decisions directly."""
import hashlib,json,math,sys
from pathlib import Path

def check(ok,why):
    if not ok: raise ValueError(why)

def unique(items):
    out={}
    for k,v in items:
        check(k not in out,'duplicate field')
        out[k]=v
    return out

def read(path):
    return json.loads(Path(path).read_bytes(),object_pairs_hook=unique)

def hexdigest(s):
    return len(s)==64 and all(c in '0123456789abcdef' for c in s)

def squares(x):
    check(math.isfinite(x) and x>=0,'expected finite nonnegative value')
    return x

def targets(entry):
    names={}
    for key,g in entry['groups'].items():
        check(key.startswith('self_attn.') and g['bf16_shape'] and len(g['A'])==len(g['B'])==2,'unmatched')
        for layer in g['layers']:
            name=f'model.layers.{layer}.{key}.weight'
            check(name not in names and g['A'][0]==g['B'][1]==entry['rank'],'duplicate or wrong rank')
            names[name]=[g['B'][0],g['A'][1]]
    check(len(names)==entry['mapped']==entry['targets'],'coverage')
    uses=sum(3 if 6<=int(n.split('.')[2])<=17 else 1 for n in names)
    check(uses==entry['mapped_uses'],'expected coverage')
    return names

def audit(state,registry):
    check(state['codes'].keys()==registry.keys(),'missing matrix')
    h=hashlib.sha256(b'Inkling attention PEFT import v1\x00')
    for name in sorted(registry,key=lambda n:(int(n.split('.')[2]),n.split('.',3)[3])):
        code=state['codes'][name]
        scale=registry[name]['scale_sha']
        check(hexdigest(code) and hexdigest(scale),'invalid hash')
        h.update(name.encode('ascii')+bytes([0])+bytes.fromhex(code+scale))
    check(h.hexdigest()==state['root'],'state digest')

def labels(data):
    return [a>b for a,b in zip(data['yes'],data['no'],strict=True)]

def compare_logits(data,other,tag):
    delta=[abs((a-b)-(c-d)) for a,b,c,d in zip(data['yes'],data['no'],other['yes'],other['no'],strict=True)]
    high=data[tag+'_max']
    rmse=data[tag+'_rmse']
    check(len(high)==len(rmse)==16,'missing differences')
    check(all(0<=r<=u<=60 and u<=math.sqrt(200058)*r+1e-7 and z<=2*u+1e-5
              for z,r,u in zip(delta,rmse,high,strict=True)),'logit bounds')
    diff=[j for j,(a,b) in enumerate(zip(data['top'],other['top'],strict=True)) if a!=b]
    changed=[j for j,(a,b) in enumerate(zip(labels(data),labels(other),strict=True)) if a!=b]
    if data['sha']==other['sha']:
        check(not diff and not changed and max(high)==0 and max(delta)==0,'digest coincidence')
    return dict(token_changes=diff,decision_changes=changed,top_same=16-len(diff),binary_same=16-len(changed),
                max_abs=max(high),max_margin=max(delta),rmse=math.sqrt(sum(r*r for r in rmse)/16))

def score(inp,gold,stats,overlays,ref=None,public=None,native=None):
    check(hexdigest(inp['sha']) and len(inp['yes'])==len(inp['no'])==len(inp['top'])==16,'shape')
    check(all(type(x)==int and 0<=x<200058 for x in inp['top']),'top index')
    check(all(-30<=x<=30 for x in inp['yes']+inp['no']),'logit cap')
    check(all(v not in (146946,145914) or (a>=b if v==146946 else b>=a)
              for v,a,b in zip(inp['top'],inp['yes'],inp['no'],strict=True)),'inconsistent argmax')
    if stats is not None:
        check((inp['projections'],inp['uses'],inp['view_bytes'])==stats and inp['overlaid']==overlays,'uses')
    pred=labels(inp)
    out=dict(logit_sha=inp['sha'],correct=sum(g==p for g,p in zip(gold,pred,strict=True)),
             s=squares(inp['model_s'])+squares(inp['head_s']))
    for tag,other in [('native',native),('q16',ref),('published',public)]:
        if other is not None:
            out[tag]=compare_logits(inp,other,tag)
    return out

def metric(sites,rows):
    fields={}
    for d in rows:
        name=f"model.layers.{d['layer']}."+d['name']
        check(name in sites and name not in fields and d['weight_count']==math.prod(sites[name]),'norm roster')
        fields[name]=d
        for f in ('published_ss','compressed_sse','direct_sse','compact_sse'):
            squares(d[f])
        for arm in ('direct','compact'):
            check(0<=d['nz_'+arm]<=d['weight_count'],'nonzero count')
    check(fields.keys()==sites.keys(),'unmeasured site')
    ss=sum(d['published_ss'] for d in rows)
    norms={k:(math.sqrt(sum(d[k+'_sse'] for d in rows)/ss) if ss else None)
           for k in ('compressed','direct','compact')}
    return fields,dict(rel=norms,squared_norm=ss,zero_sites=sum(d['published_ss']==0 for d in rows),
                       zero_components=sum(d['zero_components'] for d in rows))

def checked_move(report,registry,initial,fields,arm,undo):
    audit(report['state'],registry)
    n=report['overflows']
    check(isinstance(n,int) and 0<=n<=sum(d['weight_count'] for d in fields.values()),'overflow count')
    check(not(undo and n) and (n==0 or report['abs_peak']>=32768),'inverse rejected')
    if undo or n:
        check(report['state']==initial,'restoration or preflight')
    else:
        changed={k for k,v in report['state']['codes'].items() if initial['codes'][k]!=v}
        check(changed=={k for k,d in fields.items() if d['nz_'+arm]},'unexpected mutation')
    times={k:squares(report[k]) for k in ('decode_s','preflight_s','commit_s','check_s','total_s')}
    check(sum(v for k,v in times.items() if k!='total_s')<=times['total_s']+1e-7,'incomplete timing')
    return dict(overflows=n,**times)

def recount(path,meta,questions):
    first=read(path/'start.json')
    last=read(path/'end.json')
    pins=read(meta/'pins.json')
    rows=read(meta/'results.json')['rows']
    gold=[r['gold']=='YES' for r in read(questions)]
    check(len(pins)==len(rows)==11 and len(gold)==16 and sum(gold)==8,'roster')
    registry=first['projection']
    expected={k:shape for item in rows[:9] for k,shape in targets(item).items()}
    check({k:v['shape'] for k,v in registry.items()}==expected,'global registry')
    check(first['code_bytes']==2*sum(math.prod(z) for z in expected.values())
        and first['scale_bytes']==4*sum(z[0] for z in expected.values()),'lattice bytes')
    stats=(len(expected),sum(3 if 6<=int(k.split('.')[2])<=17 else 1 for k in expected),
           max(math.prod(shape) for shape in expected.values())*4)
    base=first['base']
    initial=first['initial']
    audit(initial,registry)
    check(initial['codes']=={k:v['code_sha'] for k,v in registry.items()},'wrong start')
    check(initial==last['state'] and last['restored']['sha']==base['sha'],'wrong end')
    common=dict(native=score(first['native'],gold,None,0),base=score(base,gold,stats,0,native=first['native']),
                restored=score(last['restored'],gold,stats,0,ref=base))
    result=[]
    for j,(p,r) in enumerate(zip(pins,rows,strict=True),1):
        data=read(path/f'item-{j:02d}.json')
        check(data['name']==r['repo']==p['name'] and data['commit']==r['commit']==p['commit'] and data['index']==j,'identity')
        item=dict(index=j,name=data['name'],status=data['status'])
        result.append(item)
        if j>9:
            check(item['status']=='excluded' and r['experts'] and not r['attention_only'],'unsupported adapter')
            continue
        if data['status'] in ('unavailable','invalid'):
            item['reason']=data['reason']
            continue
        check(item['status']=='tested' and data['gain']==r['alpha']/r['rank'],'unrecognized status or scaling')
        for key,filename in [('model','adapter_model.safetensors'),('config','adapter_config.json')]:
            spec=p['files'][filename]
            check(data['files'][key]['bytes']==spec['size'] and
                  data['files'][key]['sha256']==(spec['sha256'] or r['config_sha']),'public artifact')
        sites=targets(r)
        nr=r['rank']
        byte_count=72+sum(10+len(k.split('.',3)[3])+nr*(h+w+4) for k,(h,w) in sites.items())
        check(hexdigest(data['packet_sha']) and data['packet_size']==byte_count,'packet ledger')
        check(data['files']['decoded_bytes']==sum(4*nr*(h+w) for h,w in sites.values()),'float factor bytes')
        fields,norms=metric(sites,data['distance'])
        public=data['published']
        item.update(norms,matrices=len(sites),uses=r['mapped_uses'],file_bytes=data['files']['model']['bytes'],
                    packet_bytes=byte_count,published=score(public,gold,stats,r['mapped_uses'],base),
                    compressed=score(data['compressed'],gold,stats,r['mapped_uses'],base,public))
        for arm in ('direct','compact'):
            a=data[arm]
            info=item[arm]=dict(apply=checked_move(a['apply'],registry,initial,fields,arm,False))
            if info['apply']['overflows']:
                check(set(a)=={'apply'},'scored rejection')
                continue
            info.update(undo=checked_move(a['undo'],registry,initial,fields,arm,True),
                        evaluation=score(a['evaluation'],gold,stats,0,base,public),
                        changed=sum(d['nz_'+arm] for d in fields.values()))
    tested=[i for i in result if i['status']=='tested']
    return dict(checkpoint=initial['root'],common=common,items=result,tested=len(tested),
                sites=sum(i['matrices'] for i in tested),payload_files_bytes=sum(i['file_bytes'] for i in tested),
                successful_inverses=sum('undo' in i[a] for i in tested for a in ('direct','compact')),
                peak_rss_kib=last['rss_kib'],wall_s=last['wall_s'])

if __name__=='__main__':
    print(json.dumps(recount(*map(Path,sys.argv[1:])),sort_keys=True,indent=2,allow_nan=False))
