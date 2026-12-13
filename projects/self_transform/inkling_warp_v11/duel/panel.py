"""Freeze all individually eligible development groups. This does not regrade either panel."""
from pathlib import Path
import json,math,sys,hashlib
import score,judge_facts
from make import rules as plain
from binding.make import rules as tagged
from binding.compare_verdict import compare

GROUPS=('solo-S2','binding-S2','solo-S4','binding-S4','binding-S1')
SITES=(17,23)
ARMS=('svd_lora','plain_lora')
SOURCE=Path(__file__).resolve().parent.parent
def read(file):
    return score.decode(file.read_text())

def controlled():
    dirs={'solo':SOURCE,'binding':SOURCE/'binding'}
    approved=set()
    originals={}
    for name,path in dirs.items():
        full=read(path/'data.json')
        frozen=read(path/'verdict.json')
        report=score.score(full,score.read_lines(path/'margins.jsonl'))
        compare(json.dumps(frozen),json.dumps(report))
        if report['eligible_to_train'] or not report['blind_locked']:raise ValueError('requires failed panels')
        approved.update(f'{name}-{t}' for t in score.TASKS if report['tasks'][t]['passed'])
        originals[name]=full
    if set(GROUPS)!=approved:raise ValueError('incomplete subgroups')
    return dirs,originals

def prepare():
    dirs,originals=controlled()
    model_input={}
    labels=[]
    controls=[]
    for group in GROUPS:
        name,t=group.split('-')
        path=dirs[name]
        rows=[r for r in originals[name] if r['task']==t]
        labels.extend({'group':group,**{k:r[k] for k in ('id','split','pair','gold')}} for r in rows)
        per_arm=list(score.read_lines(path/'margins.jsonl'))+list(score.read_lines(path/'text.jsonl'))
        if name=='binding':
            per_arm.extend(score.read_lines(path/'role.jsonl'))
            per_arm.extend(score.read_lines(path/'focus/margins.jsonl'))
        else:
            facts=list(score.read_lines(path/'facts/margins.jsonl'))
            ids={(r['id'],r['q']):r['margin'] for r in facts}
            for item in rows:
                if item['split']=='val':
                    uid=item['id']
                    logits=[ids[uid,i] for i in range(judge_facts.NQ[t])]
                    margin=judge_facts.signed_margin(t,logits)
                    assert margin!=0
                    per_arm.append(dict(id=uid,arm='facts',margin=float(margin)))
        valid={r['id'] for r in rows if r['split']=='val'}
        controls.extend(dict(group=group,**r) for r in per_arm if r['id'] in valid)
        pre={r['id']:r['margin'] for r in per_arm if r['arm']=='q16'}
        contract=(plain if name=='solo' else tagged)[t]
        fit=[{**{k:r[k] for k in ('id','pair','gold','text')},'base':pre[r['id']]} for r in rows if r['split']=='fit']
        val=[dict(id=r['id'],text=r['text']) for r in rows if r['split']=='val']
        assert len(val)==32 and len(fit)==48
        model_input[group]=dict(rule=contract,fit=fit,val=val)
    if len(controls)!=1312 or len(labels)!=400:raise ValueError('control count')
    return model_input,labels,controls

def write(folder):
    model_input,labels,controls=prepare()
    dump=lambda x:json.dumps(x,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
    (folder/'panels.json').write_text(dump(model_input))
    (folder/'manifest.json').write_text(dump(labels))
    (folder/'controls.jsonl').write_text(''.join(json.dumps(r,allow_nan=False)+'\n' for r in controls))

if __name__=='__main__':write(Path(sys.argv[1]))
