"""Recompute the byte gate from fixed dimensions, algorithm alternatives and input identities."""
import json,re
from pathlib import Path
from itertools import product
def read(s):return json.loads(Path(s).read_bytes())
def require(t):
    if not t:raise ValueError('fourth release')
def check(u):
    row=read('../peft_check/results.json')['rows'][8]
    prev=read('../peft_live/receipts/item-09.json')
    z=u['adapter'];p=z['records'];src=z['source']
    require(row['commit']==prev['commit'] and row['rank']==16 and row['alpha']==32 and
          z['index']==9 and z['source_bytes']==30867456==row['payload_bytes']==src['decoded_bytes'])
    for name in ('config','model'):
        for k in ('bytes','sha256'):require(src[name][k]==prev['files'][name][k])
    spec=read('../peft_live/receipts/start.json')['projection']
    sites=read('../native_gauge/measured/projections.json')+u['projections']
    spec={k:v for k,v in spec.items() if any(k.endswith('self_attn.'+part+'.weight')
          for part in ['k_proj.linear','o_proj.gate_proj','o_proj.linear','q_proj.linear',
                       'relative_position_bias.linear','v_proj.linear'])}
    require(len(sites)==len(spec)==144 and sorted(r['key'] for r in sites)==sorted(spec))
    for r in u['projections']:
        require('relative_position_bias.linear.weight' in r['key'] and r['dimensions']==[384,2304])
        for k,v in spec[r['key']].items():require(r[k]==v)
    for v in [z['input_sha'],z['body_sha']]+[r[k] for r in sites for k in ('raw','initial')]:
        require(re.fullmatch('[0-9a-f]{64}',v))
    strips=sum(d['shape'][0]//64 for d in spec.values())
    total=sum(d['shape'][0]*d['shape'][1] for d in spec.values())
    require(total==u['words']==644087808 and u['strips']==strips==4080 and total//8==u['available'])
    size=46+12
    for k,options in (('high',range(7)),('low',range(8,11))):
        arr=p[k]
        require([(r['kind'],r['scope']) for r in arr]==list(product(options,range(3))))
        best=min(arr,key=lambda x:x['bytes'])
        require(p['fields'][k]==[best['kind'],best['scope']])
        size+=best['bytes']
    require(size==z['framed']==p['fields']['bytes']+46)
    old=sum(read(f'../factor_entropy/measured/{i}.json')['framed'] for i in (1,2,6))
    require(old==49893544 and old+size==u['total'] and not p['general'])
    require(u['total']+133*strips==u['gross'] and u['remaining']==total//8-u['gross'])
    require(u['pass_size']==(u['remaining']>=0) and u['elapsed_s']<1200 and u['rss']<5*2**30)
    return u['pass_size'],size,u['remaining']
if __name__=='__main__':
    print('Passed length, fourth framed size, remaining bytes before inverse',check(read('fourth.json')))
