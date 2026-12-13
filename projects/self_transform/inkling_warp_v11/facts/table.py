"""Summary of the separately frozen decomposition control."""
import json
from pathlib import Path

def read(name):
    return json.loads(Path(name+'.json').read_text())
d=read('facts/verdict')
c=read('facts/cost')
assert d['blind_locked'] and not d['training_authorized']
print('# Reading the evidence separately')
print()
print('The unedited Q16 model answers the same fixed list of factual questions about every case in a task. A Boolean function combines the answers. Every result below is developmental.')
print()
print('| Task | Raw / 32 | Decomposed / 32 | Raw pairs / 16 | Decomposed pairs / 16 | Four-shot pairs | Eight-shot pairs |')
print('|---|---:|---:|---:|---:|---:|---:|')
for k,r in d['tasks'].items():
    b=r['baselines']
    h=r['hard']
    print('|',k,'|',b['q16']['correct'],'|',h['correct'],'|',b['q16']['complete_pairs'],'|',h['complete_pairs'],'|',
          b['icl4']['complete_pairs'],'|',b['icl8']['complete_pairs'],'|')
print()
print('Tasks with at least three extra complete pairs versus Q16:',d['tasks_with_plus_3'])
print()
print('Control passed.' if d['control_gate_passed'] else 'Control fell short of its two-task gate.')
print()
print('| Task | Errors per factual question / 32 | All facts correct / 32 | Right decision despite errors | Order / 16 |')
print('|---|---|---:|---:|---:|')
for k,r in d['tasks'].items():
    print('|',k,'|',', '.join(map(str,r['fact_errors_by_question'])),'|',r['all_facts_correct'],'|',
          r['erroneous_facts_correct_decision'],'|',r['signed_margin']['ordered'],'|')
print()
print('Question order follows [the frozen prompts](infer.py). Ordering uses the gap between the highest scoring YES and NO fact assignments. Exact decisions use individual fact signs.')
print()
print('| Task | Questions | Input tokens | CPU prefix nodes | Direct CPU seconds | Decomposed CPU seconds |')
print('|---|---:|---:|---:|---:|---:|')
for k,rec in c['tasks'].items():
    u=rec['facts']
    print(f"| {k} | {u['n']} | {u['tokens']:,} | {u['nodes']:,} | {rec['direct']['seconds']:.2f} | {u['seconds']:.2f} |")
print()
print('These sequential CPU runs share identical prompt prefixes inside a batch. The cost includes model evaluation and excludes setup, tokenization and offline rule evaluation. It is unsuitable for a claim about live serving.')
