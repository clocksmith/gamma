"""Check that the three two-pass arms used the original corresponding inputs."""
from recount import json, read, RAW, ST14, require, digest
from fit_report import replay


def matched():
    src = ST14 / 'receipts'
    require(digest(src / 'reference.jsonl') ==
            '62d0d2ab1f50823bfa1b876a7f32f98c28fba4e645a01efbfe3c0de180782ea5', 'reference')
    replay('ordinary01', 'ordinary')
    print('\n## What changed with depth\n')
    print('Three-pass observations come from ST14 (base, four examples) and Arm V (Q/K/V). '
          'Prompt token counts sum over requests before trie sharing. '
          'Cold generation clocks are descriptive. Each row is one set of 16 requests.\n')
    print('| Input | Passes | Prefix tokens | Unique nodes | Generated | Ended | Parsed | Solved | Cache B | Seconds |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    survivors = {}
    for name, full, short in [
        ('Base', (src, 'reference', 'base'), ('ordinary01', 'base2')),
        ('Four examples', (src, 'reference', 'shots'), ('ordinary01', 'shots2')),
        ('Q/K/V', (RAW, 'visits01', 'v111'), ('exit01', 'twice'))
    ]:
        expected = None
        for depth, (path, run, arm) in [(3, full), (2, (RAW, *short))]:
            events = [v for v in map(json.loads, (path / (run+'.jsonl')).read_text().splitlines())
                      if v.get('arm') == arm]
            batches = [(q['n'], q['prefix'], q['nodes']) for q in events if q['event'] == 'batch']
            require(sum(x[0] for x in batches) == 16 and expected in (None, batches), 'prompt batches')
            expected = batches
            summary, = [q for q in events if q['event'] == 'decode']
            score = read(path / (('' if path == src else run+'_') + arm + '.score.json'))
            t = score['totals']
            require(summary['sha'] == score['sha256']['predictions'] and
                    t['tokens'] == summary['tokens'] and t['cases'] == 16, 'decode')
            for k in ('tokens','ended','native_grammar','pass_native'):
                require(t[k] == sum(q[k] for q in score['items'].values()), 'count')
            if depth == 2:
                probes, = [v for v in events if v['event'] == 'active']
                require(probes['top'] == [146946]*16, 'constant YES')
                survivors[name] = {k for k, r in score['items'].items() if r['pass_native']}
            print(f"| {name} | {depth} | {sum(x[1] for x in batches):,} | {sum(x[2] for x in batches):,} | "
                  f"{t['tokens']} | {t['ended']} | {t['native_grammar']} | {t['pass_native']} | "
                  f"{summary['cache']:,} | {summary['seconds']:.2f} |")
    for label in ('Four examples', 'Q/K/V'):
        print(f"\nTwo-pass survivors with {label.lower()} — {', '.join(sorted(survivors[label]))}.")


if __name__ == '__main__':
    matched()
