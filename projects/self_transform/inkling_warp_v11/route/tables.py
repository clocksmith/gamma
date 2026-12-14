"""Build the complete two-method comparison and timing summary from the locked receipts."""
import json
from pathlib import Path

def read(name):return json.loads(Path(name).read_text())
def combined():
    verdict=read('verdict.json')
    meta=read('audit.json')
    bf=read('../bithead/audit.json')
    fixed=read('runs/frozen.json')
    timings=read('../bithead/runs/timings.json')
    out={}
    for name,rec in verdict['arms'].items():
        if name in ('FQ01','FQ_raw','E8'):
            mode={'FQ01':'fit','FQ_raw':'uncorrected','E8':'external'}[name]
            data=meta['readout'][mode]
            train='fit' if mode=='fit' else 'uncorrected'
            j=fixed[train]['selected']
            pick=fixed[train]['choices'][j]
            # E8 shares the uncorrected code selection. The two scoring functions
            # differ because only the in-place one includes residual checkpoint bits.
            info=dict(byte_count=18496,extra=data.get('expanded_bytes',0),setting=j,
                      training=pick['training'],selection=pick['select'],
                      prep_s=meta['preparation_s'][train],read_ns=data['single_ns'],setup_ns=data['prepare_ns'],
                      batch_ns=data['batch_ns'],changed=data.get('retention',{}).get('changed'),
                      diff=data['single_changes'])
        else:
            data=timings[name]
            locked=read('../bithead/runs/locked.json')
            k=locked['chosen'].get(name)
            row=locked['records'][name][k] if k is not None else {}
            info=dict(byte_count=data['payload_bytes'],extra=data['decoded_task_bytes'],setting=k,
                      training=row.get('fit'),selection=row.get('select'),prep_s=bf['task_choice_seconds'].get(name),
                      read_ns=data['single_total_ns'],setup_ns=data['load_ns']+data['prepare_ns'],
                      batch_ns=data['batch_ns'],changed=data.get('retention',{}).get('changed'),
                      diff=data['single_changes'])
        out[name]=dict(**info,**rec)
    return out

def show():
    results=combined()
    audit=read('audit.json')
    other=read('../bithead/audit.json')
    gate=read('verdict.json')
    assert gate['scope']=='development_only' and gate['holm_family_size']==16
    print('# Serving 64 destinations on Inkling 2 Mini\n')
    print('Scores come from 1,024 CLINC150 development requests in 64 equally sized classes. '
          'Each arm uses the same allowed destination IDs, and all Inkling arms use the same '
          'unchanged upstream model. The two runs reproduced the packed hidden states and '
          'the complete starting head digest. Every selected model was locked before computing '
          'assessment features. The training split supplied 512 fit and 256 selection examples.\n')
    print('| Candidate | Smallest margin against the eight controls | Largest adjusted p | Quality | Retention |')
    print('|---|---:|---:|---|---|')
    for key,record in [('BF01',other),('FQ01',audit)]:
        items=[gate['comparisons'][key][a] for a in gate['controls']]
        least=min(row['accuracy_difference_pp'] for row in items)
        largest=max(row['holm_adjusted_p'] for row in items)
        status=['pass' if flag else 'fail' for flag in [gate['quality_gate'][key],record['retention_pass']]]
        print(f'| {key} | {least:+.2f} pp | {largest:.5g} | {status[0]} | {status[1]} |')
    print('\n## All 27 arms\n')
    print('Each setting was chosen by training-source selection count alone. Columns give correct '
          'requests at the three stages. Readout time averages 1,024 separate calls on cached '
          'features. It omits the transformer. Probe changes count unrestricted next-token winners '
          'against the original head on 16 unrelated prompts. A dash means unmeasured or inapplicable.\n')
    print('| Arm | Fit | Select | Assess | Accuracy | Packet B | Fit s | Readout µs | Changed probes |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    def showv(x,s=''):return '–' if x is None else format(x,s)
    for k,z in results.items():
        print(f"| {k} | {showv(z['training'])} | {showv(z['selection'])} | {z['correct']} | "
              f"{z['correct']*100/1024:.2f}% | {z['byte_count']:,} | {showv(z['prep_s'],'.4f')} | "
              f"{z['read_ns']/1.024e6:.2f} | {showv(z['changed'])} |")
    print('\nFQ_raw uses the code selected for E8, which explains their common selection figures. '
          'FQ_raw deploys that code with the original folded weights. E8 performs external classification. '
          'The measured in-place FQ01 scores were also reproduced by decoding its packet outside the head. '
          'Thus even a gain against LoRA cannot establish a benefit from writing the result in place.\n')
    for key in gate['primaries']:
        print(f'## {key} minus each alternative\n')
        print('The adjusted probabilities use one Holm family of 16 one-sided sign tests across '
              'classes. The other rows are descriptive. Ties are excluded from each test.\n')
        print('| Comparator | Net pp | Corrected | Newly wrong | Classes won / tied / lost | Adjusted p |')
        print('|---|---:|---:|---:|---:|---:|')
        for k,r in gate['comparisons'][key].items():
            p=showv(r.get('holm_adjusted_p'),'.4g')
            print(f"| {k} | {r['accuracy_difference_pp']:+.2f} | {r['corrected']} | {r['broken']} | "
                  f"{r['classes_won']} / {r['classes_tied']} / {r['classes_lost']} | {p} |")
        print()
    print('## Resource checks\n')
    print(f"FQ01 feature extraction used {audit['train_hidden_s']:.2f} s for fitting and selection "
          f"and {audit['assessment_hidden_s']:.2f} s on assessment. Fresh assessment with the "
          f"program installed used {audit['live_s']:.2f} s. Process peak was "
          f"{audit['peak_rss_kib']/2**20:.2f} GiB for the combined run. Full elapsed time was "
          f"{audit['total_s']:.2f} s. The two processes matched {audit['blocks_matched']} batch "
          f"hashes before replay. See [BF01 accounting](../bithead/TABLES.md) for the other process.\n")
    print('| FQ01 transition component | Median ms | p90 ms | Max ms |')
    print('|---|---:|---:|---:|')
    for label in ('preflight_ns','write_ns','verification_ns','total_ns'):
        q=audit['switches'][label]
        print('|',label[:-3],'|',' | '.join(f'{q[k]/1e6:.4f}' for k in ('median','p90','maximum')),'|')
    print(f"\n{audit['under20']}/100 transitions finished below 20 ms. The two programs alternated "
          "on the same 64 rows. Checks cover those 294,912 bytes during the run, with a full head "
          "hash before and after. This is a CPU implementation with tagged integer rows. "
          "It does not time changes to recurrent Q16 projection matrices.\n")
    print('| Added arm | Extra decoded weights B | Setup ms | Batch ms | Serial decisions changed |')
    print('|---|---:|---:|---:|---:|')
    for k in ['FQ01','FQ_raw','E8']:
        r=results[k]
        print(f"| {k} | {r['extra']:,} | {r['setup_ns']/1e6:.3f} | {r['batch_ns']/1e6:.3f} | {r['diff']} |")
    print('\nSetup here covers install with verification or external code expansion. The shared '
          'E8 alphabet includes the zero vector. Numeric workspace includes selected rows, '
          'a 589,824-byte FP32 scoring view, reductions, activations and the optimizer. '
          'Neither variant requires a saved clean matrix for its inverse.')
if __name__=='__main__':show()
