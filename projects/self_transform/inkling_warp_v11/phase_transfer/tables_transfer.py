"""Generate the full table only after the public-label verifier succeeds."""
import json
from statistics import median
from pathlib import Path
import judge

def row(*cols):
    print('| '+' | '.join(str(q) for q in cols)+' |')
def table(*cols):
    print()
    row(*cols)
    row(*(['---']*len(cols)))
def pair(v):
    return ' / '.join(str(v[k]) for k in ('won','tied','lost'))
def tail(v):
    return f"{v['holm']:.6g}" if 'holm' in v else '—'
def yes(v):return 'pass' if v else 'fail'

def main():
    v=judge.read('verdict.json')
    r=v['response']
    trace=judge.lines(Path('trace.jsonl'))
    by={q['name']:q for q in trace if q['event'] in ('external','served')}
    programs=judge.read('runs/frozen.json')['choices']
    others=judge.read('runs/other.json')
    choice=v['chosen']
    print('# Routing home-assistant requests with a reversible readout\n')
    print(f"The locked method **{choice}** selected {r['scores'][choice]['correct']} of 896 destinations correctly. "
          'The 56 intents each contribute 16 requests. The fitting, selection and assessment contributors are disjoint. '
          'Counts compare to each method on the same requests. A gain is a correction by the locked method. '
          'A loss is a new error. People and intents give wins, ties and losses on the corresponding totals. '
          'Adjusted one-sided probabilities cover the seven specified alternatives. People are primary.')
    table('Method','Bytes','Correct','Gains','Losses','People','Holm','Intents','Holm')
    names=sorted(r['scores'],key=lambda n:(-r['scores'][n]['correct'],r['scores'][n]['bytes'],n))
    for n in names:
        a=r['scores'][n]
        row(n,f"{a['bytes']:,}",a['correct'],a['wins'],a['losses'],pair(a['people']),tail(a['people']),
            pair(a['desks']),tail(a['desks']))
    c=r['cluster']
    print('\n## Criteria specified before assessment\n')
    print(f"Against the strongest alternative within budget in each resample, the minimum observed "
          f"accuracy difference was {100*c['point']:+.2f} percentage points. The lower paired "
          f"percentile was {100*c['lower']:+.2f} points from {c['draws']:,} draws of 215 contributors. "
          'The margin is −2 points. This is a bootstrap stability check.')
    table('Criterion','Result')
    titles={'adapters':'Trained adapters','ordinary':'Other native encodings','side':'External readouts',
            'direct':'Compiled time and argmax agreement','retention':'Unrestricted probes'}
    for k in titles:row(titles[k],yes(r['decisions'][k]))
    row('All required',yes(v['all_required']))
    row('All required and larger timing effect',yes(v['timing_plus']))
    print('\n## Selection and single-request scoring\n')
    print('Each arm chose from four settings on 224 examples. The training counts refer to 448 examples. '
          'Fit time sums all four trials, including any time charged again for a shared fit. '
          'Batch and serial times use cached features and the Python driver. A mismatch counts a '
          'different single-request top choice from its batch result. Native methods retain no outside '
          'payload while active. The sign method keeps a reversal mask. External methods charge the '
          'expanded scoring implementation. A dash in the last column means the unrestricted head was '
          'not modified or probed in that arm.')
    table('Method','Fit','Selection','Total fit s','Active B','Batch ms','Serial µs','Mismatches','Changes / 16')
    for n in names:
        q=by[n];prep=sel=fit='—'
        if n!='base':
            if n in programs:
                a=programs[n];hist=a['history'];best=hist[a['chosen']]
                fit=best['training']
            else:
                hist=others['options'][n];best=others['chosen'][n]
                fit=best['train']
            sel=best['selected']
            prep=f"{sum(z['seconds']+z.get('selection_time',0) for z in hist):.3f}"
        active=q.get('active_bytes',0 if n in judge.NATIVE else 56*2304*4)
        row(n,fit,sel,prep,f'{active:,}',f"{q['batch_ns']/1e6:.3f}",f"{q['serial_ns']/896e3:.3f}",
            q.get('single_changes',q.get('individual_changes')),v['retention_losses'].get(n,'—'))
    print('\n## Repeated single-thread readout\n')
    print('The first time columns are microseconds per choice on cached features over 13 paired rounds. '
          'Native uses ordinary BF16. Inside reads E8 bytes in reserved rows. Outside uses a separate '
          '16,128-byte E8 array. The last column includes an install and a verified recovery when the '
          'weights change. The external array was already resident.')
    lanes=judge.read('runs/lanes.json')
    clock=v['clock']
    table('Method','Width','Min','Median','Max','896 and switch, ms')
    for k,u in clock['times'].items():
        row(k,lanes[k]['lane'],*[f'{u[x+"_ns"]/1000:.3f}' for x in ('minimum','median','maximum')],
            f"{u['median_total_ns']/1e6:.2f}")
    print(f"\nNative was faster in {clock['faster']}/13 rounds. Its median was "
          f"{clock['inside_ratio']:.4f} times the inside median. There were "
          f"{clock['changes']} changed choices across all three timing methods.")
    print('\n## Installed and recovered programs\n')
    print('Each method in this table was installed and reversed ten times in the 100 changes. '
          'The columns record median and maximum milliseconds including packet reading, validation, '
          'mutation and checks. Probe changes are counted against the original choices, including its errors.')
    logs=judge.read('runs/transitions.json')
    table('Native method','Install','Max','Undo','Max')
    for n in judge.NATIVE:
        out=[]
        for b in (True,False):
            t=[s['with_load_ns']/1e6 for s in logs if s['family']==n and s['install']==b]
            if len(t)!=10:raise ValueError('switches')
            out.extend((median(t),max(t)))
        row(n,*[f'{x:.3f}' for x in out])
    s=v['resources']
    print(f"\nThe whole run took {s['session_s']:.2f} seconds on the model clock. "
          f"Peak process RSS was {s['peak_kib']:,} KiB. "
          f"The first head scored {v['base_probes']}/16 on the original controls. "
          'Feature extraction times include token path assembly. They are shared by all training arms. '
          'The second assessment batch series was run with the locked method in memory.')
    table('Split','Repeat','Requests','Feature bytes','Seconds')
    for q in trace:
        if q['event']=='features':
            row(q['part'],'yes' if q['repeat'] else 'no',q['n'],f"{q['bytes']:,}",f"{q['seconds']:.2f}")


if __name__=='__main__':
    main()
