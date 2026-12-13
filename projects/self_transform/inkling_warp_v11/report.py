"""Rebuild the development tables without calling the model."""
import json
from pathlib import Path
def read(n):return json.loads(Path(n+'.json').read_text())
v=read('verdict')
a=read('account')
tasks=list(v['tasks'])
names=['Disagreement','Exactly two','Permission','Amendments']
arms={'fp16':'FP16 sites','q16':'Q16 sites','q16_intercept':'Q16 + fit offset','icl4':'Four examples','icl8':'Eight examples','ridge':'Text ridge','contrast':'Paired text ridge'}
if 'role_ridge' in a['tasks']['S1']:
    arms.update(role_ridge='Role tags + text ridge',role_contrast='Role tags + paired text ridge')
print('# Decisions on development narratives')
print()
print('Cells give **correct decisions / correctly ordered pairs / complete pairs**. The denominators per task are 32 / 16 / 16. YES requires a strictly positive margin.')
print()
print('| Method | '+' | '.join(names)+' | All 128 / 64 / 64 |')
print('|---|---:|---:|---:|---:|---:|')
fields=('correct','ordered','complete_pairs')
for key,name in arms.items():
    rows=[a['tasks'][k][key] for k in tasks]
    nums=[' / '.join(str(r[f]) for f in fields) for r in rows]
    final=' / '.join(str(sum(r[f] for r in rows)) for f in fields)
    print('|',name,'|',' | '.join(nums),'|',final,'|')
print()
print('## Enrollment')
print()
print('The threshold columns bound complete pairs, separately for a score that increases with the original margin and one that decreases. Only the increasing bound is in the frozen gate. The demonstration column gives the higher complete count of four and eight examples. The offset is learned using 48 Q16 fitting scores per task and their known class balance.')
print()
print('| Task | FP16 increasing / decreasing | Q16 increasing / decreasing | Best demonstrations | Offset | Pass |')
print('|---|---:|---:|---:|---:|---|')
for task,name in zip(tasks,names):
    d=v['tasks'][task]
    def cell(arm):
        r=d['arms'][arm]
        return f"{r['increasing_ceiling']} / {r['decreasing_ceiling']}"
    print('|',name,'|',cell('fp16'),'|',cell('q16'),'|',d['max_icl_complete'],'|',f"{d['q16_intercept']:+.4f}",'|','yes' if d['passed'] else 'no','|')
print()
print('Eligible to train.' if v['eligible_to_train'] else 'Panel retired before training. The independent test is closed.')
for task,r in v['tasks'].items():
    failed=[k for k,ok in r['checks'].items() if not ok]
    if failed:print('\n*',task,'failed',', '.join(failed))
print()
print('## Change from Q16')
print()
print('| Method | Pairs reordered correctly | Pairs reordered incorrectly | Corrected answers | Broken answers |')
print('|---|---:|---:|---:|---:|')
for arm,label in arms.items():
    if arm=='q16':continue
    rs=[a['tasks'][k][arm] for k in tasks]
    print('|',label,'|',sum(r['order_repaired'] for r in rs),'|',sum(r['order_broken'] for r in rs),'|',
          sum(len(r['fixed']) for r in rs),'|',sum(len(r['lost']) for r in rs),'|')
print()
print('## Measurement cost')
print()
print('| CPU path | Decisions | Logical tokens | Packed nodes | Seconds |')
print('|---|---:|---:|---:|---:|')
for name,rec in a['ledger'].items():
    print(f"| {name} | {rec['n']} | {rec['tokens']:,} | {rec['nodes']:,} | {rec['seconds']:.2f} |")
print()
print('Peak reported RSS including mapped files was %.2f GiB. Time covers a single CPU pass per condition in a fixed order, including its prefix packing and scoring, excluding model load. It does not measure a resident GPU, warm cache speed or live serving.'%(a['max_reported_kib']/2**20))
