"""Tables from the complete grade. No fitting or row selection."""
from grade import ARMS,TAGS,ROOTS,read
from pathlib import Path
from statistics import median
import math
HOME=Path('measured')
def table(header,items):
    def line(row):print('| '+' | '.join(map(str,row))+' |')
    line(header)
    line(['---']+['---:']*(len(header)-1))
    for r in items:line(r)
    print()
def pct(s):return f'{100*s:.5f}%'
def number(x):return f'{x:,}' if x is not None else 'rejected'
def label(z):return f"{z['site']}-{z['tag']}"
def link(z):return f'[{label(z)}](measured/{label(z)}.json)'
def main():
    g=read('verdict.json')
    allrows=[read(HOME/(str(s)+'-'+t+'.json')) for t in TAGS for s in ROOTS]
    print('# Preserving a native half-precision merge\n')
    print('The initial words are the actual BF16 checkpoint values after conversion to binary16. The reference adds each full factor product in binary64 and rounds once to binary16. All deployment changes below are counted against that ordinary sum. Reversal is checked against the original binary16 words, including signed zeros.\n')
    print('The external index preserves every ordinary word. Scalar uses the earlier order-preserving map. Single enumerates individual last-bit changes. Straight uses one predetermined pair for each rank bit. Pairs enumerates subsets of those disjoint pairs. Phase permits every pairing within the same 15-bit bin. The latter three preserve each row histogram. Each quarter turn is exactly an exchange of two values. Fewer changes and smaller distances are preferable.\n')
    for name,v in g['results'].items():
        rows=[z for z in allrows if z['cohort']==name]
        u=v['totals'];p=v['proof']
        print('## '+('The two local training procedures' if name=='trained' else 'The nine published adapters')+'\n')
        print(f"Across {len(rows):,} matrices and {len(rows)*7077888:,} words, subtraction missed {u['failed_subtraction']:,} originals. Snapping the unrounded difference to the nearest eligible source missed {u['failed_snap']:,}. There were {u['aliases']:,} ambiguous words across {p['rows']:,} rows. Their indexes use {u['information_bits']:,} bits, {u['joint_bytes']:,} bytes packed across rows with final padding in each matrix, or {u['independent_row_bytes']:,} bytes with separate row padding. The internal methods use zero additional recovery bytes outside the active array. Their encoding of discarded information inside the words is a real cost.\n")
        print(f"The conditional minimum number of turns using only positions with a unique source equals the all-position lower bound on {p['sharp']:,}/{p['rows']:,} ambiguous rows. Across all capable rows the total gap is {p['excess']:,} {'turn' if p['excess']==1 else 'turns'}. The largest per-row worst-case cost among capable rows is {v['worst']:,} turns. There were {p['incapable']:,} rows without capacity for this representation.\n")
        def record(k):
            item=v['methods'][k]
            selected=[z for z in rows if 'rejected' not in z['arms'][k]]
            try:
                base=sum(z['stats']['energy'] for z in selected)
                ratios=[pct(math.sqrt(sum(z['arms'][k][w] for z in selected)/base)) for w in ('error','disturbance')]
            except ZeroDivisionError:ratios=['—','—']
            return [k,item['returned'],number(item['moved']),number(item['histogram']),*ratios,
                    *[f"{item['elapsed_ms'][j]:.1f}" if selected else '—' for j in ('install','undo')]]
        table(['Arm','Undos','Words changed','Rows with different histogram','Update error','Distance from ordinary','Install ms','Undo ms'],
              map(record,ARMS))
        print(f"Deployment test {v['deploy']}. Modified-word comparison {v['reduced']}. Conditional minimum test {v['sharp']}.\n")
    print('Error is relative to the unrounded update. Disturbance is the physical norm of changes from the binary16 reference divided by the norm of the same update. Each cohort uses pooled squared errors and energies. Medians are for each full matrix on one CPU thread and include state and factor checks, a preflight, a commit and verification. External includes writing and decoding the side stream. An arm with rejected entries reports times and distances for accepted matrices only and cannot earn a comparison on the cohort.\n')
    print('## Per-projection results\n')
    def basic(z):
        v=z['stats']
        t=g['sites'][label(z)]
        return [link(z),z['rank'],number(z['bytes']),number(v['joint_bytes']),v['peak_alias'],
                f"[{t['sharp']}/{t['rows']}](measured/{label(z)}.jsonl.gz)",number(v['failed_snap'])]
    table(['Site and source','Rank','Factor B','Packed B','Max origins','Sharp / ambiguous','Snap failures'],map(basic,allrows))
    def changes(z):
        return [link(z)]+[number(z['arms'][k].get('changed')) for k in ARMS]
    def score(z):
        out=[]
        for k in ARMS:
            v=z['arms'][k]
            out.append('rejected' if 'rejected' in v else pct(math.sqrt(v['error']/z['stats']['energy'])))
        return [link(z)]+out
    print('Count of words that differ from an ordinary native sum.\n')
    table(['Site and source',*ARMS],map(changes,allrows))
    print('Physical error relative to the unrounded adapter change.\n')
    table(['Site and source',*ARMS],map(score,allrows))
    print('## Public identities and cost\n')
    table(['Release','Pinned revision','Rank'],(
        [z['tag'],f"[{z['repo']}](https://huggingface.co/{z['repo']}/tree/{z['revision']})",z['rank']]
        for z in allrows if z['cohort']=='public' and z['site']==17))
    t=read(HOME/'environment.json')
    print(f"Measured wall time {t['elapsed_s']:.2f} seconds including {t['acquisition_s']:.2f} seconds for source acquisition and {sum(r['audit_s'] for r in allrows):.2f} for separate audits. Peak process RSS {t['peak_rss']:,} in native units on {t['platform']} (bytes on macOS). This includes the fitter inputs, public factors and verifier. Each live matrix uses 14,155,776 bytes. The reconstructed factors occupy {min(z['decoded'] for z in allrows):,} to {max(z['decoded'] for z in allrows):,} bytes. The source alphabet uses 17,408 bytes. The 64-row shift tile uses 1,572,864 bytes. A full inspection tile has four 393,216-byte arrays and a 196,608-byte mask. Restore, arithmetic intermediates, sorting, proofs and the counting algorithm need further workspace. The SHA-256 receipts identify starting weights, factors and active states. They contain no recoverable vector of original words. Files containing class counts are audit material and never enter inversion.")
if __name__=='__main__':main()
