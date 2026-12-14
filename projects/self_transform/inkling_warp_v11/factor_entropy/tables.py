"""Plain Python recovery of sizes and timing from archived releases."""
from pathlib import Path
from score import report,read


def name(k):return ''.join(s for i,s in enumerate('ABC') if k&(1<<i)) or 'base'
def method(code):
    item,group=code
    if item==255:return 'absent'
    labels=['bytes','magnitude','exponent','conditional','bits','conditional bits','top four','',
            'raw low','low bytes','conditional low']
    return labels[item]+' / '+['all','factor type','tensor'][group]

def show(folder):
    v=report(folder)
    print('# Retaining every bit of three numerical releases\n')
    print('Size in bytes. Each column excludes the common 46-byte record per release. General allows the seven listed options when Zstandard is installed. The arithmetic stream includes its twelve-byte field header, model choices and lengths. The empirical sum uses a histogram of whole high words and a separate histogram of whole low words. It charges neither histograms nor coding overhead and does not constrain other compressors.\n')
    print('| Release | Raw | Best general | Field arithmetic | Selected | Method | Empirical sum |')
    print('| --- | ---: | ---: | ---: | ---: | --- | ---: |')
    entries=[]
    for symbol,c in zip('ABC',v['choices'],strict=True):
        z=read(folder/(str(c['release'])+'.json'))
        entries.append((symbol,c,z))
        print(f"| {symbol} ({c['release']}) | {z['words']*z['width']:,} | {c['simple']:,} | {c['accumulator']:,} | {c['size']:,} | {c['method']} | {c['entropy']:,.0f} |")
    print(f"\nFor {v['raw']:,} raw bytes the original five options gave {v['old']:,}. General gives {v['general']:,} and the full search gives {v['best']:,}. With all three outer records the stream uses {v['framed']:,} bytes. The clean decoder returned all three original byte arrays exactly.\n")
    print('| Release | High bits / context | Low bits / context | Read (s) | Compare (s) | Verify (s) |')
    print('| --- | --- | --- | ---: | ---: | ---: |')
    for k,c,z in entries:
        print(f"| {k} | {method(c['high'])} | {method(c['low'])} | {z['read_s']:.2f} | {z['selection_s']:.2f} | {z['verify_s']:.2f} |")
    print(f"\nThe field settings refer only to the best arithmetic representation. Verification includes reconstruction in another process for the selected method. Total elapsed time was {v['elapsed']:.2f} s. The sum of process high-water marks was {v['peak']:,} bytes.\n")
    print('| Release | General method | Bytes | Encode (s) | Decode and compare (s) |')
    print('| --- | --- | ---: | ---: | ---: |')
    for k,c,z in entries:
        for e in z['records']['general']:
            print(f"| {k} | {e['method']} | {e['bytes']:,} | {e['prepare_s']:.3f} | {e['return_s']:.3f} |")
    print('\n## What the stream can occupy\n')
    print(f"The ideal allowance for observing parities on three pairs is {v['bound3']:,} bytes, with every pair usable and no headers. The new unframed size differs from this by {v['best']-v['bound3']:+,} bytes. The [block bound](../phase_capacity/PROOF.md) still excludes blocks up to {v['rules']['binary']} pairs with whole binary outputs and {v['rules']['unrestricted']} with arbitrary labels.\n")
    print('Each entry is spare bytes after charging the framed stream and accounting for the previous active-state origin and header costs. Negative numbers are shortfalls. These are capacity calculations. The last column refers to a phase code that uses one of three labels per pair. A mask says which edits are applied. All three programs must remain recoverable for every mask.\n')
    print('| Active | Two independent bits per pair | Four bits per three pairs | Phase | Largest number of short sites /120 |')
    print('| --- | ---: | ---: | ---: | ---: |')
    for x in sorted(v['states'],key=lambda x:x['mask']):
        short=max(t['failures'] for t in v['sites'] if t['mask']==x['mask'])
        print(f"| {name(x['mask'])} | {x['two_slack']:+,} | {x['three_slack']:+,} | {x['phase_slack']:+,} | {short} |")
    print('\nThe site count gives the binary code perfect grouping within each strip and the prior proportional assignment across sites. Different assignments or encodings require a separate check. The data do not give a lower bound on all lossless encodings of these particular factors.')
if __name__=='__main__':show(Path('measured'))
