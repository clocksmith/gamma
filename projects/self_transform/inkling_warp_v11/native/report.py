"""Check independent half-word calculations before reporting projections."""
from pathlib import Path
import json,hashlib,math
def load(name):return json.loads(Path(name+'.json').read_text())
def index(rows):
    data={(r['site'],r['task']):r for r in rows}
    assert len(rows)==len(data)==9
    return data
def checks():
    first,second,compiled,ind=map(load,['first','second','exhaustive','counts'])
    assert first['bad_adjacencies']==ind['original']['violating_adjacencies']==ind['changed_words']==4032
    assert first['bad_rows']==ind['original']['violating_rows']==126
    assert second['bytes']==compiled['digest']==ind['final']['sha256']
    assert second['nonnegative_pairs']==compiled['positive_and_zero']==ind['mapped_words_per_digest']==sum(compiled['inverse_paths'])
    assert compiled['outside_checked']==(63488-8704)*13313
    assert ind['final']['violating_adjacencies']==0
    primary,side=load('observed'),load('side')
    external=index(load('matrix_replay'))
    second_side=index(load('side_replay'))
    direct=index(primary['rows'])
    saving=index(side['rows'])
    assert primary['site_bytes']==14155776 and primary['factors_per_site']==86016
    for tag,entry in direct.items():
        ext=external[tag]
        small=saving[tag]
        assert all(small[k]==v for k,v in second_side[tag].items())
        site,name=tag
        fragment=Path('../../inkling_warp_v10',name+'.f32').read_bytes()
        j=(11,17,23).index(site)
        assert hashlib.sha256(fragment[86016*j:86016*(j+1)]).hexdigest()==entry['factor_sha']
        assert entry['fp16_sha']==entry['restored_sha']==small['before']==small['after']
        assert all(entry[k]==ext[k] for k in ('bf16_sha','fp16_sha','installed_sha'))
        assert entry['fp16_sha']!=entry['installed_sha']
        assert entry['values'][9]==ext['ordinary_drift']==small['raw_errors']
        assert entry['values'][0]==7077888 and entry['values'][1]==0
        for ix,key in enumerate(('naive','q16','map'),4):
            assert abs(math.sqrt(entry['values'][ix]/entry['values'][3])-entry['relative_error'][key])<1e-12
        assert abs(ext['relative_error']-entry['relative_error']['map'])<1e-10
        assert small['aux_bytes']==8+(small['bits']+7)//8
        assert 0<=small['snap_errors']<=small['ambiguous']<=small['bits']
    assert primary['passed']==all(d['relative_error']['map']<=.1 for d in direct.values())
    assert side['below_one_percent']==all(d['aux_bytes']<.01*primary['site_bytes'] for d in saving.values())
    return direct,saving
if __name__=='__main__':
    direct,saving=checks()
    print('# Returning a half-precision projection to its initial bytes\n')
    print('Each trial edits one 2,304 by 3,072 projection. The first three columns of numbers give L2 error in the realized change divided by the norm of the unrounded low-rank product. Q16 measures the change from its own lattice base. That representation also incurs an initial rounding error.\n')
    print('| Layer | Three-step fit | Ordinary FP16 | Q16 | Injection | Ordinary drift | After snapping | Recovery bits | Extra bytes |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|')
    for (s,t),d in direct.items():
        b=saving[s,t]
        print(f"| {s} | {t} |",' | '.join(f"{d['relative_error'][k]:.5%}" for k in ('naive','q16','map')),
              f"| {b['raw_errors']:,} | {b['snap_errors']:,} | {b['bits']} | {b['aux_bytes']} |")
    print('\nDrift counts unequal final FP16 words. The injection and the side information method both restored every initial SHA-256. The side information method produced ordinary merged weights and included an eight-byte length per matrix. The injection changes the rounding rule, so the merged matrices differ. Snapping uses the nearest member of the promoted alphabet after subtracting in double.\n')
    print('| Layer | Fit | Injection changed | Different from ordinary | Tiny changes | Rounded shift zero | Change / base | Initial Q16 error / base |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    for (s,t),d in direct.items():
        a=d['values']
        print(f'| {s} | {t} | {int(a[10]):,} | {int(a[11]):,} | {int(a[2]):,} | {int(a[13]):,} | {math.sqrt(a[3]/a[17]):.5%} | {math.sqrt(a[7]/a[17]):.5%} |')
    print('\nTiny changes are nonzero real displacements below 2⁻¹⁴ in magnitude. All real changes were nonzero. A zero rounded shift leaves both zero signs and all other original FP16 bits intact. Total entries count repeated applications to each matrix.\n')
    for i,n in [(0,'Entries'),(10,'Edited entries'),(11,'Entries differing from ordinary FP16'),(9,'Naive residual errors')]:
        print('*',n,format(int(sum(r['values'][i] for r in direct.values())),','))
    print('* Snapped residual errors',sum(r['snap_errors'] for r in saving.values()))
    print('* Recovery bytes over nine applications',sum(r['aux_bytes'] for r in saving.values()))
    print('* Worst relative displacement error',format(max(d['relative_error']['map'] for d in direct.values()),'.6%'))
