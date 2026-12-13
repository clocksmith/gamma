"""Rebuild outcomes and correct/incorrect transitions for the fixed role ablation."""
import json
from pathlib import Path
from score import read_lines,decode,TASKS
def read(name):return decode(Path(name+'.json').read_text())
v=read('focus/results')
a=read('account')
rows=read('data')
new={r['id']:r['margin'] for r in read_lines(Path('focus/margins.jsonl'))}
old={r['id']:r['margin'] for r in read_lines(Path('margins.jsonl')) if r['arm']=='q16'}
arms=['ridge','contrast','role_ridge','role_contrast','q16','focused']
head=['Plain text','Paired text','Tagged text','Paired tagged text','Unedited Q16','Tagged Q16']
print('# When does naming the subject help?\n')
print('The first four arms are text classifiers fitted on 48 labeled cases per policy. The paired version also knows the fitting pairs. The last two give Inkling the rule in English. TARGET replaces the subject in the question and OTHER replaces its counterpart. Tags use the development name inventory. Each decision sees one case.\n')
print('| Method | Disagreement | Exactly two | Permission | Amendments | All |')
print('|---|---:|---:|---:|---:|---:|')
def collect(task,arm):
    return v['tasks'][task]['focused'] if arm=='focused' else a['tasks'][task][arm]
for arm,label in zip(arms,head):
    values=[[collect(k,arm)[f] for f in ('correct','ordered','complete_pairs','increasing_ceiling')] for k in TASKS]
    values.append([sum(col) for col in zip(*values)])
    print('|',label,'|',' | '.join(' / '.join(map(str,stats)) for stats in values),'|')
print('\nEach cell reports correct items, ordered pairs, complete pairs and the best increasing threshold ceiling. Per-policy denominators are 32, 16, 16 and 16. The final ceiling sums four separate hindsight cutoffs.\n')
print(f"The rewrite reached four additional complete pairs on {v['tasks_plus_four']} of four policies. The separate two-policy test", 'passed.' if v['role_test_passed'] else 'failed.')
print('\n## Item changes against raw Q16\n')
for task in TASKS:
    valid=[r for r in rows if r['task']==task and r['split']=='val']
    def correct(r,arm):return (arm[r['id']]>0)==(r['gold']=='YES')
    wins=[r['id'] for r in valid if correct(r,new) and not correct(r,old)]
    losses=[r['id'] for r in valid if correct(r,old) and not correct(r,new)]
    assert len(wins)-len(losses)==collect(task,'focused')['correct']-collect(task,'q16')['correct']
    print('*',task,'corrected',', '.join(wins) or 'none')
    print('*',task,'lost',', '.join(losses) or 'none')
print('\n## CPU path on the 128 validation inputs\n')
fields=['normalize','encode','prepare','forward','tokens','nodes']
times={k:sum(t['cost_ns_and_counts'][k] for t in v['tasks'].values()) for k in fields}
direct=a['ledger']['q16_val']
print(f"The marked prompts took {times['tokens']:,} tokens and {times['nodes']:,} packed nodes. The direct prompts took {direct['tokens']:,} tokens and {direct['nodes']:,} packed nodes.")
print(f"Normalization took {times['normalize']/1e6:.2f} ms, encoding {times['encode']/1e6:.2f} ms, building prefix links {times['prepare']/1e6:.2f} ms and model evaluation {times['forward']/1e9:.2f} s. The earlier direct arm took {direct['seconds']:.2f} s for prefix links and evaluation. These sequential measurements omit setup and the grouping search. Sharing prefixes across the two reports changes the cost. No live serving advantage follows.")
