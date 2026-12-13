"""Summarize only the open development trace."""
import json,statistics as st
from pathlib import Path
from recount import records

def load(s):return json.loads(Path(s+'.json').read_text())
trace=records('d1.jsonl')
dev=load('development')
summary=load('metrics')
ts=['schema','policy','time','missing']
arms=['fp','q','translation','rotation','sineOnly','sine','lora','retrieve']
selected=dev['selections']
cases={c['id']:c for c in load('cases')}
print("""# Four development specialists

Forced choice uses the larger YES or NO logit. Each task has eight
development decisions in four opposite-label pairs. The same four
unrelated questions are repeated under each specialist, giving 16
exposures to four questions. One shared question repeated four times
is not four independent controls.

| Method | Schema | Policy | Weekdays | Missing | Correct /32 | Complete pairs /16 | Retained /16 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |""")
for a in arms:
    cells=[dev['per_task'][t][a]['correct'] for t in ts]
    r=dev['totals'][a]
    print('| '+' | '.join(map(str,[a,*cells,r['correct'],r['complete_pairs'],r['retained']]))+' |')
print("""
The rotation arm includes translation. The sineOnly arm adds a sine
shear to translation without rotation. The sine arm includes all
three terms. The adapter has a full paired-contrast input factor
and a continuous output vector, fitted without gradient descent.
Task-specific rules answer every schema, policy and weekday question
on these templates. No general solver for missing information is
assumed. The development headroom gate is in screen.json.

## Where the answers differ

Only differences relative to unedited Q16 are listed. This is
per-record analysis, not additional tuning.
""")
gold={i:r['gold'] for i,r in cases.items()}
answers={(r['t'],r['arm'],r['id']):r['answer'] for r in trace if r['type']=='eval'}
for id,r in cases.items():
    if r['part']!='dev':continue
    for t in ts if r['t']=='retain' else [r['t']]:
        q=answers[t,'q',id]
        diff=[a for a in arms if answers[t,a,id]!=q]
        if diff:
            print(f"* {id} under {t}. {r['text']} Gold {gold[id]}, Q16 {q}. Changed by {', '.join(diff)}.")
print("""
## Fitting and replay

All five fitted methods tried two polarities with eight scores per
polarity per task. The selected sign and binary support loss follow.
Each column covers the same records. Inference duration here includes
the run-time logit and feature taps. All full-path checks on the
selected programs are recorded separately from cached evaluations.
Retrieval gets four examples from the eight and uses fresh prefills.
No cache-speed advantage can be inferred across these APIs.

| Method | Schema | Policy | Weekdays | Missing | Fitting calls | Fit inference s | Evaluation input tokens | Evaluation s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |""")
for a in arms:
    fit=[r for r in trace if r.get('arm')==a and r['type']=='fit']
    ev=[r for r in trace if r.get('arm')==a and r['type']=='eval' and cases[r['id']]['t']!='retain']
    cells=[]
    for t in ts:
        if a in selected[t]:
            s=selected[t][a]
            cells.append(('+' if s['winner'].endswith('/1') else '-')+f" {s['recorded_loss']:.5f}")
        else:cells.append('–')
    print('| '+' | '.join(map(str,[a,*cells,len(fit),round(sum(r['ms'] for r in fit)/1000,3),sum(r['tokens'] for r in ev),round(sum(r['ms'] for r in ev)/1000,3)]))+' |')
print("""
FP is the original model. The pre-edit probe uses one cached call in
that total. Its full pass was logged as cut. Q is the common
integer baseline. Baseline retention scores are reused across tasks.
The table excludes retention, parity checks and model load from the
evaluation times. The hidden-state cache is experiment-only workspace.

## Switching

A transition includes all inversions and installations to reach one
destination, including idle checks. Each primitive includes header
validation and preflight plus commit. Timing is in milliseconds.
Verification includes full code and row-scale readback and hashing.
The maximum must be below 20 ms. The 100 transitions repeatedly visit
schema, policy, schema plus weekdays, missing information and base.
No quality claim follows from stacking two programs.

| Step | Count | Median | p90 | Maximum | Below 20 ms |
| --- | ---: | ---: | ---: | ---: | ---: |""")
def line(k,v):
    print(f"| {k} | {v['n']} | {v['median']:.2f} | {v['p90']:.2f} | {v['maximum']:.2f} | {v['under20']} |")
for k in ('transition','primitive','kernel','verification'):line(k,summary[k])
for t,v in zip(['schema','policy','schema plus weekdays','missing','base'],summary['by_destination']):line('To '+t,v)
if Path('transaction.json').exists():
    opt=load('transaction')
    line('Separate fused run',opt['times'])
    line('Fused kernel',opt['kernel'])
    line('Fused verification',opt['verification'])
print()
def med(rows,k):return round(st.median(x[k] for x in rows),3)
on=[r for r in trace if r['type']=='on' and '/lora/' in r['id']]
off=[r for r in trace if r['type']=='off' and '/lora/' in r['id']]
print('The resident adapter uses',on[0]['bytes'],'serialized bytes. Median activation took',med(on,'toggle'),'ms. Detach took',med(off,'toggle'),'ms and',med(off,'verifiedMs'),'ms with the projection hash. Adapter activation is not itself hash-verified.')
