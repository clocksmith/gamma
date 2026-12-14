"""Summarize, without discarding a cohort, the locked query-space intervention."""
import json,sys
from pathlib import Path
import query_score as s

NAMES={'integer':'QR01','lora':'Rank-four LoRA','angles':'Real angles',
       'activation':'Activation only','qbase':'Quantized base','restored':'Restored'}
def read(p):
    return s.d.decode(Path(p).read_text())
def header(title,cols):
    print('\n## '+title+'\n')
    print('| '+cols+' |')
    print('|'+('---|'*(cols.count('|')+1)))
def row(*fields):print('| '+' | '.join(map(str,fields))+' |')
def yn(b):return 'yes' if b else 'no'
def csv(a):return ', '.join(a) or 'none'
def pct(x):return '–' if x is None else f'{100*x:.5f}%'
def table(verdict,reports):
    print('# Changing the final attention query\n')
    print('The five development tasks retain their original splits. All comparisons start from the same two quantized output projections. Each new arm also uses pair-scaled layer 23 query weights. A pair is complete only when both answers are correct. The query adapter fits if training loss is below 0.35 and at least 22 of its 24 training pairs have the right order.')
    groups=verdict['groups']
    header('Results against rank-four query LoRA','Group | LoRA fit | More correct and complete than both cutoffs | Both conditions | No collateral or base loss | Beats every control')
    for g in s.d.GROUPS:
        v=groups[g]
        row(g,*[yn(v[i]) for i in ('fitted','edge','over_fit','no_drop','over_all')])
    print('\nThe prespecified effect on binding with the trained comparator passed' if verdict['useful_binding'] else '\nThe prespecified effect on binding with the trained comparator failed',end='')
    print('. The stricter comparison with every alternative '+('passed.' if verdict['broader_binding'] else 'failed.'))
    header('Decisions and unrelated questions','Group | Method | Fit loss | Fit ordered /24 | Val correct /32 | Ordered /16 | Complete /16 | Unrelated /16 | Lost from original')
    for g in s.d.GROUPS:
        v=groups[g]
        for name in s.DEV:
            a=v['fit'].get(name)
            keep=v['retention'][name]
            z=v['validation'][name]
            row(g,NAMES[name],f"{a['bce']:.5f}" if a else '–',a['ordered'] if a else '–',
                z['correct'],z['ordered'],z['complete_pairs'],keep['correct'],len(keep['lost_original']))
    header('Quantization and readout differences','Group | Grid alone, switched /32 | QR01 vs activation /32 | Same comparison /16 unrelated | Largest validation margin difference | Changed integer words | Active pairs /1,536 | Relative movement | Relative rounding error')
    for g in s.d.GROUPS:
        v=groups[g]
        z=reports[g]
        row(g,v['quantization']['switched'],v['equivalent']['switched'],v['equivalent_keep']['switched'],
            f"{v['equivalent']['max_absolute']:.8f}",z['timing']['words'],z['timing']['nonzero'],pct(z['movement']),pct(z['rounding']))
    print('\nThe activation version applies the same signs before query normalization. Movement is the Frobenius norm of the realized weight change divided by the starting norm. The last column divides the rounding residual by the norm of the ideal rotation change. The installed program costs 448 bytes. The code tensor takes 14,155,776 bytes, the 1,536 pair scales take 6,144 bytes, and a full FP32 computation view takes 28,311,552 bytes. The inverse consumes the same program and current codes. It restores the quantized state.')
    header('All differences against QR01','Group | Comparator | QR01 gain, records | QR01 gain, complete pairs | Both positive')
    for g in s.d.GROUPS:
        for a,c in groups[g]['versus'].items():
            row(g,a,f"{c['correct']:+d}",f"{c['complete_pairs']:+d}",yn(c['win']))
    print('\nOffset rows set the intercept on training responses alone. The test against query LoRA requires beating both its unshifted and shifted forms. The broad comparison includes both recurrent recipes, prior methods and competing decision rules. Methods have different resources.')
    header('Elapsed times and process costs','Group | Cache s | Cache MiB | QR01 fit s | Real fit s | LoRA fit s | Install ms | Undo ms | Whole job s | Peak GiB')
    for g in s.d.GROUPS:
        z=reports[g]
        row(g,f"{z['cache_seconds']:.3f}",f"{z['cache_bytes']/2**20:.3f}",
            *[f"{z['arms'][a]['update_s']:.3f}" for a in ('integer','angles','lora')],
            f"{z['timing']['on']*1e3:.3f}",f"{z['timing']['off']*1e3:.3f}",f"{z['seconds']:.3f}",f"{z['peak']/2**20:.3f}")
    header('Full validation passes in seconds','Group | '+ ' | '.join(NAMES[k] for k in s.DEV))
    for g in s.d.GROUPS:
        z=reports[g]
        row(g,*[f"{z['dev'][k]:.3f}" for k in s.DEV])
    print('\nThe five install and inverse readings come from individual validations. All results use CPU arithmetic. No speed distribution or blind policy result follows from these readings.')
if __name__=='__main__':
    table(read('verdict.json'),{g:read(Path('runs',g+'.receipt.json')) for g in s.d.GROUPS})
