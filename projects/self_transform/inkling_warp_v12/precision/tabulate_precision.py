"""Generate the comparison without reading the model."""
from pathlib import Path
import json,math
from judge_precision import NAMES


def make():
    v=json.loads(Path('precision-verdict.json').read_bytes())
    print('# Moving the words that the original grid skipped')
    print('\nA is the 4,092-byte GQA sibling program. Q is the 4,092-byte two-bit LoRA merged into the same three projections. Each has its own target. The model runs only with single-precision projections. The isolated errors use a separate double-precision target.')
    print('\n| Program and site | Skipped words | Disabled pairs | Previously skipped words changed | Previously eligible words changed |')
    print('|---|---:|---:|---:|---:|')
    for arm,item in v['arms'].items():
        for i,d in item['metrics']['reverse']['projection']['sites'].items():
            p=f"{d['excluded']//2:,}" if arm=='A' else '—'
            print(f"| {arm} at {i} | {d['excluded']:,} | {p} | {d['changed_excluded']:,} | {d['changed_eligible']:,} |")
    print('\n## Isolated products')
    print('\nRMS values over the original three recurrent calls at layer 11, three at layer 17 and one at layer 23. Each method sees identical gated inputs. Weight is RMS entry error. Old and skipped are separate contributions to projection error from the old eligible and excluded addresses. They need not add in quadrature. Matrix evaluates the deployed weights with double-precision arithmetic. Live product additionally includes the actual single-precision multiplication. The final column normalizes live RMS by the intended movement RMS.')
    print('\n| Program | Method | Weight | Old | Skipped | Matrix | Live product | Max product | Relative |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for arm,item in v['arms'].items():
        for method in NAMES:
            p=item['metrics'][method]['projection']
            print(f"| {arm} | {method} | {p['weights']['rms']:.4g} | {p['old_eligible']['rms']:.4g} | {p['old_excluded']['rms']:.4g} | {p['matrix']['rms']:.4g} | {p['product']['rms']:.4g} | {p['product']['max']:.4g} | {100*p['product']['rms']/p['aim']['rms']:.5f}% |")
    print('\n## Predictions')
    print('\nFull 200,058-way score vectors against each program’s FP32 target at eight request ends, one fixed comma-versus-colon cue and sixteen independent factual probes. Facts gives YES/NO accuracy. Lost counts previously correct probes that became wrong. The target row can itself lose a fact versus the original model.')
    print('\n| Program | Method | Requests RMS | Requests max | Changed top /8 | Cue RMS | Comma minus colon | Factual RMS | Facts /16 | Lost |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for arm,item in v['arms'].items():
        for method in NAMES:
            d=item['metrics'][method]
            r=d['requests']
            print(f"| {arm} | {method} | {r['rms']:.6g} | {r['max']:.6g} | {r['top_changes']} | {d['cue']['rms']:.6g} | {d['cue']['gap']:.6f} | {d['facts']['rms']:.6g} | {len(d['facts']['correct'])} | {len(d['new_lost'])} |")
    print('\n## Complete functions')
    print('\nEvery successful body must terminate and satisfy 324 integer input pairs. Position counts include termination when present. Unequal lengths count unmatched positions in the denominator.')
    print('\n| Program | Method | Same IDs at position | Same entire answers /8 | Correct /8 | Different |')
    print('|---|---|---:|---:|---:|---|')
    for arm,item in v['arms'].items():
        for method in ('target','s23','reverse'):
            r=item['metrics'][method]['free']
            print(f"| {arm} | {method} | {r['same']}/{r['total']} | {r['equal_functions']} | {r['correct']} | {', '.join(r['differences']) or '—'} |")
    print('\n## Decision')
    for arm,item in v['arms'].items():
        misses=[k for k,c in item['tests'].items() if not c]
        ratio=lambda k,t:item['metrics']['s23'][k][t]/item['metrics']['reverse'][k][t]
        old=item['metrics']['s23']['projection']['product']['rms']
        new=item['metrics']['reverse']['projection']['product']['rms']
        print(f"\n{arm} {'passed' if not misses else 'failed'}. Original skip RMS divided by reverse RMS was {old/new:.3f} for actual products and {ratio('requests','rms'):.3f} for request logits. Failed checks were {', '.join(misses) or 'none'}.")
    print(f"\nThe joint numerical test {'passed' if v['passes'] else 'failed'}. The process took {v['elapsed']:.2f} seconds. Peak RSS was {v['high_kib']:,} KiB. The captured inputs occupy {v['captured']:,} bytes. The diagnostic virtual projections occupied {v['virtual']:,} bytes in addition to the {v['active']:,} live bytes. All three temporary variants were released before each arm’s first physical change. The process also used double-precision, logit, interpreter and model workspace.")


if __name__=='__main__':make()
