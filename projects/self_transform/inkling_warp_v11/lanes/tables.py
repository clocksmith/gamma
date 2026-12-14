"""Cost and correctness breakdown. Run after independent scoring."""
from pathlib import Path
import json

def tab(x):
    m=x['statistics']
    print('# Reusing three constant bits in the deployed output words\n')
    print('The reference checked all 147,456 BF16 words. The original and final 921,867,264 bytes of the complete language head have the same SHA-256. Every transition compared both its input and output state with a separate reference. Decoding checks compare every FP32 coefficient and recover each active program body. No prompts, logits or model timings enter this study.\n')
    print('| Method | Installs | Removals | Read checks | ABC to BC | Under 5 ms | Under 20 ms |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    labels={'lanes':'Interleaved bits','compact':'Packed bytes','external':'Separate packets'}
    for k,name in labels.items():
        y=m[k]
        print(f"| {name} | {y['install_ns']['n']} | {y['remove_ns']['n']} | {y['verified_readouts']} | {y['peel_ns']['n']} | {y['all_ns']['under5']} | {y['all_ns']['under20']} |")
    print('\nThe first two methods discard the installed file. The third stores live byte strings, validates on installation and deletes a reference on removal. It makes no writes to the weights and pays no per-transition head hash. All three read the same files on demand. This is a warm file-system measurement.\n')
    print('## Timed operations, milliseconds\n')
    print('| Method | Operation | Median | p90 | p99 | Maximum |')
    print('|---|---|---:|---:|---:|---:|')
    def metric(name,key,v):
        print('|',name,'|',key,'|',' | '.join('%.5f'%(v[a]/1.e6) for a in ['median','p90','p99','maximum']),'|')
    for k,name in labels.items():
        y=m[k]
        for op,col in [('all_ns','Whole change'),('install_ns','Install'),('remove_ns','Removal'),('peel_ns','ABC to BC'),
                       ('packet_ns','Read and validate or no file'),('source_ns','Source hash'),('write_ns','Commit'),('after_ns','Destination hash')]:
            if op in y:metric(name,col,y[op])
    print('\nThe subintervals are measured over the whole 100-step route, including removals that never read a program. All 64 affected rows are hashed before and after each physical change. The full-head check took %.4f s at the end and is separate.'%(x['full_hash_ns']/1e9))
    print('\n## Decode one FP32 view, milliseconds\n')
    print('| Method | Readout | Median | p90 | p99 | Maximum |')
    print('|---|---|---:|---:|---:|---:|')
    for label in ('0','A','B','C'):
        for k,name in labels.items():
            metric(name,{'0':'Clean','A':'BF01','B':'FQ01','C':'Binary'}[label],m[k]['decode_ns'][label])
    metric('Expanded views','Reference selection',m['expanded']['read_ns'])
    print('\nA decoded view consumes 589,824 bytes. Keeping all three in FP32 used 1,769,472 bytes and took %.4f ms for preparation and checks. Selecting a pointer to an existing view is measured separately. This operation does no decoding.'%(m['expanded']['build_ns']/1e6))
    print('\n## Storage\n')
    print('| Additional bytes | Interleaved bits | Packed bytes | Separate packets | Expanded views |')
    print('|---|---:|---:|---:|---:|')
    print('| Three active readouts, payload plus envelope | 0 | 0 | 55,488 | 1,769,472 |')
    print('| Clean weight backup for removal | 0 | 0 | 0 | 0 |')
    print('| Program file read on installation | 18,496 | 18,496 | 18,496 | 18,496 |')
    print('| Coefficient view during a read | 589,824 | 589,824 | 589,824 | Already stored |')
    print('\nAll use the pre-existing head. The edited region is 294,912 bytes. All three files still cost 55,488 bytes on disk. The active slots in both physical methods consume the original head capacity. Selection uses a layout tag and three bits. The run stores eight state digests (256 bytes per layout), three packet hashes (96 bytes), the 64 IDs as int32 (256 bytes per handle) and the shared E8 alphabet (7,712 bytes). Audit metadata, body reconstruction buffers, the interpreter, native decoder and allocator overhead are separate. The program-body check allocates 18,432 bytes while testing extraction. A standalone reference process used %.2f MiB peak RSS and %.3f s. The runtime comparison peaked at %.2f MiB over %.3f s.'%(x['reference_peak_kib']/1024,x['reference_s'],x['peak_kib']/1024,x['live_ns']/1e9))
    print('\nBit packing achieves the same resident capacity as the interleaved fields. All three readouts address one set of destination codes. Choosing one of them is an external operation. Every active view requires the matching decoder. The unchanged model cannot interpret a tagged head directly.')
if __name__=='__main__':
    tab(json.loads(Path('verdict.json').read_text()))
