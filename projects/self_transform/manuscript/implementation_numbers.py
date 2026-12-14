"""Separate numerical reach, answer changes and the effect of composing functions."""
from contrast_numbers import get
from fractions import Fraction
import math


def local_experiment():
    q=get('punctuation/cue-score.json')
    prev=get('generation/functions-run/closing.json')
    assert q['root']==prev['root'] and q['whole']==prev['whole']
    assert len(q['cases'])==q['precursor_match']==8 and q['peeled']==['paddle']
    assert all(a['exact'] and not a['disagreements'] for a in q['cases'].values())
    v=q['cases']['paddle']
    g=v['gaps']
    order=('no-both','no-wave','no-spin','L0','P','C','U')
    assert [v['top'][label] for label in order]==[25,25,25,11,11,11,11]
    assert g['L0']==g['no-wave']+g['no-spin']-g['no-both']
    assert g['C']==g['sibling'] and v['composition']==g['C']-g['P'] and v['downstream']==g['P']-g['L0']
    route=get('generation/trace.json')
    assert route['program']==[-64,-128,14,1,-2700,-2880]
    assert route['apply'][-2::-1]==route['undo']
    return dict(gsMargins=' & '.join(f'{g[t]:+.5f}' for t in order),
                gsDown=f"{v['downstream']:+.5f}",gsJoin=f"{v['composition']:+.5f}")


def source_domain():
    code=get('residues/codes.json')
    a=code['bound']
    assert a['positive']==13184 and a['negative']==13185 and a['max_slot']==14174
    optimum=Fraction(14174)-Fraction(255,2)
    assert Fraction(a['ordered_fine_ticks'])==optimum
    assert optimum < Fraction(a['reverse_fine_ticks']) < optimum*Fraction(101,100)
    assert [x['accepted'] for x in code['domain']]==[4607,6399,32768,32768]
    d=get('residues/outcome.json')
    assert d['numerical_gate'] and d['moves']==84 and d['original']==get('generation/functions-run/closing.json')['root']
    methods=('ordinary','fine','ordered','reverse')
    assert [d['results'][x]['ineligible'] for x in methods]==[10444,74,0,0]
    lines=[]
    for label,key in (('Fitted turn, waves and shift','A'),('Fitted two-bit adapter','Q')):
        q=[d['results'][m]['single'][key] for m in methods]
        assert all(x['dropped']==0 for x in q[2:])
        assert q[0]['relative']>10*q[3]['relative'] and q[1]['relative']>2*q[3]['relative']
        lines.append(label+' & '+' & '.join(f"{x['relative']*100:.5f}" for x in q)+r' \\')
    assert d['results']['ordinary']['single']['A']['dropped']==13852
    return dict(gsEncoding='\n'.join(lines))
