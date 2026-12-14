"""Independent record-only arithmetic and equality checks."""
from pathlib import Path
import sys,json,statistics,hashlib
from audit_functions import read,goals,need,SITE
from judge_hybrid import status


def report(out,root):
    r=lambda s:read(out/(s+'.json'))
    first,last=r('opening'),r('closing')
    setup=first['setup']
    need(first['whole']==read(root/'precision-run/open.json')['model'] and
         last['remaining']==first['other'] and setup['expired']==9 and setup['backup']==0,'release')
    tr=last['transfers']
    need(tr['bound']['opening']==tr['end']['closing']==SITE and not tr['end']['unhandled'],'device checks')
    need(sum(a['bytes'] for a in tr['provision'])==setup['words']*4==84934656 and tr['bound']['returnBytes']==100,'scope')
    need(first['approval']['backend']==tr['ready']['backend'],'device')
    prior=json.loads((root/'precision/observed.jsonl').read_text().splitlines()[-1])
    names=setup['digests']['names']
    reference=setup['digests']['roots']
    codes={k:hashlib.sha256((root/'functions-run'/(s+'.bin')).read_bytes()).hexdigest()
           for k,s in zip('ABC',['sibling','cross','real'],strict=True)}
    visits=['','A','AB','ABC','BC','C','','BC','']
    last_name=''
    history={}
    timing=[]
    elapsed=[]
    for i,name in enumerate(visits):
        step=r(f'step-{i}')
        need(step['state']==name and [a[0] for a in step['calls']]==[11,17,11,17,11,17,23]*2,'state and calls')
        need(names[name]=='.'.join(codes[k] for k in name),'packet identity')
        expected=prior['singles'][name]['install']['sha'] if name else SITE
        need(expected==setup['digests']['flat'][name],'same C images')
        trace=step['complete'],step['facts']['raw_sha']
        need(history.setdefault(name,trace)==trace,'repeat')
        if i:
            m=step['move']
            need((last_name,name,name,0)==(m['before'],m['attempt'],m['after'],m['code']) and
                 m['trees']==reference[names[name]] and m['current']==names[name],'verified destination')
            timing.append(m['total_ms'])
            elapsed.append(m['seconds']*1000)
        last_name=name
    dev=read(root/'functions.json')['dev']['base']
    act=r('A')
    scores=r('A-scored')
    summary=goals('A',act,scores,dev)
    need(tr['projections']==14*len(visits)+act['calls'] and act['work']['first_logits']==history['A'][0],'projection calls')
    def equal(q):
        return sum(q[k]['sha']==v['sha'] for k,v in scores.items())
    other=root/'precision-run'
    tc=read(other/'A-reverse-scored.json')
    same=act['work']['output_ids']==read(other/'A-reverse.json')['work']['output_ids']
    need(same==(equal(tc)==8),'per-function equality')
    current=r('step-1')['facts']
    host=read(other/'A-results.json')['panels']['reverse']['facts']
    fidelity=status(host,current)
    old=read(root/'hybrid-run/sibling.json')
    answer=status(old['facts'],current)
    verdict=bool(same and not fidelity['answer_changed'] and not fidelity['first_changed'] and
                 fidelity['absolute']<.001 and len(summary['correct'])==8)
    return dict(passed=verdict,backend=tr['ready']['backend'],cpu_functions_equal=equal(tc),
        all_tokens=same,emitted=act['work']['emitted'],correct=len(summary['correct']),fact_comparison=fidelity,
        old_device_comparison=answer,old_ids=old['work']['output_ids']==act['work']['output_ids'],
        transitions=len(timing),ms_median=statistics.median(elapsed),ms_max=max(elapsed),
        inside_median=statistics.median(timing),register_s=setup['digests']['seconds'],
        elapsed_s=last['elapsed'],words=setup['words'],full=first['whole'],other=last['remaining'],flat=SITE,
        projections=tr['projections'],pipe=tr['to_worker']+tr['from_worker'],extra=tr['bound']['resident'],
        workspace=tr['ready']['workspace'],references=tr['bound']['refs'],peak=last['peak_kib'])


if __name__=='__main__':print(json.dumps(report(*map(Path,sys.argv[1:])),sort_keys=True,indent=1))
