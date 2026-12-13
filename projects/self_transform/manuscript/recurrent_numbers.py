"""Generate the two recurrent screens from the pinned scorer outputs."""
from pathlib import Path
import json

def recurrent_values():
    root=Path('../inkling_warp_v10')
    def read(p):
        return json.loads((root/(p+'.json')).read_text())
    v=read('verdict')
    o=read('ordering')
    c=read('cp01/verdict')
    assert not v['pass_all_four'] and not c['eligible_to_train'] and c['blind_locked']
    assert sum(r['base']['yes'] for r in o.values())==64
    def total(arm,k):
        return sum(r[arm][k] for r in o.values())
    def correct(arm):
        return sum(r['arms'][arm]['correct'] for r in v['tasks'].values())
    assert all(r['explicit_rule']['correct']==16 for r in v['tasks'].values())
    assert total('base','max_complete')==total('rank4','max_complete')
    assert total('rank4','complete')==2 and total('base','complete')==0
    lines=[]
    for name,row in zip(['Reports','Missing facts','Event order','Quorum'],[c['tasks'][k] for k in ('S1','S2','S3','S4')]):
        cells=[str(row['arms'][k]['correct']) for k in ('fp16','q16','q16_offset','heuristic')]
        cells.append(str(row['arms']['q16']['complete_pairs']))
        lines.append(' & '.join([name]+cells)+r' \\')
    prior=read('cp01/prior')
    assert all(v['fit_positive_count']==v['inverted_positive_count']==16 for v in prior.values())
    def count(k,a):
        return sum(x['arms'][k][a] for x in c['tasks'].values())
    return dict(rawSecond=count('q16','correct'),shiftSecond=count('q16_offset','correct'),
                rawPairs=count('q16','complete_pairs'),shiftPairs=count('q16_offset','complete_pairs'),
                recurBase=correct('base'),recurTrained=correct('rank4'),recurFour=correct('icl4'),recurEight=correct('icl8'),
                recurOrderedBase=total('base','ordered'),orderedTrained=total('rank4','ordered'),
                cutoffLimit=total('base','max_complete'),secondScreenRows='\n'.join(lines))
