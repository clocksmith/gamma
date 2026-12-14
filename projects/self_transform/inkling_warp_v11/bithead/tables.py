"""Recount and present the complete development comparison. No winner selection from assessment."""
from pathlib import Path
import json


def read(p):
    return json.loads(Path(p).read_text())


def table():
    gate=read('verdict.json')
    roster=read('roster.json')
    audit=read('audit.json')
    choices=read('runs/locked.json')
    times=read('runs/timings.json')
    print('# One 64-way classification decision per request\n')
    print('Development data from CLINC150. The 64 desk codes are arbitrary. '
          'The unadapted model lacks these assignments. All trained methods have 512 fit and '
          '256 selection cases. Assessment uses the same 1,024 separate public validation '
          'requests for every arm. The first maximum over four selection settings wins. '
          'These are predictions from an allowed set of one-token codes.\n')
    print('## Decisions and costs\n')
    print('Settings are zero-based. The combined fitting times include all settings for one arm. '
          'Reused work is charged to each arm. Single scoring times measure only the readout '
          'per request, including Python and dispatch overhead. A dash indicates inapplicable '
          'or unmeasured costs. Probes compare unrestricted next-token winners against the base.\n')
    print('| Arm | Setting | Fit /512 | Selection /256 | Assess /1,024 | Program B | Fit s | Scoring µs | Changed probes /16 |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for arm in roster['arms']:
        row=times[arm]
        outcome=gate['arms'][arm]
        if arm=='base':
            fit,sel,j,sec='–','–','–','–'
        else:
            j=choices['chosen'][arm]
            v=choices['records'][arm][j]
            fit,sel=v['fit'],v['select']
            sec='%.4f'%audit['task_choice_seconds'][arm]
        print(f"| {arm} | {j} | {fit} | {sel} | {outcome['correct']} | {row['payload_bytes']:,} | "
              f"{sec} | {row['single_total_ns']/1024/1000:.2f} | {row.get('retention',{}).get('changed','–')} |")
    print('\n## BF01 relative to each alternative\n')
    print('Gains and losses are individual requests. The one-sided test counts how many of the 64 '
          'classes improved versus worsened. The adjusted column uses the first eight-comparison '
          'family. All other comparisons are descriptive. The separate [joint check](../route/PLAN.md) '
          'uses a wider family and controls which program, if any, qualifies for transfer.\n')
    print('| Compared with | Gained | Lost | Net pp | Classes won / tied / lost | Adjusted p |')
    print('|---|---:|---:|---:|---:|---:|')
    for name,rec in gate['comparisons'].items():
        p='%.4g'%rec['holm_adjusted_p'] if rec['in_holm_family'] else '–'
        print(f"| {name} | {rec['corrected']} | {rec['broken']} | {rec['accuracy_difference_pp']:+.2f} | "
              f"{rec['classes_won']} / {rec['classes_tied']} / {rec['classes_lost']} | {p} |")
    print('\nQuality criterion on all eight comparisons **%s**. '
          'BF01 retention criterion **%s**. The complete head and all checked scores '
          'returned exactly after the inverse.\n'%tuple('passed' if f else 'failed'
                    for f in [gate['quality_gate'],audit['retention_pass']]))
    print('## Lifecycle\n')
    print(f"Model loading took {audit['model_load_s']:.3f} s. The common fit and selection "
          f"forward took {audit['fit_selection_hidden_s']:.3f} s. The assessment forward took "
          f"{audit['assessment_hidden_s']:.3f} s, or {audit['assessment_hidden_s']*1000/1024:.2f} ms "
          f"per request in packed batches. The fresh pass with BF01 installed, including scoring, "
          f"took {audit['warm_replay_s']:.3f} s. The model-free TF-IDF control does not require "
          "these hidden states. This experiment cannot show single-request end-to-end latency.\n")
    print(f"Process peak {audit['max_rss_kib']/2**20:.2f} GiB. Total run {audit['total_s']:.2f} s, "
          f"including shared fitting and checks. The score cache holds {1792*2304*4:,} bytes of "
          "FP32 hidden states if all three parts coexist. We release the training states before "
          "assessment. The model already contains the output matrix. Selected rows occupy 294,912 "
          "bytes. Each FP32 selection view takes 589,824 bytes. BF01 forms this view per call, "
          "while resident LoRA uses one for the evaluation interval. Repeating the view creation "
          "is charged to the BF01 readout. For low-rank arms add decoded FP32 factors when "
          "resident, including for packed variants. Costs below exclude the common model, "
          "runtime, Python containers and allocator slack.\n")
    print('| Arm | Packet B | Decoded task tensor B | Prepare ms | Batch ms | Serial vs batch changes |')
    print('|---|---:|---:|---:|---:|---:|')
    for k in roster['arms']:
        r=times[k]
        storage=r['decoded_task_bytes']
        print(f"| {k} | {r['payload_bytes']:,} | {storage if storage is not None else '–'} | "
              f"{(r['load_ns']+r['prepare_ns'])/1e6:.3f} | {r['batch_ns']/1e6:.3f} | {r['single_changes']} |")
    cases=[json.loads(z) for z in Path('trace.jsonl').read_text().splitlines()]
    prep=next(z for z in cases if z['event']=='component_pins')
    assert prep['invalid']['count']==4
    print('\n## Switching\n')
    print(f"The 100 measured transitions use row subsets of a single program. {audit['under_20_ms']}/100 "
          f"were under 20 ms. The separately prepared reference table costs {prep['check_bytes']} "
          f"bytes and took {prep['preparation_s']:.4f} s to build along with three component packets "
          f"of {prep['component_bytes']:,} bytes combined. The packet covers the entire mask. "
          "The starting tensor and expected row digests bind every step. The inverse uses the current weights and "
          "the same sign bits. No clean rows are stored. The independent full-head check takes "
          f"{audit['base_check_s']:.3f} s at startup. It is outside individual row checks.\n")
    print('| CPU operation | Median ms | p90 ms | Max ms |')
    print('|---|---:|---:|---:|')
    for key in ('preflight_ns','write_ns','check_ns','elapsed_ns'):
        info=audit['transitions'][key]
        print('|',key[:-3],'|',' | '.join(f'{info[q]/1e6:.4f}' for q in ('median','p90','maximum')),'|')


if __name__=='__main__':
    table()
