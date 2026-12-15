"""Mars-side checks on private ST13-C development records. Export no requests or completions."""
from hashlib import sha256
import json
from pathlib import Path
import runpy
import sys

HERE = Path(__file__).resolve().parent
GRADER = HERE.parent/'inkling_warp_v13/st13c/grade_st13c.py'
ARMS = ('base','4shot','lora_r1_i8','lora_r4_2b','lora_r32_fp32')
DEV = 'a6efeae8bb4ab7ab360cf71c25367c471fbae24b20f7a227bfde1ec7a151a020'
WORKER = 'ff7b424a2898c7610954a0a2b058e14cc1c9c20122385dd510ddf07110c67536'


def require(test):
    if not test:
        raise ValueError('audit failed')


def digest(file):
    return sha256(file.read_bytes()).hexdigest()


def measure(cases,keys,names,answers):
    ids = {m:[] for m in ('valid','intent','values','suffix','exact')}
    for i,k in enumerate(cases):
        answer = answers[k].strip()
        fields = answer.split('|')
        parts = [a.partition('=') for a in fields[1:]]
        goal = keys[k]['answer'].split('|')
        tests = [fields[0] in names, fields[0]==goal[0],
                 all(a and b for a,b,c in parts) and
                 [c for a,b,c in parts]==[p[1] for p in keys[k]['meta']['slots']],
                 fields[1:]==goal[1:], answer==keys[k]['answer']]
        for key,matched in zip(ids,tests,strict=True):
            if matched:
                ids[key].append(i)
    require(set(ids['exact'])==set(ids['intent']) & set(ids['suffix']))
    return dict(counts={k:len(v) for k,v in ids.items()}, rows=ids)


def archive(folder):
    require(digest(GRADER)=='d6771edab0fdf49609415196444ebdec4e51a7ad99df7f68aca0eea85b46512e')
    grade = runpy.run_path(str(GRADER))['grade_one']
    inputs = folder/'st13c-worker-inputs.json'
    gold = folder/'st13c-dev-keys.json'
    require(digest(gold)==DEV and digest(inputs)==WORKER)
    doc = json.loads(inputs.read_bytes())
    keys = json.loads(gold.read_bytes())
    train = [r['answer'].split('|') for r in doc['fit'] if r['skill']=='massive_disjoint']
    names = {r[0] for r in train}
    slots = {p.partition('=')[0] for r in train for p in r[1:]}
    cases = [r['case'] for r in doc['dev'] if r['skill']=='massive_disjoint']
    order = [r['case'] for r in doc['dev']]
    require(len(cases)==32 and len(set(order))==len(order)==len(keys)==128 and set(order)==keys.keys())
    report,success,raw = {},{},{}
    for arm in ARMS:
        file = lambda kind: folder/'results-dev'/f'{arm}-{kind}.json'
        predictions, ids, summary = [json.loads(file(k).read_bytes()) for k in ('preds','ids','summary')]
        require(predictions.keys()==keys.keys()==ids.keys())
        require(sha256(json.dumps(ids,separators=(',',':'),sort_keys=True).encode()).hexdigest()==summary['gen_sha'])
        success[arm] = {i for i,k in enumerate(order) if grade(keys[k]['skill'],predictions[k],keys[k])}
        raw[arm] = [ids[k] for k in cases]
        report[arm] = dict(passed=sorted(success[arm]), exact=len(success[arm]),
                            model_effect=summary['retention']['sha'], ids=summary['gen_sha'],
                            hashes={k:digest(file(k)) for k in ('preds','ids','summary')},
                            calls=measure(cases,keys,names,predictions))
    a,b = success['lora_r4_2b'],success['lora_r32_fp32']
    old = dict(arms=report, both=len(a&b), only4=len(a-b), only32=len(b-a), neither=128-len(a|b),
               oracle=len(set.union(*success.values())), names=len(names), slots=len(slots),
               slot_coverage=sum({s for s,_ in keys[k]['meta']['slots']} <= slots for k in cases))
    return old,cases,keys,names,raw


def check_run(folder, reference, cases, keys, names, raw):
    events = [json.loads(s) for s in (folder/'events.jsonl').read_text().splitlines()]
    require(events[-1]['event']=='complete')
    out = {}
    for arm in ('base','lora_r4_2b','lora_r32_fp32'):
        active, = [r for r in events if r.get('event')=='active' and r.get('arm')==arm]
        require(active['sha']==reference['arms'][arm]['model_effect'])
        stats = {}
        for view in ('original','intents','slots','both'):
            path = folder/f'{arm}-{view}.json'
            receipt, = [q for q in events if q.get('event')=='result' and q['arm']==arm and q['condition']==view]
            require(receipt['sha']==digest(path))
            v = json.loads(path.read_bytes())
            answers = {k:row['text'] for k,row in zip(cases,v,strict=True)}
            result = measure(cases,keys,names,answers)
            result['ended'] = sum(r['ids'][-1]==200010 for r in v)
            result['digest'] = receipt['sha']
            if view=='original':
                result['changed_tokens_cases'] = [i for i,r in enumerate(v) if r['ids']!=raw[arm][i]]
                old = set(result['rows']['exact'])
            now = set(result['rows']['exact'])
            result.update(gained=sorted(now-old), lost=sorted(old-now))
            stats[view] = result
        out[arm] = stats
    return out


if __name__=='__main__':
    old,cases,keys,names,raw = archive(Path(sys.argv[1]))
    result = dict(archive=old)
    if len(sys.argv)==3:
        result['replay'] = check_run(Path(sys.argv[2]),old,cases,keys,names,raw)
    print(json.dumps(result,sort_keys=True,separators=(',',':')))
