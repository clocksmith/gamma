"""Present the entire design, retaining fit failures and historical comparison rows."""
from pathlib import Path
import json
v=json.loads(Path('verdict.json').read_text())
c=json.loads(Path('cost.json').read_text())
assert v['scope']=='v10_development_only' and not v['v11_qualified'] and v['blind_locked']
arms=['continued','schedule','svd','both']
tasks=['intake','appeal','release']
streams=[*tasks,'intake+appeal']
print('# Replaying optimization on the original decision tables\n')
print('Each row traces the same eight fitting items. Loss is mean binary cross-entropy. Step zero is after initialization. No checkpoint selection is allowed.\n')
print('| Task | Setting | Initial | Step 3 | Step 25 | Items / 8 | Ordered / 4 | Complete / 4 | Fit |')
print('|---|---|---:|---:|---:|---:|---:|---:|---|')
for name in tasks:
    for a in arms:
        q=v['arms'][a]['fit']
        losses=[q[str(i)][name]['bce'] for i in (0,3,25)]
        x=q['25'][name]
        print('|',name,'|',a,'|',' | '.join(f'{l:.5f}' for l in losses),'|',x['correct'],'|',
              x['ordered'],'|',x['complete_pairs'],'|','pass' if x['qualified'] else 'fail','|')
print('\n## What changes under the same number of updates?\n')
print('Cells give differences in endpoint loss. Negative values favor the first setting. Changing the schedule also changes regularization. Changing the initializer also changes the initial displacement.\n')
print('| Setting minus reference | Intake | Appeal | Release |')
print('|---|---:|---:|---:|')
for u,w in [('svd','continued'),('both','schedule'),('schedule','continued'),('both','svd')]:
    print('|',u,'minus',w,'|',' | '.join(f"{v['arms'][u]['fit']['25'][t]['bce']-v['arms'][w]['fit']['25'][t]['bce']:+.5f}" for t in tasks),'|')
print('\n## Known validation decisions\n')
print('Cells give correct items / correctly ordered pairs / complete pairs. The denominators are 16 / 8 / 8 per stream and 64 / 32 / 32 overall. The last column gives the sum of four separate increasing threshold ceilings with all validation labels known.\n')
print('| Method | Intake | Appeal | Release | Joint | All | Ceiling |')
print('|---|---:|---:|---:|---:|---:|---:|')
all_runs={**v['archived'],**{a:v['arms'][a]['validation'] for a in arms}}
for name,rows in all_runs.items():
    cells=[' / '.join(str(rows[t][k]) for k in ('correct','ordered','complete_pairs')) for t in [*streams,'overall']]
    print('|',name,'|',' | '.join(cells),'|',sum(rows[t]['increasing_ceiling'] for t in streams),'|')
print('\nThe external rule engine solved all 64 historical cases. The prompts include an explicit decision list. The earlier rank4 row uses three updates. Every extended fit uses 25.\n')
print('| Setting | Three fits qualify | Transfer criterion | Corrected vs rank4 | Lost vs rank4 | Fit time (s) | Validation (s) |')
print('|---|---|---|---:|---:|---:|---:|')
for a in arms:
    r=v['arms'][a]
    delta=r['validation']['overall']['vs_rank4']
    print('|',a,'|','yes' if r['training_criterion'] else 'no','|','yes' if r['generalization_criterion'] else 'no','|',
         delta['corrected'],'|',delta['lost'],'|',f"{c['accounted_fit_s'][a]:.2f}",'|',f"{c['validation_s'][a]:.2f}",'|')
print(f"\nThe model process took {c['wall_s']:.2f} s including loading and recorded {c['peak_reported_kib']/2**20:.2f} GiB peak RSS, including mapped weights.")
print('Time charges the gradient and SVD to each arm that uses them, though the trace computes them once per task. Fitting includes initialization of trainable factors, updates, final fitting rescore and writing factors. Per-arm fitting excludes shared tokenization, initial random draws and loading. Validation includes adapter loading and inference with previously packed inputs. This is a single sequential CPU run.\n')
print('## Every changed answer\n')
source=Path('../../inkling_warp_v10')
key={r['id']:r['gold']=='YES' for arr in json.loads((source/'validation.json').read_text()).values() for r in arr}
out={}
for p in [source/'predictions.jsonl',Path('results.jsonl')]:
    for item in map(json.loads,p.read_text().splitlines()):
        out.setdefault(item['arm'],{})[item['id']]=(item['margin']>0)==key[item['id']]
for a in arms:
    for base in ('base','rank4'):
        delta=v['arms'][a]['validation']['overall']['vs_'+base]
        for won,field in [(True,'corrected'),(False,'lost')]:
            ids=sorted(i for i in key if out[a][i]==won and out[base][i]!=won)
            assert len(ids)==delta[field]
            print('*',a,'versus',base,field,', '.join(ids) or 'none')
