"""Reconcile each state and refusal with independently computed host trees."""
from pathlib import Path
import json,sys,hashlib,math,statistics

def need(x,msg):
    if not x:raise ValueError(msg)


def read(p):return json.loads(Path(p).read_bytes())


def host_records():
    return [json.loads(l) for l in Path('host.jsonl').read_text().splitlines()]


def evaluate(path):
    rows=[json.loads(s) for s in Path(path).read_text().splitlines()]
    registration,open_row,*samples,end=rows
    need([x['kind'] for x in [registration,open_row,end]]==['register','start','finish'],'coverage')
    data=registration['checks']
    base=data['flat']['']
    host=host_records()
    for k in ['roots','names','flat']:need(host[0]['checks'][k]==data[k],'prior CPU images')
    need(host[0]['packets']==registration['packets'],'prior packets')
    device=open_row['device']
    need('llvmpipe' in device['backend'].lower() or 'lavapipe' in device['backend'].lower(),'software')
    rec=end['receipt']
    need(rec['ready']==device and rec['bound']['opening']==rec['end']['closing']==base and
         not rec['end']['unhandled'] and rec['bound']['returnBytes']==100,'final')
    moves=[s for s in samples if s['kind']=='move']
    products=[s for s in samples if s['kind']=='product']
    need(len(moves)==22==len(host)-1 and len(samples)==49 and len(products)==27,'trials')
    need(rec['projections']==27 and rec['rows']==81,'use')
    need(data['flat']['AB']!=data['flat']['BA'],'noncommuting')
    active=''
    costs=[]
    invalid=[]
    for j,(act,expected) in enumerate(zip(moves,host[1:],strict=True)):
        event=act['record']
        name=expected['target']
        need(j==act['i']==expected['i'] and event['before']==active and event['attempt']==name,'trail')
        bad=name in ('DEJ','X','ED')
        need(event['code']==expected['refused']==int(bad),'rejection')
        if bad:invalid.append(name)
        else:
            active=name
            costs.append(event['total_ms'])
        key='.'.join(registration['packets'][k] for k in active)
        need(event['after']==active and key==event['current']==data['names'][active] and
             event['trees']==data['roots'][key] and act['sha']==expected['sha']==data['flat'][active],'digest')
    need(not active and invalid==['X','DEJ','ED'],'no residue')
    need([(q['i'],q['site']) for q in products]==[(j,k) for j in [0,2,3,7,11,13,16,20,21] for k in [11,17,23]],'all products')
    errs=[q['error'] for q in products]
    need(all(0<=q<.0001 for q in errs),'product')
    return dict(original=base,cpu_digest=hashlib.sha256(Path('host.jsonl').read_bytes()).hexdigest(),
            backend=device['backend'],accepted=len(costs),refused=invalid,correct_products=len(products),
            max_relative=max(errs),median_switch_ms=statistics.median(costs),resident=rec['bound']['resident'],
            readback=rec['bound']['returnBytes'],seconds=rec['elapsed_s'])


if __name__=='__main__':
    print(json.dumps(evaluate(sys.argv[1]),sort_keys=True,indent=1))
