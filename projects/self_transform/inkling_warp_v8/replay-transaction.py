from recount import check,times,records,digest
import sys,json

before=records(sys.argv[1])
after=records(sys.argv[2])
assert before[-1]['type']==after[-1]['type']=='done'
assert before[0]['source']==digest('study.mjs') and after[0]['source']==digest('fused.mjs')
assert after[0]['start']==after[-1]['end']
ref=[e for e in before if e['type']=='switch']
events=[e for e in after if e['type']=='fused']
assert len(ref)==len(events)==100
def one(t):
    v,=[e for e in after if e['type']==t];return v
assert one('trace')['sha']==digest(sys.argv[1])
assert one('fusedComplete')['state']==one('quantized')['initial']
assert one('fusedComplete')['finalProbe']['scores']==one('direct')['qFull']['scores']
assert {p['id']:p['installed'] for p in before if p['type']=='packet'}=={p['id']:p['installed'] for p in after if p['type']=='packet'}
for i,(a,b) in enumerate(zip(ref,events)):
    assert i==a['idx']==b['idx'] and a['goal']==b['goal']
    assert not b['error'] and a['events'][-1]['state']==b['state']
    assert b['elapsed']>=b['verifiedMs']>=b['kernelMs']>0
result=dict(times=times([e['elapsed'] for e in events]),kernel=times([e['kernelMs'] for e in events]),
            verification=times([e['verifiedMs']-e['kernelMs'] for e in events]),
            by_destination=[times([r['elapsed'] for r in events[i::5]]) for i in range(5)],
            passed=all(e['elapsed']<20 for e in events))
print(json.dumps(result,indent=2))
