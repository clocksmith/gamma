"""Render the independently checked replay, with token changes and activation costs."""
from pathlib import Path
import json

def table(head, rows):
    print('\n| ' + ' | '.join(head) + ' |')
    print('|' + '|'.join(['---'] + ['---:'] * (len(head) - 1)) + '|')
    for record in rows:
        assert len(record)==len(head)
        print('| ' + ' | '.join(map(str, record)) + ' |')


def report(r, setup):
    print('# One resident model, three edited projections\n')
    print('The [protocol](PLAN.md) covers the same eight Hemlock development functions throughout. '
          'A pass requires termination, a valid parse and the right result on all 324 argument pairs. '
          'Converted gives credit after the existing output translation. '
          'Changed counts functions whose token sequence differs from the original run for that treatment.')
    order=('base','library','fused','idle','sibling','cross','real','shift','no-spin','no-wave','side','shots')
    answers=r['answers']
    assert set(order)==set(answers)
    rows=[]
    for k in order:
        x=answers[k]
        f=x['facts']
        rows.append([k,x['native'],x['semantic'],len(x['changed_vs_previous']),
                     f['binary'],len(f['lost']),f['full'],len(f['lost_full'])])
    table(['Arm','Pass /8','Converted /8','Changed /8','Binary /16','Lost','Full /16','Lost'],rows)
    print('\nBinary compares the two answers directly. Full permits any next token. '
          'Lost counts original successes lost, even if a different probe improved. '
          'The library and fused arms use the same two-bit LoRA. '
          'The no-spin and no-wave arms delete fitted terms. Only shift was refitted for translation alone.')
    v=r['verification']
    c=v['changes']
    def result(name): return 'passed' if r[name] else 'failed'
    print('\n## What survived the change\n')
    print(f"The sibling behavior check {result('behavior')}. The token identity check {result('identical')}. "
          f"The strict speed check {result('speed')}. "
          f"{c['under20']}/{c['n']} verified calls finished in under 20 ms. "
          "Entry from BF16 and return to BF16 are separate.")
    table(['Operation','Count','Median ms','p99 ms','Maximum ms'],
          [['All changes',c['n'],f"{c['median_ms']:.3f}",f"{c['p99_ms']:.3f}",f"{c['max_ms']:.3f}"],
           ['ABC to BC',c['peels'],f"{c['peel_median_ms']:.3f}",'—',f"{c['peel_max_ms']:.3f}"]])
    assert v['exact'] and v['oldest_equals_direct']
    print(f"\nEntry took {c['entry_ms']:.3f} ms. The state after removing A matched direct BC "
          "on the registered hashes and factual logits. All three maps address one task. "
          "The last full checkpoint digest and base factual scores matched their initial values.")
    table(['Owner','One-time registration ms','Exit to BF16 ms'],
          [[k,f"{x['registration']['registration_ns']/1e6:.3f}",f"{v['exit_ms'][k]:.3f}"]
           for k,x in setup['registry'].items()])
    print(f"\nLoRA expansion took {setup['lora_decode_ns']/1e6:.3f} ms and occupied {setup['lora_bytes']:,} bytes. "
          'Each integer owner registered a three-packet menu. The side arm here uses the full integer grid. '
          'Its index is different from the smaller index in the [third-head experiment](../head_service/PLAN.md).')
    print('\n## One batch per method\n')
    print('The order is fixed. Select includes any transition from the previous state. '
          'Disconnect disables the reader and need not undo its weights. '
          'Generation includes prefill and decoding. The projection column counts a subset of generation time. '
          'These single observations cannot establish a speed advantage.')
    rows=[]
    for k in order:
        x=answers[k]['cost']
        rows.append([k,x['input_tokens'],x['emitted'],f"{x['cache_bytes']:,}",
                     f"{x['enter_ms']:.3f}",f"{x['generation_s']:.3f}",
                     f"{x['projections_s']:.3f}",f"{x['release_ms']:.3f}"])
    table(['Arm','Prompt tokens','Emitted','Cache bytes','Select ms','Generation s','Projections s','Disconnect ms'],rows)
    print('\nRaw timing and preservation checks are in [the audit](audit.json). '
          'The [offline scorer](judge_phase.py) uses private token streams. '
          'The [independent verifier](audit_phase.py) checks the commitments, scores and timing from public records.')


if __name__=='__main__':
    root=Path(__file__).resolve().parent
    report(json.loads((root/'audit.json').read_bytes()),json.loads((root/'phase-session/probes.json').read_bytes()))
