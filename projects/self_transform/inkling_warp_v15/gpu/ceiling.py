"""Optimistic installation budgets from complete pairs. No new timing or decision rule."""
from pathlib import Path
from statistics import median
import json
import sys
from scale_report import stage, check


def report(root):
    timings = []
    pauses = 0
    missed = 0
    for s in range(3):
        trials, _, _ = stage(root, s)
        timings.append(trials)
        events = [json.loads(line) for line in (root / f'stage{s}.jsonl').read_text().splitlines()]
        previous = 0
        for r in events:
            if r['event'] == 'window':
                check(previous % 2 == 0 and not 35000 <= r['phase'] < 865000 and
                      r['ms'] == (935000-r['phase']) % 900000, 'window')
                pauses += r['ms']
            if r['event'] == 'row':
                previous += 1
                missed += int(r['kind'] != 'verify' and any(r['other']))
        check(previous == 212, 'row count')
    print('# How much time could installation spend?\n')
    print('Assume the installed version runs all blocks as fast as A, with zero non-block costs on both sides. '
          'For N traces the combined install and removal allowance is N × (0.95 B − A). '
          'A negative allowance rules out a 5% gain at those clocks even with free switching. '
          'Each column takes a median after computing the contrast inside each quiet reciprocal unit. '
          'This is a sensitivity calculation on a 32-token trace.\n')
    print('| Packed rank | Quiet /12 | Ideal reduction vs B | 1 trace ms | 4 traces ms | 8 traces ms | 16 traces ms |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for k in (2, 4, 8, 16):
        pairs = []
        for j in range(12):
            rows = [d['pair', 'packed'+str(k), j, f] for d in timings for f in (0, 1)]
            if any(any(r['other']) for r in rows):
                continue
            a, b = [sum(t[arm ^ int(first)] for r in rows for first, t in
                        zip(r['order'], r['spans'], strict=True))/2e6 for arm in [0, 1]]
            pairs.append((100*(1-a/b), .95*b-a))
        if not pairs:
            print(f'| {k} | 0 | — | — | — | — | — |')
            continue
        gain, room = map(median, zip(*pairs))
        print(f'| {k} | {len(pairs)} | {gain:.3f}% | '+' | '.join(f'{n*room:+.2f}' for n in (1,4,8,16))+' |')
    print(f'\nMeasured rows with other provider work {missed}/612. '
          f'Scheduled waits before pairs totalled {pauses/1000:.3f} s across stages.')


if __name__ == '__main__':
    report(Path(sys.argv[1]))
