"""Describe the fixed sequences without selecting a favorable state."""
from pathlib import Path
from grade_three import read, evaluate, require


def name(k):
    return ''.join(s for i,s in enumerate('ABC') if k&(1<<i)) or 'base'


def show(path):
    v=evaluate(path)
    data=read(path/'input.json')
    require(v['tests']['coverage'] and v['tests']['exact'],'incomplete')
    print('# Three reversible programs in one set of projections\n')
    print('The bank always contains all three numerical adapters in an installed state. The mask selects which products are applied. The two paths visit all seven nonempty masks. BC occurs twice and must be identical from ABC and from the base.\n')
    print('## Source verification and lossless reduction\n')
    print('| Key | Public numerical release | Array bytes | Shortest | Bytes | Read (s) | Prepare (s) |')
    print('| --- | --- | ---: | --- | ---: | ---: | ---: |')
    for k,s in zip('ABC',data['source'],strict=True):
        method=s['stats'][s['code']]['name'].replace('_',' ')
        ref='https://huggingface.co/'+s['repo']+'/tree/'+s['revision']
        print(f"| {k} | [{s['repo']}]({ref}) | {s['source_bytes']:,} | {method} | {s['bytes']:,} | {s['read_s']:.2f} | {s['seconds']:.2f} |")
    print('\n| Method applied separately to each release | Total bytes |')
    print('| --- | ---: |')
    for k,n in v['alternative'].items():
        print(f"| {k.replace('_',' ')} | {n:,} |")
    print(f"| Best per release | {v['code']:,} |")
    print(f"| With three 46-byte records | {v['compressed']:,} |")
    print(f"| Optimistic one bit on every pair | {v['optimistic_binary']:,} |")
    print(f"\nThe bank holds {v['raw']:,} raw adapter bytes. A second copy of the starting projections would take {v['projection_bytes']:,} bytes. A deployment with external factors has the option of retrieving them again ({sum(s['file_bytes'] for s in data['source']):,} bytes of published tensor files), or retaining the compressed program and an inverse index. The index alone is shown below. Neither the decoder software nor the schema shared across releases is included in the bank. The byte comparison excludes provenance digests held by the experimenter.\n")
    print('## Space available inside active weights\n')
    print('All counts describe the conditional ternary code. Pairs counts the usable pairs under the fixed interval rule. Net bytes excludes 133 bytes per strip for headers. The available bytes across strips need to cover the framed bank, local inverse ranks and their padding. Spare is the smallest free byte count among strips. External is the number of bytes needed for just the ordinary-merge correction, pooling all inverse choices across all sites, separately from the numerical adapters.\n')
    print('| Mask | Pairs | Used | Net bytes | Inverse bits | Stored bytes | Spare | External |')
    print('| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    ids=[0,1,2,3,4,7,8]
    for j in ids:
        z=v['reports'][3]['moves'][j];a=z['metrics']
        print(f"| {name(z['new'])} | {a['pairs']:,} | {a['used']:,} | {a['capacity']:,} | {a['aliases']:,} | {a['rank_bytes']:,} | {a['spare']:,} | {z['ordinary_bytes']:,} |")
    print(f"\nEach active state uses {a['strips']:,} strips, for {a['strips']*133:,} header bytes inside the arrays. There is no separately retained factor or origin index between calls. A copy of the publication on disk or on a server still exists. At the root the method returns all three programs.\n")
    print('## Physical fidelity\n')
    print('Moves counts single word steps including framing. Double counts pairs that required both coordinates to move. RMS and max compare to ordinary binary16 merging, in physical units. Peak compares against unrounded target. Error is the norm of the difference from the unrounded target divided by the norm of its applied increment. Ratio divides that error norm by the ordinary rounding error norm. The reported BF16 identity concerns a cast of the ordinary binary16 merge. No model output metric is inferred.\n')
    print('| Code | State | Moves | Double | RMS | Max | Peak | Error | Ratio |')
    print('| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |')
    labels={1:'One bit',2:'Two scalar bits',3:'Conjugation'}
    for mode,group in v['reports'].items():
        if group['rejected']:continue
        for j in ids:
            z=group['moves'][j];a=z['metrics']
            print(f"| {labels[mode]} | {name(z['new'])} | {a['moves']:,} | {a['two']:,} | {z['adjusted']:.5g} | {a['max_delta']:.5g} | {a['peak_error']:.5g} | {z['energy']:.5%} | {z['ratio']:.4f} |")
    print('\n## Full-array CPU cost\n')
    print('One low-priority CPU thread. Elapsed seconds include all transition checks. The phase arm also counts aliases for the separate ordinary index inside preflight, so these times do not isolate the cost of the coding functions. There are no inference calls. Checkpoint receipt and initial preparation are separate.\n')
    print('| Code | First | Median | p90 | Max | Total |')
    print('| --- | ---: | ---: | ---: | ---: | ---: |')
    for mode,group in v['reports'].items():
        if group['rejected']:
            print(f"| {labels[mode]} | Rejected before commit | | | | |")
            continue
        print(f"| {labels[mode]} | {group['moves'][0]['seconds']:.2f} | {group['median']:.2f} | {group['p90']:.2f} | {group['maximum']:.2f} | {group['seconds']:.2f} |")
    print('\n| Code | From | To | Initial hash | Read and parse | Preflight | Commit | Verify and release | Total |')
    print('| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |')
    for mode,group in v['reports'].items():
        if group['rejected']:continue
        for j,m in enumerate(group['moves']):
            z=read(path/f'{mode}-{j}.json')
            d=' | '.join(f"{z[k]:.2f}" for k in ('pin_s','extract_s','preflight_s','write_s','check_s','seconds'))
            print(f"| {labels[mode]} | {name(m['old'])} | {name(m['new'])} | {d} |")
    print(f"\nReceipt and conversion took {data['fetch_s']:.2f} s, preparation took {data['prepare_s']:.2f} s and the full run took {v['runtime_s']:.2f} s. Peak process RSS was {v['peak']:,} bytes, including arrays, library code, temporary decoded factors and verification space. The excess over the {v['projection_bytes']:,} active bytes was {v['peak']-v['projection_bytes']:,} bytes. No unmodified Inkling layers were resident for this measurement.\n")
    print('## Fixed tests\n')
    print(f"Both paths and every checked digest agreed. The compressed body exceeds one bit per pair = {v['tests']['additive_size']}. The two-bit comparison touched both coordinates in some pairs in every state = {v['tests']['all_scalar_two']}. The phase code had less overall error than the two-bit comparison in {len(v['tests']['lower_error'])} of the seven distinct active states. The exact color bound and the body-size comparison have different assumptions. See [the proof](CAPACITY.md).")


if __name__=='__main__':
    show(Path('measured'))
