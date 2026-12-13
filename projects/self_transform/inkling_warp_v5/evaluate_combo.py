"""After the answer log is committed, reconstruct stacks and score complete responses."""
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import sys

from score_combo import parse, score


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def read(p):
    return parse(Path(p).read_text())


def stream(p):
    return list(map(parse,Path(p).read_text().splitlines()))


def validate(paths):
    runs=[stream(p) for p in paths]
    for run in runs:
        assert run[0]['source']==sha('combine.mjs')
    complete=runs[-1]
    assert complete[0]['start']==complete[-1]['end'] and complete[-1]['type']=='done'
    selected=[x for r in runs for x in r]
    ref=stream('a2.jsonl')
    dictionary=next(r for r in ref if r['type']=='dictionary')
    assert all(r['base']==ref[2]['base'] for r in selected if r['type']=='setup')
    assert all(r['hex']==dictionary['hex'] and r['before']==dictionary['before']
               for r in selected if r['type']=='dictionary')
    swaps=[r for r in complete if r['type']=='swap']
    assert [r['after'] for r in swaps]==[r['after'] for r in ref if r['type']=='swap']
    moves=[r for r in complete if r['type']=='move']
    assert [r['label'] for r in moves]==['both','base','serializer','base']
    assert moves[0]['hashes']==moves[2]['hashes']
    assert hashlib.sha256(json.dumps(moves[0]['hashes'],separators=(',',':')).encode()).hexdigest() == (
        Path('../inkling_warp_v4/lift.sha').read_text().strip())
    assert [s['undo'] for s in swaps]==[False,True]
    assert swaps[0]['at'] <= moves[0]['at'] <= swaps[1]['at'] <= moves[1]['at']
    for x in complete:
        if x['type']=='answer' and x['arm'] in ['joint','both-output','both-decision']:
            assert moves[0]['at']<=x['at']<=swaps[1]['at']
    assert len([r for r in complete if r['type']=='dictionary'])==1
    assert moves[1]['hashes']==moves[3]['hashes']==ref[2]['base']
    assert all(r['sign']==(-1)**i for i,r in enumerate(moves))
    a={}
    for r in selected:
        if r['type']=='answer':
            k=(r['id'],r['arm'])
            assert k not in a and r['promptTokens']+64<=512
            a[k]=r
    reset=next(r for r in complete if r['type']=='reset')
    assert reset['text']==a[(reset['id'],'base')]['text']
    return a,complete,selected


def calculate(paths):
    answers,final,all_events=validate(paths)
    rows=read('prompts.json')
    fit=read('inputs.json')['fit']
    labels={}
    for x in fit:
        tag=parse(x['messages'][1]['content'])['source']
        assert labels.setdefault(tag,x['label'])==x['label']
    actual=defaultdict(dict)
    bills=defaultdict(list)
    def add(i,arm,*parts):
        trace=[answers[i,k] for k in parts]
        bills[arm].extend(trace)
        actual[arm][i]=trace[-1]['text']
    for r in rows:
        i,v=r['id'],r['record']
        actual['lookup'][i]=('NO' if labels[v['source']]=='NO' else
            json.dumps('bytes=%d-%d'%(v['offset'],v['offset']+v['storedBytes']-1)))
        for arm in ['base','joint','prompted','rewrite','lora']:
            add(i,arm,arm)
        for arm in ['both','text']:
            action=answers[i,arm+'-decision']['text'].strip()
            parts=[arm+'-decision']
            if action=='YES': parts.append(arm+'-output')
            add(i,arm,*parts)
        raw=actual['text'][i]
        nums=re.findall('[0-9]+',raw)
        actual['formatted'][i]=json.dumps('bytes='+nums[0]+'-'+nums[1]) if len(nums)>=2 else raw
    assert len(answers)==sum(len(v) for v in bills.values())
    gold=read('gold.json')
    def scored(arm):
        records=[dict(id=i,arm=k,text=t) for k in ['base','joint','rewrite','prompted','lookup']
                 for i,t in actual[arm if k=='joint' else k].items()]
        return score(gold,records)['arms']
    counts=scored('joint')
    for arm in ('lora','both','text','formatted'):
        counts[arm]=scored(arm)['joint']
    costs={k:dict(requests=len(v),tokens=sum(r['promptTokens'] for r in v),
                  generate_ms=round(sum(r['ms'] for r in v),3)) for k,v in bills.items()}
    cache=[r.get('cache') for r in bills['prompted'] if r.get('cache')]
    switches=[{k:r[k] for k in ['type','label','ms','verifiedMs','undo','bytes','prepareMs'] if k in r}
              for r in final if r['type'] in ['dictionary','move','swap','activate','adapter','prepare','detach']]
    gates={}
    for arm,comp in [('joint',['rewrite']),('both',['text','formatted'])]:
        s=counts[arm]
        gates[arm]=s['net_correct_pairs']>=3 and s['refusal_misses']==0 and all(
            s['correct']>=counts[a]['correct'] and s['both_correct_pairs']>=counts[a]['both_correct_pairs']
            for a in comp)
    expected={r['id']:r['expected'] for r in gold}
    assert expected==actual['lookup']
    paired={r['id']:r['pair'] for r in gold}
    signatures=defaultdict(list)
    for r in rows:
        rec=r['record']
        assert paired[r['id']]==r['pair']
        signatures[r['pair']].append((rec['offset'],rec['storedBytes'],rec['source']))
    assert len(signatures)==6
    for group in signatures.values():
        assert len(group)==2 and group[0][:2]==group[1][:2]
        assert {v[2] for v in group}==set(labels)
    correct_ids={arm:sorted(i for i,t in records.items() if t.strip()==expected[i])
                 for arm,records in actual.items()}
    assert all(len(ids)==counts[arm]['correct'] for arm,ids in correct_ids.items())
    return dict(correct_ids=correct_ids,arms=counts,development_gates=gates,costs=costs,switches=switches,
                cache=dict(hits=sum(c['reusedTokens']>0 for c in cache),
                           reused=sum(c['reusedTokens'] for c in cache),
                           peak_bytes=max((c['allocatedBytes'] for c in cache),default=None)),
                peak_process_KiB=final[-1]['peakKiB'],answers=len(answers),
                launch_count=sum(r['type']=='open' for r in all_events))


if __name__=='__main__':
    print(json.dumps(calculate(sys.argv[1:]),indent=2))
