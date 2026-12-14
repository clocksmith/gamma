"""Publish scores, duration, factor and row accounting from the independent verdict."""
from pathlib import Path
import json,math
import judge12 as judge

labels={'base':'Inkling','loop':'AntiLoop','agent':'Hermes full','half':'Hermes half','out':'Cyber'}
results=judge.read('verdict.json')
rows=results['arms']
check=judge.check
observed=Path('observed')
start=judge.read(observed/'startup.json')
progress=[json.loads(l) for l in Path('progress.jsonl').read_text().splitlines()]
load_event=progress.pop(0)
check(load_event['event']=='loaded' and load_event['threads']==6 and len(progress)==110,'progress')
receipt={}
for i,k in enumerate(labels):
    v=judge.read(observed/(k+'.json'))
    for j,b in enumerate(v['completed']):
        p=progress[22*i+j]
        check(p['tag']==k and p['batch']==j and p['n']==22,'batch')
        check(all(p[q]==w for q,w in b['info'].items()),'log')
    check(sum(r['info']['positions'] for r in v['completed'][1:])==1275,'positions')
    check(sum(r['info']['tokens'] for r in v['completed'][1:])==14545,'token count')
    receipt[k]=v

def table(head,values):
    print('\n| '+' | '.join(head)+' |')
    print('|:--|'+'--:|'*(len(head)-1))
    for r in values:print('| '+' | '.join(map(str,r))+' |')

print('# Public factor qualification\n')
print('Each row uses the same 24 reference programs. NLL and greedy accuracy give each program equal weight across its body. A lower NLL is better. Complete means every greedy next token matched, excluding the separate stop test. No execution score is implied.')
table(['Model','NLL','NLL wins','Greedy %','Change, pp','First','Complete','Early stops','Stops at end','Pass'],[
    (labels[k],f"{r['nll']:.5f}",r['loss_drop']['wins'],f"{100*r['token']:.3f}",f"{100*r['token_lift']['mean']:+.3f}",
    r['first'],r['entire'],r['premature'],r['stop'],'yes' if r['qualifies_code'] else 'no') for k,r in rows.items()])
print(f"\nEach arm scores {rows['base']['body']:,} body predictions. The end check asks for the end-of-message token immediately after the supplied continuation. First-token accuracy includes indentation.")
print('\n## Reversing the options on each of 20 known repairs\n')
print('The unrestricted columns count exact top tokens out of the full vocabulary. Margin is the mean correct minus alternate logit. Margin wins count improved pairs relative to base. The last two score columns are independent factual answers out of sixteen.')
table(['Model','Pairs','Items','Free pairs','Free items','Margin','Margin wins','Facts','Free facts','Pass'],[
    (labels[k],r['both'],r['items'],r['free_both'],r['free'],f"{r['margin']:.2f}",r['margin_change']['wins'],
     r['keep'],r['keep_free'],'yes' if r['qualifies_repair'] else 'no') for k,r in rows.items()])
print('\n## Execution\n')
print('Adapter bytes are the pinned safetensors file, without the configuration. Uses count overlaid projections per 48-step traversal. Peak is the cumulative process high-water mark, including the model and memory-mapped data. The forward and vocabulary times cover all 22 batches per arm. These sequential observations cannot resolve small throughput differences.')
table(['Model','Bytes','Uses','Forward s','Vocabulary s','Arm s','Peak GiB'],[
    (labels[k],f"{receipt[k]['meta'].get('file',{}).get('model',{}).get('bytes',0):,}",
    receipt[k]['completed'][0]['info']['active'],f"{r['model_s']:.2f}",f"{r['head_s']:.2f}",
    f"{receipt[k]['elapsed_s']:.2f}",f"{r['peak_kib']/2**20:.3f}") for k,r in rows.items()])
print(f"\nThe run took {results['elapsed_s']:.2f} seconds including {start['load_s']:.2f} seconds for initial load. The 120-projection digest before and after the run was \x60{results['root']}\x60.")
print(f"\nInitial and final factual logit digest across all 200,058 entries per case was \x60{start['probe']['sha']}\x60.")
print('\n## Descriptive check after the admission decision\n')
print('Include one more position for end of message after every reference body. Give each problem equal weight, and require the stop for a complete answer. No change to qualification.')
extra=[]
for k,label in labels.items():
    bodies=[r['scores'] for b in receipt[k]['completed'] for r in b['rows'] if r['kind']=='code']
    ent=[math.fsum(v[1]-v[0] for v in row)/len(row) for row in bodies]
    if k=='base':reference=ent
    extra.append((label,f"{math.fsum(ent)/24:.5f}",sum(v<ref for v,ref in zip(ent,reference)),
        f"{math.fsum(row[-1][1]-row[-1][0] for row in bodies)/24:.4f}",
        sum(all(v[4] for v in row) for row in bodies)))
table(['Arm','NLL with stop','Wins','Mean NLL at stop','Complete with stop'],extra)
