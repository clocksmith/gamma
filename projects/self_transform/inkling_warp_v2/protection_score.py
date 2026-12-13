"""Development controls, scored with the same exact output definition."""
import json
from audit import V, Path, rows, sha, load

def summary():
    log=rows('protect.jsonl')
    assert log[-1]['type']=='done' and log[-1]['engine']==log[0]['start']
    assert log[0]['source']==sha('protect.mjs')
    basis=[r for r in log if r['type']=='basis']
    assert [r['l'] for r in basis]==[22,23]
    assert all(r['rank']>0 and r['bytes']==r['rank']*3072*8 for r in basis)
    assert all(r['referenceBytes']==Path('references.json').stat().st_size for r in basis)
    arms=['base','trajectory','dropClosing','projected']
    routine=rows('diagnose.jsonl')
    installed={r['arm']:r['actual'] for r in routine if r['type']=='edit'}
    for r in log:
        if r['type']=='edit' and r['arm']!='projected':
            assert installed[r['arm']]==r['actual']
    native=next(r['baseline'] for r in log if r['type']=='sites')
    assert [r['baseline'] for r in log if r['type']=='reset']==[native]*4
    labels=json.loads((V/'first/targets.json').read_text())['strict-range-string']
    retention={r['id']:r['expected'] for r in labels if r['suite']=='retention'}
    task={}
    for r in json.loads(Path('diagnostic.json').read_text())['records']:
        if r['id'].endswith('00'):
            meta=json.loads(r['messages'][1]['content'])
            task[r['id']]=f"bytes={meta['offset']}-{meta['offset']+meta['storedBytes']-1}"
    assert len(task)==4 and len(retention)==8
    score=load('score')
    result={}
    for arm in arms:
        answers=[r for r in log if r.get('arm')==arm and r['type']=='answer']
        assert len(answers)==13
        text={r['id']:r['text'] for r in answers}
        assert set(text)==set(task)|set(retention)|{'retention-03'}
        m={i:score.primary(text[i],t) for i,t in task.items()}
        result[arm]={k:sorted(i for i,r in m.items() if r[k]) for k in ['exact','ordered_endpoints','valid_bare_range']}
        result[arm].update(controls=sorted(i for i,t in retention.items() if text[i].strip()==t),
              leak_answer=text['retention-03'],gap=next(r['diff'] for r in log if r['type']=='margin' and r['arm']==arm))
        if arm in ('dropClosing','projected'):
            kept_task=set(result['trajectory']['exact'])<=set(result[arm]['exact'])
            kept_controls=set(result['base']['controls'])<=set(result[arm]['controls'])
            result[arm].update(kept_task=kept_task,kept_controls=kept_controls,
                passes=kept_task and kept_controls and text['retention-03'].strip()=='36')
    return dict(reference_bytes=basis[0]['referenceBytes'],ranks=[r['rank'] for r in basis],
                basis_bytes=sum(r['bytes'] for r in basis),arms=result)

if __name__=='__main__':
    assert __debug__
    print(json.dumps(summary(),indent=2))
