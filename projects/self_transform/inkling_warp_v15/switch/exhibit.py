"""Generate a local, network-free player for the observed Reploid requests."""
import json
from hashlib import sha256
from pathlib import Path
import sys
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
from compare_routes import compose
from verify import HERE, KINDS, MODES, DESIGNS
from pack import build
from shape import audit


def create(tokenizer,out):
    cases,answers,measures,summary,routes=compose(tokenizer)
    assert routes==json.loads((HERE/'routes.json').read_bytes())
    reference={r['id']:r['action'] for r in json.loads((HERE/'author.json').read_bytes())}
    shapes=audit()
    assert shapes==json.loads((HERE/'shape.json').read_bytes())
    rows=[]
    controls=json.loads((HERE/'receipts/control.json').read_bytes())
    for i,q in enumerate(cases):
        item=dict(q,expected=reference[q['id']],replies={})
        for name in [*MODES,'per_task','application','code_write','code_shots','code_retrieve']:
            source=name.split('_',1)[-1] if name.startswith('code_') else name
            a=answers[source,q['id']]
            row={k:a[k] for k in ['action','text','matches','syntax','ended','code','search']}
            row['header']=q['id'] in shapes[source]['missing_header']
            for j,k in enumerate(KINDS):
                m=source
                if name=='per_task':m=('find','write')[j]
                if name.startswith('code_') and k=='search':m='application'
                if m=='application':
                    row[k+'_ms']=controls[i][k+'_ns']/1e6
                    if k=='search':
                        row['action']=controls[i]['action']
                        row['search']=row['action']==reference[q['id']]
                else:
                    log=measures[m,k,i]
                    row[k+'_ms']=log['settled']
                    row[k+'_hash']=log['logits']
                    row[k+'_extra']=log['extra']+log['prefix']
                    row[k+'_first']=log['firstCall']
            item['replies'][name]=row
        rows.append(item)
    checks=summary['checks']
    events=(HERE/'receipts/amd/events.jsonl').read_bytes()
    journal=list(map(json.loads,events.splitlines()))
    isolation=[{k:e[k] for k in ('phase','kind','mode','logits','routes')} for e in journal
               if e['event']=='output' and e['phase']!='compare']
    data=dict(isolation=isolation,cases=rows,measures=summary['results'],proof=checks,
              events=sha256(events).hexdigest(),programs=DESIGNS)
    template=(HERE/'player.html').read_text()
    assert template.count('__RECEIPTS__')==1
    page=template.replace('__RECEIPTS__',json.dumps(data,ensure_ascii=True,separators=(',',':')).replace('<',r'\u003c'))
    out.mkdir(parents=True,exist_ok=True)
    (out/'skills.html').write_text(page)
    kit=out/'files'
    kit.mkdir(exist_ok=False)
    build(kit)
    for src in (HERE/'bind.mjs', HERE/'../step1/rivals.mjs', HERE/'../gpu/rank1.wgsl'):
        (kit/src.name).write_bytes(src.read_bytes())
    payload = {'files/'+p.name:p.read_bytes() for p in kit.iterdir()}
    for name in ('scores.json','answers.json','routes.json','costs.json','shape.json','requests.json','author.json',
                 'receipts/amd/events.jsonl','receipts/amd/monitor.jsonl','receipts/control.json',
                 'referee.py','plain.py','../../inkling_warp_v12/languages/semantics.py'):
        payload['evidence/'+Path(name).name]=(HERE/name).read_bytes()
    for name in ('TRIAL.md','RESULT.md','recount.py'):
        payload[name]=(HERE/name).read_bytes()
    payload['skills.html']=page.encode()
    payload['README.md']=(HERE/'KIT.md').read_bytes()
    payload['sha256.txt']=''.join(f'{sha256(b).hexdigest()}  {f}\n'
                                 for f,b in sorted(payload.items())).encode()
    with ZipFile(out/'skill-files.zip','x') as z:
        for name,b in sorted(payload.items()):
            info=ZipInfo(name)
            info.external_attr=0o100644 << 16
            z.writestr(info,b,compress_type=ZIP_DEFLATED)


if __name__=='__main__': create(Path(sys.argv[1]),Path(sys.argv[2]))
