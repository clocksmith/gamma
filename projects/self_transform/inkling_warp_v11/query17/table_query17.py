"""Report the site intervention, ablations, cost and retention separately."""
from pathlib import Path
import json
from batches import GROUPS

def load(file):return json.loads(file.read_text())
def cell(r):return f"{r['correct']} / {r['ordered']} / {r['complete_pairs']}"
def report(folder=Path('runs'),prior=Path('../duel/runs')):
    files=[(g,folder/(g+'.receipt.json')) for g in GROUPS]
    records={g:load(path) for g,path in files if path.exists()}
    if not records:raise ValueError('no measured cohorts')
    print('# Recurrent query versus recurrent output\n')
    print('New fits use a query projection in layer 17 and a final output projection in layer 23. '
          'Both controls change the output projections of 17 and 23. Each fit sees the same 48 training '
          'decisions per group. A run is triggered by fewer than 22 ordered training pairs at the output SVD endpoint.\n')
    print('| Cohort | Output SVD ordered /24 | Query test |')
    print('|---|---:|---|')
    for group,_ in files:
        old=prior/(group+'.receipt.json')
        ordered=load(old)['arms']['svd_lora']['ordered'] if old.is_file() else None
        status='run' if group in records else ('pending control' if ordered is None else
                ('trigger absent' if ordered>=22 else 'eligible, untested'))
        print(f"| {group} | {ordered if ordered is not None else '–'} | {status} |")
    print('\nCells below show **correct decisions / ordered pairs / pairs with both decisions correct**. '
          'Training denominators are 48 / 24 / 24. Assessment denominators are 32 / 16 / 16. '
          'Unrelated decisions are binary. A change to a previously incorrect answer is distinguished '
          'from the loss of a previously correct answer. Results are development measurements.\n')
    for group,r in records.items():
        if group != next(iter(records)):print()
        print(f"## {group}\n")
        print(f"Training with the output adapter gave {cell(r['output_fit'])} "
              f"(loss {r['output_fit']['bce']:.4f}). The query adapter gave {cell(r['query_fit'])} "
              f"(loss {r['query_fit']['bce']:.4f}).\n")
        print('| Arm | Assessment | Corrected vs base | Newly wrong | Retained correct /16 |')
        print('|---|---:|---:|---:|---:|')
        for a in ['base','svd_lora','plain_lora','query','only_query','only_output','base3','query3',
                  'integer3','restored3','icl4','icl8','facts','ridge','contrast','role_ridge','role_contrast','focused','fp16']:
            if a not in r['decisions']:continue
            z=r['decisions'][a]
            probes=r['retention'].get(a,{}).get('correct','–')
            print(f"| {a} | {cell(z)} | {len(z['corrected_ids'])} | {len(z['broken_ids'])} | {probes} |")
        print('\nThe *base* matches the output study. The query matrix still holds the original '
              'values. *Only query* and *only output* remove a term after training the two together. '
              'Names ending in 3 refer to a separate state where the query projection has also '
              'been converted once to row-scaled integers. Query3 uses the live unmerged adapter, '
              'and integer3 uses a reversible merge of its byte factors.\n')
        flags=['pass' if r[k] else 'fail' for k in ['fit_pass','site_pass','query_pass']]
        print(f"Fit criterion **{flags[0]}**. Site advantage **{flags[1]}**. "
              f"Site advantage with evidence for a query contribution **{flags[2]}**.\n")
        print('| Change | Decisions flipped | Probe flips | Max absolute logit gap change |')
        print('|---|---:|---:|---:|')
        for k,v in r['comparisons'].items():
            print(f"| {k.replace('__',' to ')} | {len(v['changed'])} | {len(v['retention'])} | {v['max_gap']:.6g} |")
        print('\n| Operation | Arithmetic + refresh (ms) | Check (ms) | Total (ms) |')
        print('|---|---:|---:|---:|')
        for key in ['install','inverse']:
            z=r[key]
            print(f"| {key} | {z['change_s']*1000:.3f} | {z['check_s']*1000:.3f} | {z['total_s']*1000:.3f} |")
        info=r['ready']
        print(f"\nThe {r['total_s']:.2f} s run peaked at {r['peak_kib']/2**20:.2f} GiB. "
              f"The training cache used {r['prefix_bytes']:,} B. Training after initialization took "
              f"{r['fit_s']:.2f} s. The two edited matrices used {info['both_codes']:,} B of codes, "
              f"{info['both_scales']:,} B of scales and {info['both_views']:,} B of refreshed "
              f"FP32 compute views. The fixed third projection used {info['fixed_output_bytes']:,} B. "
              "The 43,104-byte Q801 packet includes the multipliers and digest. Decimal timings "
              "describe one transition each, with no distributional speed claim.\n")
        print('| Arm | Model seconds for 32 decisions | Model seconds for 16 probes |')
        print('|---|---:|---:|')
        for a,(d,k) in r['test_s'].items():print(f'| {a} | {d:.3f} | {k:.3f} |')
        print('\nEach pair of times includes the full packed forward, excluding tokenization and '
              'the creation of the parent index. See [the cohort receipt](runs/'+group+'.receipt.json) '
              'for all case identifiers, matrix hashes and per-stage costs.')
if __name__=='__main__':report()
