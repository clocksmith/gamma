"""Compare normalized state error, forced prefixes and free generation."""
import json
from math import isfinite
from recount import RAW, read, require


def one(run, kind, **keys):
    row, = [x for x in map(json.loads, (RAW / f'{run}.jsonl').read_text().splitlines())
            if x['event'] == kind and all(x.get(k) == v for k, v in keys.items())]
    return row


def report():
    names = ['scalar', 'linear', 'groups', 'angle']
    actual = one('visits01', 'active', arm='v111')
    for label in ('fit01', 'exit01'):
        equivalent = one(label, 'equivalence')['full']
        require(all(actual[k] == v for k, v in equivalent.items()), 'full equivalence')
    train = one('fit01', 'forced', arm='full', examples=16)
    require(train['tokens'] == 638, 'training')
    fit, val = (one('fit01', k) for k in ('fit', 'validation'))
    for row in (fit, val):
        require(set(row['scores']) == set(names) and row['error'] > 0 and
                max(row['scores'][a] for a in names if a != 'groups') <= row['oracle'] + 1e-5,
                'span bound')
    print('# From state prediction to emitted functions\n')
    print('State error removed relative to a two-pass exit. The four-vector projection '
          f"with access to the true answer removes {100*fit['oracle']:.2f}% on training and "
          f"{100*val['oracle']:.2f}% on validation. Groups can leave this span.\n")
    print('| Schedule | Train | Validation | Next token /163 | Loss | End /16 | Parse /16 | Native /16 | YES /16 | Facts /15 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for a in ['full', 'twice', *names]:
        run, key = dict(full=('visits01', 'v111'), twice=('exit01', 'twice')).get(a, ('fit01', a))
        scores = read(RAW / f'{run}_{key}.score.json')
        active = one(run, 'active', arm=key)
        forced = one('fit01', 'forced', arm=a, examples=4)
        require(forced['tokens'] == 163 and 0 <= forced['hits'] <= 163 and
                isfinite(forced['nll']) and len(active['top']) == len(scores['items']) == 16, 'samples')
        totals = scores['totals']
        for k in ('ended', 'native_grammar', 'pass_native'):
            require(totals[k] == sum(q[k] for q in scores['items'].values()), 'counts')
        fractions = ('– | –' if a == 'full' else '0% | 0%' if a == 'twice' else
                     ' | '.join(f"{100*s['scores'][a]:.2f}%" for s in (fit, val)))
        print(f"| {a} | {fractions} | {forced['hits']} | {forced['nll']:.3f} | {totals['ended']} | "
              f"{totals['native_grammar']} | {totals['pass_native']} | {active['top'].count(146946)} | {active['kept']} |")
    print('\nTraining and validation use correct prefixes (638 and 163 next tokens). '
          'Loss is mean validation cross entropy. The next three columns use free development generation. '
          'YES counts first choices on all factual prompts, including the one already missed by the base.')


if __name__ == '__main__':
    report()
