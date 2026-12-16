"""Recalculate the bracket and validate carried witness data without NumPy."""
from hashlib import sha256
import json
import struct
from recount import RAW,require,base,logits

def report(name):
    events=list(map(json.loads,(RAW/(name+'.jsonl')).read_text().splitlines()))
    def one(label):
        a,=[v for v in events if v['event']==label]
        return a
    data=(RAW/(name+'_witness.bin')).read_bytes()
    require(events[-1]['event']=='complete' and one('fixture')['programs']==5000,'completion')
    require(one('open')['model']==one('restored')['model']==base and one('runtime')['threads']==6,'source')
    require(one('protect')['logits']==one('restored')['sha']==one('witness')['sha']==logits,'logits')
    require(one('witness')['orders']==one('protect')['orders'] and one('witness')['kept']==15,'order')
    require(len(data)==one('witness')['size']==3160 and sha256(data).hexdigest()==one('witness')['packet']
            and sha256(data[:-32]).digest()==data[-32:],'hash')
    require(struct.unpack('<4sBBH',data[:8])==(b'S15P',5,3,3120)
            and struct.unpack('<24h',data[-80:-32])==(-11,)*24,'form')
    require(sum(x!=0 for x in data[8:-80])==one('witness')['words'],'nonzero')
    require([x['where'] for x in events if x['event']=='prompts' and x['questions']==16]==['0','1','2','4'],'contexts')
    print('# Can a certified bias still change the selection?\n')
    print('Per-position existence bounds for membership changes at visits two and three. '
          'Different positions may need incompatible programs. Shared prefixes count once per batch. '
          'Only the zero-example prompts determine eligibility.\n')
    print('| Demonstrations | Decisions | Proven reachable | Relaxed ceiling | Raw common shifts changing order |')
    print('|---|---:|---:|---:|---:|')
    lines=[]
    for k in ('facts','0','1','2','4'):
        slots=[x for x in events if x['event']=='slot' and x['where']==k]
        require([x['slot'] for x in slots]==list(range(48)),'order')
        require(all(sum(x['boundary'])==sum(x['order'])==x['n'] for x in slots),'coverage')
        for col in ('boundary','order'):
            row=[sum(x[col][j] for x in slots) for j in range(6)]
            label=('facts' if k=='facts' else k+' examples')
            lines.append('| '+label+' | '+col+' | '+' | '.join(f'{v:,}' for v in row)+' |')
        if k=='facts':
            continue
        core=slots[18:42]
        for j,x in enumerate(core):
            require(0<=x['guaranteed']<=x['possible']<=x['n'] and x['one_witness']<=x['possible'],'bounds')
            if k=='0':
                row=struct.unpack_from('<128b',data,8+j*128)
                require(sha256(struct.pack('<128f',*(q/2048 for q in row))).hexdigest()==x['digest'],'table')
        n,lo,hi,common=[sum(x[c] for x in core) for c in ('n','guaranteed','possible','common_order')]
        print(f'| {k} | {n:,} | {lo:,} ({100*lo/n:.3f}%) | {hi:,} ({100*hi/n:.3f}%) | {common:,} |')
    print('\nAll 48 slots. Margin bins in units of 1/2048. Boundary is eighth versus ninth. '
          'Order also checks adjacent selected experts. Left endpoints included.\n')
    print('| Context | Margin | <1 | 1–<5 | 5–<10 | 10–<20 | 20–<40 | ≥40 |')
    print('|---|---|---:|---:|---:|---:|---:|---:|')
    print('\n'.join(lines))
    print(f"\nThe combined witness changed {one('witness')['words']:,} bias entries. "
          f"All {sum(x['n'] for x in events if x['event']=='slot' and x['where']=='facts'):,} "
          'ordered fact selections and all factual logit bits matched. '
          f"Protected constraint construction and witness checks took {one('witness')['compile']:.3f} s, "
          f"excluding capture. Total {one('complete')['seconds']:.1f} s.")


if __name__=='__main__':
    import sys
    report(sys.argv[1])
