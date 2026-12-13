"""Summarize only the frozen scorer's results."""
import json
from pathlib import Path

def read(name):
    return json.loads(Path(name+'.json').read_text())

v=read('verdict')
labels={'base':'Base','icl4':'Four examples','icl8':'Eight examples','rank4':'Rank four','explicit_rule':'Execute rules'}
tasks=list(read('prompts'))
print('# Gate 1 · Decision results')
print()
print('Each cell shows correct decisions out of 16, followed by complete contrast pairs out of eight. Each pair differs by a single flag and has opposite labels. The joint task requires both approvals.')
print()
print('| Arm | Intake | Appeal | Release | Intake and appeal |')
print('|---|---:|---:|---:|---:|')
for k,name in labels.items():
    cells=[]
    for task in tasks:
        r=v['tasks'][task]
        arm=r['explicit_rule'] if k=='explicit_rule' else r['arms'][k]
        cells.append(f"{arm['correct']}/16 · {arm['complete_pairs']}/8")
    print('|',name,'|',' | '.join(cells),'|')
print()
print('| Stream | Base in range | Both error types | Rank four vs base (pp) | vs best prompt (pp) | Pass |')
print('|---|---|---|---:|---:|---|')
yn=lambda x:'yes' if x else 'no'
for task in tasks:
    d=v['tasks'][task]
    print('|',task,'|',yn(d['base_in_25_to_55_percent']),'|',yn(d['base_bidirectional_errors']),'|',
          f"{d['rank4_over_base_pp']:+.2f}",'|',f"{d['rank4_over_best_icl_pp']:+.2f}",'|',yn(d['pass']),'|')
print()
print('All four qualified' if v['pass_all_four'] else 'Stopped at Gate 1.')
print()
print('## Where the adapter changed decisions')
index={r['id']:r for rs in read('validation').values() for r in rs}
for task in tasks:
    r=v['tasks'][task]['arms']['rank4']
    print()
    print('###',task)
    print()
    for field,title in [('fix_ids','Corrected'),('loss_ids','Broken')]:
        cases=[f"{uid} ({index[uid]['flags']}, gold {index[uid]['gold']})" for uid in r[field]]
        print(f"**{title}** — "+(', '.join(cases) if cases else 'none'))
        print()
print('## Accounting')
print()
print('Three full-batch Adam steps per single task. Each stream has eight fitting records. The joint adapter sums the two independently fitted updates. No joint record is used in training. Four or eight examples per policy appear in the corresponding ICL arm.')
print()
print('| Arm | Logical input tokens | Distinct prefix nodes | CPU seconds |')
print('|---|---:|---:|---:|')
cost=read('cost')
for k in ['base','icl4','icl8','rank4']:
    row=cost['evaluation'][k]
    print(f"| {labels[k]} | {row['tokens']:,} | {row['nodes']:,} | {row['seconds']:.2f} |")
print()
print('Elapsed time is a single, sequential packed CPU run. The runner shares prefixes among questions. It does not estimate interactive throughput or the cost of a resident cache. Adapter evaluation includes reading the factor files. It excludes optimization.')
print()
print('| Adapter | Logistic loss entering steps 1 / 2 / 3 | Training seconds | FP32 factor bytes |')
print('|---|---|---:|---:|')
for k,row in cost['training'].items():
    losses=' / '.join(f'{x:.4f}' for x in row['losses_before_steps'])
    print(f"| {k} | {losses} | {row['seconds']:.2f} | {row['bytes']:,} |")
print()
print('Peak reported process RSS was %.2f GiB including file-backed pages. Device serving memory, per-token decode cost and switch latency were outside this screen.'%(cost['peak_reported_rss_kib']/2**20))
