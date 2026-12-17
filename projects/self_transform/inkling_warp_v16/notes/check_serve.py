"""Recover every answer, resource total, repeated choice and probe in a 20-job trace."""
import argparse
from math import ceil
from pathlib import Path
from statistics import median
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from chronology import order, packed, digest
from verify import MODEL, CHAT, BANK, GIB, key, choice, sha, parse
from score import score, read
from paired import read_arm, compare
from records import check

ARM = {'isolated': 'own', 'examples': 'short', 'notes': 'note'}
BANK_ID = '185983deed5ef2078bf40d67b8f093a9035a500902f59240dec5d96d5e0d0847'
TARGET = '1392452e528024845404469fd1e5146e3b98a39c8767d1756b4b4f8bd3e23779'


def dist(rows):
    if not rows:
        return None
    assert min(rows) >= 0
    return dict(n=len(rows), total=sum(rows), median=median(rows),
                p95=sorted(rows)[ceil(len(rows)*0.95)-1], maximum=max(rows))


def inspect(out, packet, pins, truth=None, queues=None):
    check(out)
    p = read(packet)
    arm = p['arm']
    practice = p['mode'] == 'smoke'
    assert practice == (truth is None) == (queues is None)
    seq = int(not practice)
    assert pins.name == ARM[arm] + ('01' if practice else '02') + '.sha256'
    names = [line.split('  ') for line in pins.read_text().splitlines()]
    assert [k for h,k in names] == ['guard.mjs','inputs.json','worker/doppler/closure.sha256']
    assert all(sha(h) for h,k in names)
    pin, closure = names[1][0], names[2][0]
    assert digest(packet.read_bytes()) == pin
    count, n = (2,2) if practice else (20,160)
    cases, role, chat = p['cases'], p['role'], p['chat']
    assert len(cases) == n and len(p['work']) == count
    isolated = arm == 'isolated'
    g = p['grammar']['parts']
    logs, mon = parse(out/'events.jsonl'), parse(out/'monitor.jsonl')
    assert abs(logs[0]['at'] - mon[0]['at']) < 10000
    assert abs(logs[-1]['at'] - mon[-1]['at']) < 15000
    assert all(0 < b['at']-a['at'] < 15000 for a,b in zip(mon,mon[1:]))
    assert min(t['min'] for t in mon) > 32*GIB and max(t['peak'] for t in mon) > 0
    assert all(a['at'] <= b['at'] for a,b in zip(logs,logs[1:]))
    for e in logs:
        if 'peak' in e:
            assert 0 <= e['live'] <= e['peak'] <= 13*GIB
            assert e['avail'] > 32*GIB and e['gtt'] > 12*GIB
        if 'visits' in e:
            assert e['visits'] == 48*e['n'] and sha(e['routes'])
    events = iter(e for e in logs if e['event'] != 'progress')
    def take(name, **fields):
        e = next(events)
        assert e['event'] == name, (e['event'],name)
        for k,v in fields.items():
            assert e[k] == v, (name,k,e[k],v)
        return e
    def ticket(scope, ids):
        return key([scope,pin,MODEL,BANK_ID,key(ids)])
    def probes(phase):
        z = take('recall', phase=phase, arm='chat')['report']
        assert [choice(t,q['options']) for t,q in zip(z,p['recall'],strict=True)] == ['unit','local']
        return z

    take('setup', sequence=str(seq), input=pin, source=closure, model=MODEL,
         bankID=BANK_ID, backend='amd', streamed=False)
    take('loaded', resident=7835222016, staged=7835222016, bank=BANK)
    take('audit',phase='before',digest=BANK,bytes=7835222016)
    boot = take('pipeline')
    root = take('root', arm=arm, ticket=ticket(['job','chat'],chat),
                n=3000, history=CHAT, bytes=269910016)
    earlier = probes('old')
    role_ms = 0
    if not isolated:
        common = take('role', n=len(role), ticket=ticket(['job','role'], chat+role))
        assert sha(common['history'])
        role_ms = common['ms']
    prefix, records, cost, origins, sizes = {}, [], [], {}, []
    extra, trials = [], []
    tokens = 0
    overlap = 0
    for k,i in enumerate([*range(n),*range(count)]):
        again = k >= n
        request = cases[i]
        job = request['job']
        cold = job not in prefix
        assert cold == (k < count)
        if cold:
            payload = p['headers'][job]+p['work'][job]
            arm_input = role+payload if isolated else payload
            ids = role+payload if isolated else chat+role+payload
            prefix[job] = ticket([arm,job],ids)
            load = take('activation',job=job,ticket=prefix[job],n=len(arm_input),length=len(ids))
            assert sha(load['history']) and load['bytes'] > 0
            assert min(load[f] for f in ['initialize','read','save']) >= 0
            assert abs(load['initialize']+load['read']+load['save']-load['ms']) < 0.001
            saved = load['storage']
            assert saved['slots'] == len(prefix)+1+int(not isolated)
            assert saved['bufferBytes'] == saved['image']+saved['scratch']+saved['ids']
            sizes.append(saved)
            origins[job] = dict(history=load['history'],ms=load['ms'],read=load['read'],
                                save=load['save'],input=len(arm_input))
        length = len(request['message'])+len(g[0])+1+len(g[1])
        v = take('answer',i=i,job=job,cold=cold,repeat=again,n=length,
                 source=key(request),prefix=prefix[job])
        assert len(v['fields']) == 2 and sha(v['routes'])
        answer = ''.join(choice(t,['0','1']) for t in v['fields'])
        aid = 'a'+str(k+1)
        take('observed',attemptId=aid,threadId='private-consultation',participantId='local-owner',
             status='completed',modelIdentity='sha256:'+MODEL,adapterIdentities=[],error=None)
        z = take('settled',attemptId=aid,context=dict(i=i,repeat=again))
        assert 0 <= v['setup'] < v['first'] < v['elapsed'] <= z['wall']
        assert abs(v['first']+v['second']-v['elapsed']) < 0.001
        if cold:
            assert v['setup'] >= origins[job]['ms']
        if again:
            assert all(v[name] == records[i][name] for name in ('fields','prefix','routes','source'))
            extra.append(z['wall'])
        else:
            records.append(v)
            trials.append(answer)
            tokens += length
            overlap += v['before'] != v['after']
            cost.append(z['wall'])
    assert set(prefix) == set(p['origin']) == set(p['work'])
    take('repeated',count=count,storage=sizes[-1])
    assert probes('restored') == earlier
    restore = take('restored',history=CHAT)
    take('closed',attempts=n+count,seen=n+count,opens=1,closes=1)
    peak = None
    if not isolated:
        released = take('released')
        assert released['retained']['bufferBytes'] == released['retained']['slots'] == 0
        peak = released['peaks']
    take('audit',phase='after',digest=BANK,bytes=7835222016)
    end = take('complete')
    assert next(events,None) is None
    summary = dict(arm=arm,input=pin,source=closure,requests=n,repeat=count,job_prefixes=origins,
        boot_ms=boot['elapsed'],chat_ms=root['ms'],role_ms=role_ms,recovery_ms=restore['ms'],
        activation_ms=dist([o['ms'] for o in origins.values()]),recheck_ms=dist(extra),
        cold_ms=dist(cost[:count]),warm_ms=dist(cost[count:]),requests_ms=dist(cost),
        load_ms=dist([e['restore'] for e in records]),total_ms=end['elapsed'],service_active=overlap,
        cold_input=sum(x['input'] for x in origins.values()),decision_input=tokens,
        last_snapshot=sizes[-1],snapshot_peak=peak,device_peak=max(e.get('peak',0) for e in logs),
        sampled_rss=max(e.get('rss',0) for e in logs))
    if practice:
        return summary
    assert digest(truth.read_bytes()) == TARGET
    targets = read(truth)
    ordered = list(order())
    # The original scorer requires all 480 IDs. Padding is unscored and never observed by the model.
    predictions = {k:'00' for _,_,k in ordered[:320]}
    for (_,job,k),q,r in zip(ordered[320:],cases,trials,strict=True):
        assert job == q['job']
        predictions[k] = r
    summary['quality'] = score(targets,{arm:predictions})['arms'][arm]
    summary['answers'] = {k:predictions[k] for k in targets}
    summary['vs'] = {}
    for mode in ('plain','cache','retrieve'):
        original, _, _ = read_arm(queues,mode)
        for method in ('base','small'):
            summary['vs'][mode+'_'+method] = compare(original[method], predictions, targets)
    return summary


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser = argparse.ArgumentParser()
    for label in ('out','input','pins','save'):
        parser.add_argument(label,type=Path)
    parser.add_argument('--truth',type=Path)
    parser.add_argument('--queues',type=Path)
    args = parser.parse_args()
    d = inspect(args.out,args.input,args.pins,args.truth,args.queues)
    with args.save.open('xb') as out:
        out.write(packed(d))
    print(d['arm'],d.get('quality',{}).get('joint','practice'),d['requests_ms'],d['last_snapshot'])
