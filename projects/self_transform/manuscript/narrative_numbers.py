"""Tie the narrative screen and the earlier fit audit to the study receipts."""
from pathlib import Path
import json

def narrative_values():
    root=Path('../inkling_warp_v11')
    def read(name):
        return json.loads((root/(name+'.json')).read_text())
    audit=read('archive/summary')
    for r in audit.values():
        assert r['correct']==4 and len(r['validation_only_rules'])==4
    losses=[f"{audit[k]['after_step3']:.3f}" for k in ['intake','appeal','release']]
    enrollment=read('verdict')
    facts=read('facts/verdict')
    geometry=read('geometry/results')
    assert enrollment['blind_locked'] and facts['blind_locked']
    rows=[]
    for k,label in zip(['S1','S2','S3','S4'],['Disagreement','Exactly two','Permission','Amendments']):
        r=enrollment['tasks'][k]
        u=facts['tasks'][k]
        a=r['arms']['q16']
        values=[geometry[k]['complete']['max'],a['ordered'],a['increasing_ceiling'],
                a['complete_pairs'],r['max_icl_complete'],u['hard']['complete_pairs']]
        assert u['baselines']['q16']['complete_pairs']==a['complete_pairs']
        rows.append(label+' & '+' & '.join(map(str,values))+r' \\')
    def count(arm,key):
        return sum(r['arms'][arm][key] for r in enrollment['tasks'].values())
    def fact(key):
        return sum(r[key] for r in facts['tasks'].values())
    subjects=read('binding/verdict')
    accounts=read('binding/account')['tasks']
    tags=read('binding/focus/results')
    assert subjects['blind_locked'] and not subjects['eligible_to_train']
    assert tags['blind_locked'] and not tags['role_test_passed']
    def complete(a):
        return sum(q[a]['complete_pairs'] for q in accounts.values())
    raw=complete('q16')
    assert raw==sum(q['focused']['complete_pairs'] for q in tags['tasks'].values())
    permission=subjects['tasks']['S3']['arms']['icl8']
    assert permission['complete_pairs']>10 and permission['correct']>26
    return dict(subjectPairs=raw,subjectRole=complete('role_contrast'),
                subjectText=complete('contrast'),subjectPermission=permission['correct'],
                actualLoss=', '.join(losses[:-1])+' and '+losses[-1],narrativeRows='\n'.join(rows),
                exactFacts=facts['tasks']['S2']['hard']['complete_pairs'],
                amendFacts=facts['tasks']['S4']['all_facts_correct'],
                amendCorrect=facts['tasks']['S4']['hard']['correct'],
                narrativeDirect=count('q16','correct'),narrativeComplete=count('q16','complete_pairs'),
                narrativeFacts=sum(r['hard']['correct'] for r in facts['tasks'].values()),
                narrativeFactsPairs=sum(r['hard']['complete_pairs'] for r in facts['tasks'].values()),
                narrativeEight=count('icl8','complete_pairs'),narrativeLucky=fact('erroneous_facts_correct_decision'),narrativePlus=facts['tasks_with_plus_3'])
