"""Working comparisons from installed scores, packet sizes and the independent judge."""
from pathlib import Path
import json


def read(p):return json.loads(Path(p).read_bytes())
def row(*v):print('| '+' | '.join(map(str,v))+' |')
def head(*v):
    print()
    row(*v)
    row(*(['---']*len(v)))
def cost(x):return f'{x:,.4f}'


def main():
    v=read('verdict.json')
    fit=read('runs/frozen.json')
    trace=list(map(json.loads,Path('trace.jsonl').read_bytes().splitlines()))
    m=v['meta']
    served={r['name']:r for r in trace if r['event']=='served'}
    methods=v['methods']
    best=m['chosen']
    n=methods[best]['correct']
    print('# Routing through the native output rows\n')
    print(f'Selection chose **{best}**. Its development result was **{n}/1,024**. '
          'The 64 intents each have eight fitting, four selection and sixteen development requests. '
          'All methods see the same request IDs. None of these outcomes is a blind comparison.')
    print('\n## Changes against each alternative\n')
    print('New and lost count correct answers gained or lost by switching from the named row to '
          'the selected program. The last three columns count intents with a positive, zero or '
          'negative net change. Bytes are per program, with shared dependencies listed separately. '
          'The base uses the original reserved rows.')
    head('Method','Bytes','Correct','New','Lost','Better','Same','Worse')
    for name,r in sorted(methods.items(),key=lambda p:(-p[1]['correct'],p[1]['bytes'],p[0])):
        row(name,f"{r['bytes']:,}",*(r[k] for k in ('correct','new','lost','won','tied','behind')))
    print('\n## Backpropagation and choice\n')
    print('For each row the first number in the objective column is the loss after the '
          'inverse-Hessian step. The last two are the losses after each complete discrete sweep. '
          'Command changes count accepted block updates and may count the same block twice. '
          'Selection uses the first maximum for each family.')
    head('Family','Penalty','Fit / 512','Select / 256','Chosen','Objective','Changes','Fit s')
    for name,arm in fit['choices'].items():
        for i,f in enumerate(arm['history']):
            row(name,f['rho'],f['training'],f['selected'],'yes' if i==arm['chosen'] else '',
                ' → '.join(f'{x:.6g}' for x in f['objective']),
                sum(z['changes'] for z in f['sweeps']),cost(f['seconds']))
    print('\n## Serving and restoration\n')
    print('Installation and restoration use the ordinary BF16 head. Each family has ten '
          'round trips in the 100-transition stress test. Timing gives milliseconds per one-way change, '
          'including loading, preflight, write and verification. The final columns time scoring '
          '1,024 cached features in one batch or in sequence and exclude the common backbone. '
          'Head time on cached features cannot determine full request latency.')
    head('Method','Median','p90','Max','Batch ms','µs per item','Single vs batch flips','Unrestricted changes / 16')
    for name,r in served.items():
        s=m['by_name'].get(name)
        row(name,*([cost(x) for x in s['with_load']] if s else ['—']*3),
            cost(r['batch_ns']/1e6),cost(r['serial_ns']/(1024*1e3)),r['single_changes'],
            r['base_changes'] if s else '—')
    head('Component of 100 changes','Median ms','p90 ms','Max ms')
    for k in ('preflight','commit','check','total','with_load'):
        row(k,*(cost(z) for z in m['switch_ms'][k]))
    g=next(r for r in trace if r['event']=='orbit')
    p=next(r for r in trace if r['event']=='training_states')
    s=served['triple']['table']
    print(f"\nThe phase selection table took {g['cut_bytes']:,} packed bytes, the expanded prefixes "
          f"{g['expanded_prefix']:,} bytes and the permutation and signs {g['permutation']+g['sign']:,} bytes. "
          f"The fitting state array used {p['bytes']:,} bytes. "
          f"Peak process RSS was {m['peak_kib']:,} KiB. The joint fitting and selection stage took "
          f"{fit['seconds']:.3f} seconds. The model trial took {m['refit_s']:.3f} seconds on its logged clock.")
    print(f"\nDropping the tiny stored coordinates of Triple for a separate sparse score changed "
          f"{s['disagreements']} decisions. The largest absolute logit difference was {s['delta']:.7g}. "
          'Keeping the full decoded rows externally gave the same logit bytes for every native arm.')
    head('Criterion','Pass')
    for name,b in v['gates'].items():row(name,'yes' if b else 'no')
    row('Qualifies for a separate test','yes' if v['qualifies'] else 'no')


if __name__=='__main__':main()
