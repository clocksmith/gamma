"""Independent two-token checks before measuring simultaneous corrections."""
import json
import sys
from pathlib import Path
from scale_report import ARM, HOME, sha256, check


def smoke(path):
    for i, blocks in enumerate([6, 36, 6]):
        def rows(folder):
            return list(map(json.loads, (folder / f'stage{i}.jsonl').read_text().splitlines()))
        events = rows(path)
        old = rows(path.parent / 'twincheck1')
        def log(key):
            return [x for x in events if x['event'] == key]
        check(events[0]['mode'] == 'check' and events[-1]['event'] == 'complete', 'incomplete')
        check(all(r['stage'] == i and r['event'] not in ('gpu_error', 'guard') for r in events), 'device')
        check(all(events[0][k] == old[0][k] for k in ('node', 'hash', 'trace', 'packet', 'gpu', 'vendor', 'arch')), 'origin')
        for rank, q in zip((1, 2, 4, 8, 16), log('kernel'), strict=True):
            src = (HOME / ('rank1.wgsl' if rank == 1 else 'packed.wgsl')).read_text().replace('RANKu', str(rank)+'u')
            check(q['rank'] == rank and q['digest'] == sha256(src.encode()).hexdigest(), 'kernel')
        for (name, active), r in zip(((a, b) for a in ARM for b in (True, False)), log('math'), strict=True):
            check((r['kind'], r['test']) == (name, active), 'math order')
            check(0 <= r['err'] < 1.e-4 and r['peak'] > 0 if active else r['err'] == r['peak'] == 0, 'arithmetic')
        ref, = [x for x in old if x['event'] == 'row']
        edge, = [x for x in old if x['event'] == 'boundary']
        for arm, r, b in zip(ARM, log('row'), log('boundary'), strict=True):
            check(arm == b['arm'] == r['arm'] and r['kind'] == 'verify', 'variant')
            check(edge['sha'] == b['sha'] == b['twin'] and edge['bytes'] == b['bytes'], 'boundary')
            check(r['top'] == ref['top'] and r['logitDigest'] == ref['logitDigest'], 'continuation')
            count = int(arm[6:]) if arm.startswith('serial') else 1
            check(r['calls'] == 4 * blocks and r['hits'] == 2 * blocks * count, 'dispatch')
            check(r['gttFree'] >= 12 << 30 and r['ramAvailable'] >= 32 << 30 and r['rejected'] == 0, 'headroom')
        check(events[-1]['peak'] <= 13 << 30, 'memory')
        print(f"Stage {i} passed all eight configurations. Largest nonzero error "
              f"{max(r['err'] for r in log('math')):.6g}. Peak tracked bytes {events[-1]['peak']:,}.")


if __name__ == '__main__':
    smoke(Path(sys.argv[1]))
