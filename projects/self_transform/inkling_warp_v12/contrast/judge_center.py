"""Independent development accounting. Requires only saved scores, trained adapter packets and IDs."""
from pathlib import Path
import json,sys,math
from joint12 import triggers,IDENTITY
from judge_service import read,require,key,unpack,evaluate,judge,TASK

PROMPT='9d931e1664f3ff2ca76f6832b1dbbb155ea7a90de651a86e20091fed2d0e6b7a'


def compare(old,new,assets):
    old=Path(old)
    new=Path(new)
    a=judge(old,assets)
    r=a['arms']
    begin=read(new/'start.json')
    final=read(new/'final.json')
    other=read(old/'start.json')
    b=read(old/'base.json')
    require(begin['root']==other['root']==final['sha'],'base bytes')
    require(begin['probe']['sha']==other['probe']['sha']==final['logit_sha'],'factual parity')
    require(begin['replay']==b['dev']['sha'],'raw parity')
    require(begin['control']==other['control'],'prompts')
    edges=triggers(a)
    admit=read(new/'eligibility.json')
    require(admit==dict(cause=edges,fit=any(edges.values()),objective=IDENTITY),'branch')
    cards=read(new/'labels.json')
    n=cards['text']
    require(n['sha']==PROMPT and n['ids']==other['control']['ids'] and
            len(n['lengths'])==64 and min(n['lengths'])>0 and max(n['lengths'])<512,'prompt')
    parts=read(Path(assets)/'manifest12.json')['parts']
    original=unpack(parts,b['dev'])
    outcome=evaluate(parts,unpack(parts,cards['dev']),original,cards['dev'])
    require(outcome['cost']['context']==sum(n['lengths']),'context cost')
    h=outcome['joint']['hit']
    score=r['shots']['joint']['hit']
    rule=r['rule']['joint']['hit']
    quality=dict(result=outcome,bytes=n['utf8'],tokens=n['context'],delta_rule=h-rule,
                 delta_shots=h-score,sensitive=h>=score+16 and h>=rule-2,beats_rule=h>rule)
    ref=dict(cause=edges,fit=admit['fit'],labels=quality,session=final,previous=key(a))
    if not admit['fit']:
        require(not list(new.glob('*-fit.json')),'unexpected learned arm')
        return ref
    for name in ('external','rule','shots','base'):
        require((old/(name+'.json')).read_bytes()==(new/(name+'.json')).read_bytes(),'reference copy')
    z=judge(new,assets)
    per_model={}
    for arm in ('float','byte'):
        summary={}
        for role in (*TASK,'joint'):
            name=arm+'-'+role
            v=z['arms'][name]
            summary[role]=dict(hit=v[role]['hit'],delta=v[role]['hit']-r[name][role]['hit'],
                               lost_facts=v['retention']['lost'])
            if role not in TASK:continue
            meta=read(new/(role+'-initial.json'))['target']
            fit=read(new/(name+'-fit.json'))
            require(fit['objective']==IDENTITY and fit['reference']==meta,'centered')
            require(meta['baseline']==b[role]['sha'] and meta['case_order']==key(b[role]['ids'])
                    and len(bytes.fromhex(meta['target_sha']))==32 and meta['bytes']==1024,'training records')
            fees=math.fsum(t[k] for t in b[role]['logs'] for k in ('model_s','head_s','paths_s'))
            require(abs(fees-meta['forward_s'])<1e-5,'reference forward')
            summary[role].update(fitting=v['fit']['hit'],reference_seconds=fees,
                        charged_s=v['training']['charged_s']+meta['forward_s'],
                        threshold=v[role]['hit']>=48 and v[role]['net']>=12 and len(v['retention']['lost'])<=1)
        per_model[arm]=summary
    full=per_model['float']['joint']
    advance=len(z['admitted'])==2 and full['hit']>=48 and full['delta']>=5 and not full['lost_facts']
    ref.update(arms=per_model,admitted=z['admitted'],improved=advance,result=key(z))
    return ref


if __name__=='__main__':
    print(json.dumps(compare(*sys.argv[1:]),indent=1,sort_keys=True,allow_nan=False))
