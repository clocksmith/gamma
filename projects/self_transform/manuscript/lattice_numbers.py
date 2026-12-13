"""Render the Q16 development comparison without any sealed inputs."""
from pathlib import Path
import json


def lattice_values():
    root=Path('../inkling_warp_v8')
    def data(name):
        return json.loads((root/(name+'.json')).read_text())
    d,primary,second,oracle=map(data,['development','metrics','transaction','oracle'])
    rows=[]
    tasks=['schema','policy','time','missing']
    for a,label in [('fp','Original'),('q','Q16'),('translation','Translation'),
                    ('rotation','With rotation'),('sineOnly','With sine'),('sine','With both'),
                    ('lora','Rank-one adapter'),('retrieve','Four examples')]:
        values=[d['per_task'][t][a]['correct'] for t in tasks]
        values.extend(d['totals'][a][key] for key in ['complete_pairs','retained'])
        rows.append(' & '.join([label,*map(str,values)])+r' \\')
    ceiling=sum(r['perfect_per_item'] for r in oracle.values())
    assert ceiling==d['totals']['sine']['correct']==27
    assert oracle['missing']['possible_corrections']==['missing-7-1']
    assert oracle['missing']['adapter_only']==['missing-5-1']
    assert not any(d['sine_corrections_missed_by_translation_and_rotation'].values())
    assert not data('screen')['eligible'] and not primary['step_pass']
    assert primary['primitive']['n']==200 and primary['transition']['n']==100
    cost=second['times']
    return dict(clRows='\n'.join(rows),clRowBytes=f"{primary['quantization']['rowBytes']:,}",
                clRowTime=f"{primary['quantization']['repeatMs']:.2f}",
                clWorkspace=f"{primary['workspace']/1e6:.1f}",clParity=20,
                clStep=f"{primary['transition']['median']:.2f}",clCeiling=ceiling,
                clFused=f"{cost['median']:.2f}",clMax=f"{cost['maximum']:.2f}",clUnder=cost['under20'])
