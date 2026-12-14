"""Summaries of matched in-place factor return and distance to ordinary rounding."""
from joint_grade import read,ARMS,normal
from pathlib import Path
from statistics import median
import math

def table(h,rows):
    def out(v):print('| '+' | '.join(map(str,v))+' |')
    out(h)
    out(['---']+['---:']*(len(h)-1))
    for v in rows:out(v)
    print()

def main():
    root=Path('measured')
    summary=read('verdict.json')
    v=summary['storage']
    rows=[read(root/f'{i:03d}.json') for i in range(120)]
    inputs=read(root/'identity.json')
    methods=summary['methods']
    print('# Two numerical inputs recovered from one ordinary-sized array\n')
    print(f"[Release](https://huggingface.co/{inputs['source']['repo']}/tree/{inputs['source']['revision']}). We compared {len(rows)} sites and {v['weight_bytes']//2:,} binary16 weights. The starting model projections occupy {v['weight_bytes']:,} bytes. The original rank-32 BF16 A and B arrays occupy {v['factor_bytes']:,} bytes. These sizes exclude the rest of Inkling. Every successful return matches both inputs byte for byte. Every accepted active projection matches the BF16 cast of the ordinary binary16 merge. Source, initial, adapter and reference digests match the [rank-coordinate ledger](../native_gauge/measured/projections.json).\n")
    print('## Finite search on generated planes\n')
    print('Mean squared perturbation divided by that of direct assignment, averaged over eight generated patterns in each split. Earliest winning index among 96 candidates, zero based. Each coefficient table takes 32 shared bytes. No change after this search.\n')
    table(['Encoder','Training','Diagnostic','Index','Fit (s)'],(
      [k,f"{q['learned']:.6f}",f"{q['diagnostic']:.6f}",q['index'],f"{q['seconds']:.2f}"]
      for k,q in summary['learned']['fit'].items()))
    print('## Error relative to the unrounded published change\n')
    print('Each cell is a ratio of Frobenius norms after pooling 24 matrices. The numerator is the distance from the active array to start plus unrounded LoRA. The denominator is the norm of that LoRA. Ordinary rounds once. Dashes mean at least one site was rejected.\n')
    def row(c,q):
        return [normal(c),f"{q['original']:.4%}"]+[f"{q['results'][k]['error']:.4%}" if k in q['results'] else '—' for k in ARMS]
    table(['Layer family','Ordinary',*ARMS],[row(c,q) for c,q in summary['families'].items()])
    print('Each ratio below divides that error by the ordinary error. The limit is 1.25 per family. Worst gives the largest ratio at any single matrix, with its zero-based site number. The last column gives the largest single-row squared change from ordinary in units of 2⁻⁴⁸. Active changes count weight words, including all headers.\n')
    table(['Family','Method','Ratio','Worst','Site','Changes','Row peak'],(
        [normal(c),k,f"{d['ratio']:.5f}",f"{d['worst'][0]:.5f}",d['worst'][1],f"{d['changes']:,}",f"{d['peak']:,}"]
        for c,q in summary['families'].items() for k in ARMS if (d:=q['results'].get(k))))
    print('## Does using complex planes account for the precision?\n')
    print('Reduction of squared distance from ordinary rounding by phase16. Positive favors the complex encoding. The separate test for distinctive credit requires at least 5% against each of these alternatives, as well as all phase16 recovery and accuracy checks.\n')
    def reduction(q,k):
        m=q['results']
        return f"{1-m['phase16']['cost']/m[k]['cost']:+.3%}" if {k,'phase16'}<=m.keys() else '—'
    table(['Family','Direct','Binary with 16 states','Binary with 64 states'],(
        [normal(c),*(reduction(q,k) for k in ['direct','binary16','binary64'])] for c,q in summary['families'].items()))
    print('## Storage\n')
    print(f"For the {v['cases']} sites with at least one installation, all encoders used the same {v['compressed']:,} compressed adapter bytes, {v['rank_bytes']:,} inverse bytes ({v['original_rank_bits']:,} bits before padding), and {v['overhead']:,} framing bytes within the projection arrays. The body had {v['offered']:,} usable bits in total. The raw factor data without DEFLATE would fit at {v['raw_fits']} of these sites. An ordinary exact merge with an external program can keep the compressed factor arrays and the smaller {read('../native_gauge/verdict.json')['packed']:,}-byte [pooled inverse index](../native_gauge/README.md) or obtain the original factors on demand. Both avoid all of the reported changes from ordinary. The new decoder does not fetch the factors again.\n")
    def ledger(cat):
        obs=[r for r in rows if normal(r['key'])==normal(cat)]
        aa=[next((a['install'] for a in x['methods'].values() if 'install' in a),None) for x in obs]
        aa=[z for z in aa if z is not None]
        return [normal(cat),len(aa),*[f'{sum(z[k] for z in aa):,}' for k in ['stored','rank_bytes','frame_bytes']],
           f"{min(z['spare'] for z in aa):,}" if aa else '—',
           f"{min(z['spare_without_deflate'] for z in aa):,}" if aa else '—']
    print('The last two columns are the fewest free body bits in any strip after encoding with or without factor compression.\n')
    table(['Family','Sites','Factor bytes','Index bytes','Headers','Free','Free if raw'],(ledger(c) for c in summary['families']))
    print('## Sequential CPU cost\n')
    print('Milliseconds per projection. The first observation is the first site for that method. Export includes IPC with a separate decoder process, full factor export, checks and restoring the projection. The last line includes both installation and export plus garbage collection. Totals are seconds across the installed matrices. These are single runs over matrices of different sizes.\n')
    table(['Encoder','Stage','First','Median','p90','Maximum','Total (s)'],(
         [k,label,*[f'{m[field][g]:.2f}' for g in ('first','median','p90','maximum')],f"{m[field]['total']/1000:.2f}"]
         for k,m in methods.items() if m['exact'] for field,label in [('install','Install'),('inverse','Reader only'),('export','Export'),('full','Both')]))
    print(f"Elapsed {v['actual_s']:.2f} s. Time receiving and converting model arrays was {inputs['feed_s']:.2f} s, reading public factors {inputs['factors_s']:.2f} s, and auditing references {sum(r['reference']['audit_s'] for r in rows):.2f} s. The sum of writer and reader high-water memory was {v['peak']:,} bytes, double counting the shared array. Writer alone peaked at {inputs['peak_writer']:,} bytes. Data were processed one projection at a time. No transformer call was timed.\n")
    table(['Method','Returned','Failures','Qualified'],([k,m['exact'],len(m['failures']),m['valid']] for k,m in methods.items()))
    print('The prospective tests returned '+', '.join(f"{k} = {v}" for k,v in summary['tests'].items())+'.')
if __name__=='__main__':main()
