"""Render complete serving costs, without choosing a favorable run or refitting."""
from pathlib import Path
from statistics import median
import json

HERE=Path(__file__).resolve().parent
ARM='MIFL'
BILLS=('ready','bf16','cold')
FIELDS=('registration','enter','install','inference','undo','exit','release')
ORDER=('MILF','IFML','FLIM','LMFI')


def table(titles,rows):
    print('\n| '+' | '.join(titles)+' |')
    print('|'+'|'.join(['---']+['---:']*(len(titles)-1))+'|')
    for row in rows:
        assert len(row)==len(titles)
        print('| '+' | '.join(map(str,row))+' |')


def report(summary,docs):
    records={f'{j:02d}-{m}':docs[f'{j:02d}-{m}'] for j in range(1,9) for m in ARM}
    assert set(records)==set(summary['correct'])==set(summary['per_turn'])
    print('# Serving eight development functions with one checkpoint\n')
    print('M stores recovery bits in the third attention heads. I uses a separate 131,396-byte index. '
          'F and L apply the same unmerged two-bit LoRA through a fused product and a library product. '
          'These are eight rounds of the same batch. There are eight distinct requests. '
          'Each arm generates all eight programs before switching back.')
    print('\n## Output and retention')
    rows=[]
    for m in ARM:
        s=summary['arms'][m]
        f=s['facts']
        cases=[summary['correct'][k] for k in records if k.endswith(m)]
        sizes=[summary['per_turn'][k]['emitted'] for k in records if k.endswith(m)]
        rows.append([m,sum(v==8 for v in cases),min(cases),s['distinct'],f'{min(sizes)}–{max(sizes)}',
                     f['binary'],len(f['lost']),f['full'],len(f['lost_full']),'pass' if s['passed'] else 'fail'])
    table(['Arm','Perfect rounds /8','Worst /8','Unique outputs','Tokens per batch','Binary /16',
           'Lost','Full /16','Lost','Quality'],rows)
    print('\nAn output is the full batch of token sequences. Lost counts previously correct decisions. '
          'Binary compares the two answer tokens and full permits the entire vocabulary. '
          'The [auditor](audit_bursts.py) requires matching M and I outputs, first logits and fact probes, '
          'and exact return of all checkpoint tensors and base factual logits.')
    print('\n## Timed work per batch')
    print('\nReady includes selection, complete generation and undo. BF16 adds entry and return. '
          'Cold also includes preparation and release, with final weight checks. '
          'All three exclude loading Inkling once. Projection time is part of inference. '
          'The LoRA controls attach and detach without converting the weights.')
    rows=[]
    for m in ARM:
        for bill in (*BILLS,*FIELDS,'projections'):
            x=summary['arms'][m]['timing'][bill]
            if bill!='projections':
                a=[v[bill+'_ns'] for k,v in records.items() if k.endswith(m)]
                assert x==dict(median_ms=median(a)/1e6,max_ms=max(a)/1e6,total_s=sum(a)/1e9)
            rows.append([m,bill,f"{x['median_ms']:.3f}",f"{x['max_ms']:.3f}",f"{x['total_s']:.6f}"])
    table(['Arm','Working interval','Median ms','Maximum ms','Total s'],rows)
    print('\n## All rounds in run order')
    rows=[]
    sequence=ORDER+ORDER[::-1]
    for i,arms in enumerate(sequence,1):
        for m in arms:
            v=records[f'{i:02d}-{m}']
            rows.append([i,m,*[f"{v[b+'_ns']/1e9:.6f}" for b in BILLS],
                         f"{v['install_ns']/1e6:.3f}",f"{v['undo_ns']/1e6:.3f}",
                         f"{v['projection']['seconds']:.6f}"])
    table(['Round','Arm','Ready s','BF16 s','Cold s','Install ms','Undo ms','Projections s'],rows)
    print('\n## Matched comparisons')
    print('\nThe [decision rule](PLAN.md) requires M to take at most 95% of each competing time '
          'on every ready and BF16 round. A single miss rules out the timing claim. '
          'Cold is descriptive. Ratios below one favor M. The pooled ratio divides the two totals.')
    rows=[]
    for tag in 'IFL':
        r=summary['switch_and_inference'][tag]
        for bill in BILLS:
            q=r['cost'][bill]
            t=[(records[f'{i:02d}-M'][bill+'_ns'],records[f'{i:02d}-{tag}'][bill+'_ns']) for i in range(1,9)]
            assert [a/b for a,b in t]==q['ratios'] and sum(100*a<=95*b for a,b in t)==q['under']
            rows.append(['M/'+tag,bill,*[f'{x:.4f}' for x in q['ratios']],
                         f"{q['median']:.4f}",f"{q['aggregate']:.4f}",q['under']])
    table(['Ratio','Window',*map(str,range(1,9)),'Median','Pooled','At target /8'],rows)
    print('\nTiming checks for M against ' + ', '.join(
          m+' '+('passed' if summary['switch_and_inference'][m]['passed'] else 'failed') for m in 'IFL') + '.')
    print('\n## Matching verification bytes')
    verify=summary['verification_input_bytes']
    total=summary['total_hash_input_bytes']
    rows=[]
    for bill in BILLS:
        assert verify['M'][bill]==verify['I'][bill]
        for j in range(1,9):
            assert total[f'{j:02d}-M'][bill]==total[f'{j:02d}-I'][bill]
        sizes={total[f'{j:02d}-M'][bill] for j in range(1,9)}
        rows.append([bill,f"{verify['M']['extra_matched'][bill]:,}",f"{verify['M'][bill]:,}",
                     ', '.join(f'{n:,}' for n in sorted(sizes))])
    table(['Window','Matched frames','Verification with frames','Including generation'],rows)
    print('\nByte counts are per turn for each of M and I. Generation includes hashing first logits, input IDs and output IDs. '
          'The [amendment](AMENDMENT.md) charges the real index to I and an equal length of live weight views to M. '
          'Python and native hashing can take different times for equal input sizes. '
          'The [recount](recount.json) uses the [disclosed baseline correction](CORRECTION.md). '
          'It reports payloads, workspace, tokens and all costs. '
          'The [offline score](head-session/grades.json) uses a restricted interpreter on 324 argument pairs per program.')


if __name__=='__main__':
    s=json.loads((HERE/'recount.json').read_bytes())
    report(s,{k:json.loads((HERE/'head-session'/(k+'.json')).read_bytes()) for k in s['correct']})
