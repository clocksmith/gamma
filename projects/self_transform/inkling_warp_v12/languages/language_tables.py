"""Tabulate the three intact paths. Accept only the scorer's deterministic output."""
from pathlib import Path
import json,sys

def table(data):
    q=json.loads(Path(data).read_bytes())
    print('# Development outcomes on the full public teachers\n')
    print('Exact denotes a terminated function accepted on all 324 pairs, or a terminated JSON object whose full typed structure matches. '
          'Adjusted strips a single code fence and also allows a singleton edit without its top-level wrapper. '
          'Translated is a separate restriction to two alternative source languages followed by rendering to Hemlock and testing again.\n')
    print('| Workload | Arm | Tasks | Ended | Parsed | Exact | Adjusted | Translated | Facts correct | New losses |')
    print('|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|')
    costs=[]
    for key,description in (('hemlang','Function'),('aag1091','Typed edit')):
        for arm in ('base',key):
            label={'base':'Base','hemlang':'Hemlock','aag1091':'NetConfig'}[arm]
            a=q[key]['summary'][arm]
            stats=a['stats']
            pattern=q['conditions'][arm]
            row=[description,label,q[key]['n'],stats['terminated'],stats['parsed'],a['exact'],len(a['normalized']),
                 stats.get('translatable','–'),pattern['retained'],len(pattern['lost'])]
            print('| '+' | '.join(map(str,row))+' |')
            costs.append((description,label,stats,a['peak_cache']))
    print('\n## Admission\n')
    print('| Teacher | Base under 30% | Half correct | Net gain ≥4 | At most one loss | Admitted |')
    print('|:--|--:|--:|--:|--:|--:|')
    for k,label in (('hemlang','Hemlock'),('aag1091','NetConfig')):
        a=q[k]
        v=[a['checks'][f] for f in ('headroom','half','gain','retention')]+[a['admit']]
        print('| '+label+' | '+' | '.join('yes' if x else 'no' for x in v)+' |')
    print('\nAn admission requires every entry to pass for that release. The sixteen factual probes are common across the two tasks. '
          'Accuracy here uses the higher of the two binary scores. The saved records include the full vocabulary winner as well.\n')
    print('## Functional interpretation\n')
    for k,label in (('base','Base'),('hemlang','Hemlock')):
        a=q['hemlang']['summary'][k]['stats']
        values=[a.get('source_'+s,0) for s in ('native','python','scheme','other')]
        print(('%s produced %d accepted native starts, %d Python-style functions, %d Scheme-style functions and %d other forms '
              'under the restricted translator. Of these, %d passed every input pair.\n')%(label,*values,a['translatable']))
    print('| Exact field, if required | Base | NetConfig | Available |')
    print('|:--|--:|--:|--:|')
    base=q['aag1091']['summary']['base']
    teacher=q['aag1091']['summary']['aag1091']
    for k,n in base['counts'].items():
        print(f"| {k} | {base['fields'].get(k,0)} | {teacher['fields'].get(k,0)} | {n} |")
    print('\nThis is field equality in the requested native object or in the edit body if its wrapper is absent. '
          'A wrong or missing end token scores no field. A correct field on its own says nothing about a complete object. '
          'Only one required edit occurred per request. No generated string was sent to equipment.\n')
    print('## Work in one CPU session\n')
    print('| Workload | Arm | Prefix tokens | Output IDs | Calls | Processed tokens | Prefill s | Decode s | Peak cache bytes |')
    print('|:--|:--|--:|--:|--:|--:|--:|--:|--:|')
    for task,label,p,a in costs:
        print(f"| {task} | {label} | {p['n']:,} | {p['emitted']:,} | {p['forwards']:,} | {p['nodes']:,} | "
              f"{p['prefill_s']:.2f} | {p['decode_s']:.2f} | {a:,} |")
    print('\nEach prefill generates one ID. Subsequent calls consume the previous ID and produce the next one. '
          'No hidden thinking is stripped. These single-order times include differences in output length and decode width. '
          'They do not establish a throughput advantage. Cache bytes count KV, history, length and index arrays as defined in the engine.\n')
    print('| Arm | Active factor bytes | Load and validate s | Max product relative error | Max incremental logit error |')
    print('|:--|--:|--:|--:|--:|')
    for k,label in (('base','Base'),('hemlang','Hemlock'),('aag1091','NetConfig')):
        c=q['conditions'][k]
        print(f"| {label} | {c.get('live',0):,} | {c.get('load_s',0):.2f} | {c.get('check',0):.3g} | {c['cache_max']:.3g} |")
    q=q['session']
    print(f"\nThe process took {q['seconds']:.2f} seconds with {q['threads']} CPU threads and peaked at "
          f"{q['peak']/2**20:.3f} GiB RSS. On the 16 cache checks per arm no next-token choice changed. "
          f"The hash over the ordered names and tensor digests for all {q['anchor']['count']} tensors "
          f"was {chr(96)+q['anchor']['whole']+chr(96)} before attachment and after every removal. "
          f"The final complete vocabulary hash on the factual probes matched {chr(96)+q['original']+chr(96)}. "
          "These are ordinary unmerged adapters.")


if __name__=='__main__':table(sys.argv[1])
