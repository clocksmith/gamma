"""Reuse the existing physical checks, binding them to exactly one new source closure."""
import argparse
import json
from pathlib import Path
import sys
from hashlib import sha256

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'resident'))
import verify_run
from compare import records, check, summary

SOURCE = '118b7031350a736e9a7feca4f70bec5f1c61437ee22863c51470969d90e53feb'
OLD = 'f490ae16ee70e59c9ec84ad3ca51e4b094cbf372b054960b729bc658e1e00339'


def verify(root, run, smoke, original, truth):
    assert verify_run.WORKER == OLD
    verify_run.WORKER = SOURCE
    try:
        io = verify_run.checker()
        assert io['WORKER'] == SOURCE
        result = io['verify'](root, run, smoke, original, truth)
        result['traffic'] = verify_run.check_traffic(io['load'](run/'events.jsonl'), smoke)
        return result
    finally:
        verify_run.WORKER = OLD


def paired(candidate):
    prior = HERE.parent/'resident/direct-history.zip'
    left, a = records(prior)
    right, b = records(candidate)
    assert left[0]['source'] == OLD and right[0]['source'] == SOURCE
    assert a['traffic'] == b['traffic']
    matches = check(left, right)
    def total(rows, audit):
        fields = ('setup','thread_ms','role_ms','feedback','adaptation_subset_ms','request',
                  'cold','warm_load','removal_ms','repeat_ms','provider','scores')
        return {**summary(rows,audit), **{k:audit[k] for k in fields}}
    result = dict(matches=matches,reference=total(left,a),candidate=total(right,b))
    for key in ('scores', 'uploads', 'visits'):
        assert result['reference'][key] == result['candidate'][key]
    result['archives'] = [sha256(p.read_bytes()).hexdigest() for p in [prior,candidate]]
    return result


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Enable assertions')
    parser=argparse.ArgumentParser()
    parser.add_argument('run', type=Path)
    parser.add_argument('save', type=Path)
    parser.add_argument('--original', action='store_true')
    parser.add_argument('--smoke', action='store_true')
    parser.add_argument('--compare', action='store_true')
    parser.add_argument('--truth', type=Path)
    args=parser.parse_args()
    if args.compare:
        assert not args.original and not args.smoke and not args.truth
        data = paired(args.run)
        output = json.dumps(data,sort_keys=True,indent=2).encode() + b'\n'
        print(data['matches'], data['candidate']['request'])
    else:
        assert args.smoke == (args.truth is None)
        data = verify(HERE.parent/'receipts', args.run, args.smoke, args.original, args.truth)
        output = verify_run.checker()['packed'](data)
        print(data['attempts'], data['traffic'], data['request'])
    with args.save.open('xb') as f:
        f.write(output)
