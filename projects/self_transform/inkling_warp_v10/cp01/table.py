from pathlib import Path
import json
read=lambda p:json.loads(Path(p+'.json').read_text())
v=read('verdict')
a=read('account')
print('# CP01 development screen')
print()
print('Each decision column reports items correct out of 32 and complete pairs out of 16. The last column counts Q16 errors on true YES and true NO cases respectively.')
print()
print('| Specialty | FP16 sites | Q16 sites | Fit intercept | Keyword | Q16 errors | Qualified |')
print('|---|---:|---:|---:|---:|---:|---|')
for k,r in v['tasks'].items():
    arms=r['arms']
    vals=[str(arms[m]['correct'])+' / '+str(arms[m]['complete_pairs']) for m in ('fp16','q16','q16_offset','heuristic')]
    q=arms['q16']
    print('|',k,'|',' | '.join(vals),'|',q['wrong_yes'],'/',q['wrong_no'],'|','yes' if r['eligible_to_train'] else 'no','|')
print()
print('Direct template rules answer all 32 per specialty. The keyword comparison is weaker. Accuracy here cannot justify a deployment claim.')
print()
print('| Specialty | FP16 to Q16 flips | Correct Q16 pair ordering | Best possible complete pairs at one threshold | Failed checks |')
print('|---|---:|---:|---:|---|')
for k,r in a['tasks'].items():
    why=', '.join(g for g,ok in v['tasks'][k]['gates'].items() if not ok)
    print('|',k,'|',r['changed'],'|',r['q16']['ordered'],'|',r['q16']['max_complete'],'|',why or 'none','|')
print()
print('Ordering and the threshold bound are post hoc descriptions of the validation margins. No validation threshold is reused. The reported intercept uses fitting examples only.')
print()
print('CPU screen time, excluding model load and setup, was %.2f seconds. Peak reported process RSS including mapped pages was %.2f GiB.'%(sum(row['seconds'] for row in a['cost'].values()),a['peak_reported_rss_kib']/2**20))
