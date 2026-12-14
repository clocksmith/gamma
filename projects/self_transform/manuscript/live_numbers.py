"""Read the retry comparison and separate full-model representation audit."""
import json
from pathlib import Path
B=Path('../inkling_warp_v11')

def get(s):
    return json.loads((B/s).read_bytes())

def live_values():
    original=get('loop_decision/observed/verdict.json')
    extra=get('loop_decision/conditional.json')
    assert get('loop_decision/template.json')['verified']==24
    assert not original['tests']['positive']
    rows=[]
    def retry(z,w):
        rows.append(f"{z} & {w['correct']} & {w['complete']} & {len(w['false_retries'])}"
                    f" & {len(w['missed_progress'])} "+r"\\")
    for k,name,think in (('base','Base',21),('teacher','Full adapter',24)):
        a=original['arms'][k]
        assert len(a['ordered'])==12 and extra[k]['first']['200008']==think
        assert a['exact']['correct']==24-think
        retry(name,a['exact'])
    assert original['controls']['status_field']['correct']==24
    rows.append(r'\midrule')
    for k,name,m in (('base','Restricted base',0),('teacher','Restricted adapter',6)):
        record=extra[k]['suffix']
        assert (record['correct'],record['complete'],len(record['missed_progress']),
                len(record['false_retries']))==(18,6,m,6-m)
        retry(name,record)
    assert extra['teacher']['choices']['correct']==19
    assert set(extra['teacher']['choices']['hits'])-set(extra['teacher']['suffix']['hits'])=={'09b'}
    out={'loopRows':'\n'.join(rows)}
    live=get('native_live/observed/verdict.json')
    periods=[]
    tests=[]
    programs=live['programs']
    assert set(programs)=={'merge','binary64','phase16'}
    assert not live['tests']['positive'] and not live['tests']['phase_only']
    assert all(live['tests']['faithful'].values())
    assert original['arms']['base']['exact']['correct']==3
    assert live['decisions']['base']['exact']['correct']==2
    assert sum(x for x in extra['teacher']['first'].values())==24
    for k,title in [('base','Base'),('unmerged','Unmerged'),('merge','Ordinary'),
                    ('binary64','Binary'),('phase16','Quarter turns')]:
        v=live['decisions'][k]
        e=v['merge']
        if k in programs:
            a=programs[k]
            periods.append(f"{title} & {a['install_s']:.2f} & {a['undo_s']:.2f} & "
                           f"{a['resident_recovery']:,} & {a.get('changes',0):,} "+r"\\")
        tests.append(' & '.join([title,str(v['exact']['correct']),str(v['factual']['correct'])]+
                     [str(len(e[f])) for f in ('first','later','fact_winners','fact_decisions')]) + r' \\')
        if k in ('binary64','phase16'):
            assert live['tests']['faithful'][k]==e['faithful']
            out['live'+k]=f"{v['logits']['max_abs']:.4f}"
    out.update(liveCompute='\n'.join(periods),liveAnswers='\n'.join(tests),
               livePeak=f"{live['peak']/2**30:.2f}",liveWall=f"{live['elapsed']/60:.1f}")
    return out
