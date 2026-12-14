"""Compare the receipt to the original fitted destinations, clocks and route order."""
from pathlib import Path
from judge_cue import read,check,FAMILY,KEYS
import json,math

src=Path('cue-run')
gen=Path('../generation/functions-run')
log=[json.loads(x) for x in Path('cue-log.jsonl').read_text().splitlines()]
out=read(src/'close.json')
imgs=read('images.json')
trace=read('cue-score.json')
check(log[0]['event']=='loaded' and log[0]['threads']==6 and
    log[1]['event']=='opening' and log[1]['sites']==out['root'] and
    log[1]['whole']==log[-1]['whole']==out['start'] and log[-1]['event']=='closed','opening')
check(all(x['event']=='context' for x in log[2:-1]) and
    [x['arm'] for x in log[2:-1]]==list(KEYS[:-1]),'order')
check(log[-1]['rss']==out['peak'] and 0<log[-1]['s']-out['elapsed']<1 and
    sum(x['s'] for x in log[1:-1])<out['elapsed'],'clock')
ref=read(gen/'sibling-fit.json')['checks']
record={x['arm']:read(src/(x['arm']+'.json')) for x in log[2:-1]}
for x in log[2:-1]:
    check(record[x['arm']]['seconds']==x['s'],'session duration')
for i in ('11','17','23'):
    check(ref['expected'][i][0]==imgs[i]['C']['sha'],'image')
    for method,s in zip(FAMILY,'SRHC',strict=True):
        action=record[method]['action']
        for k in ('install','undo'):
            item=action[k]
            check(item['counts'][i]==[0,0,ref['expected'][i][1],imgs[i][s]['changed']],'counts')
        check(action['install']['states']!=action['undo']['states']==out['root'],'reversal')
    for k,w in imgs[i].items():
        check(w['relative_norm']==math.sqrt(w['energy']/imgs[i]['C']['energy']),'energy')
    check(imgs[i]['U']['scale']==math.sqrt(imgs[i]['C']['energy']/imgs[i]['S']['energy']),'shift scale')
for k,v in record['C']['rows'].items():
    t=record['sibling']['rows'][k]
    check(all(t[a]==b for a,b in v.items() if a!='prior'),'virtual and installed score fields')
check(trace['root']==out['root'] and trace['precursor_match']==8 and trace['peeled']==['paddle'],'membership')
check(all(all(r['top'][m]==11 for m in ('L0','P','U','sibling')) and not r['disagreements']
      for r in trace['cases'].values()),'alternative winners')
print('Replayed 17 full-model records, the derived prediction and four install/undo pairs.')
