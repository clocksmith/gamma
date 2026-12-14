from statistics import median
from pathlib import Path
from fc_judge import read,SITES,IDS,OLD
def table(titles,items):
    def line(vals):print('| '+' | '.join(map(str,vals))+' |')
    line(titles)
    line(['---']+['---:']*(len(titles)-1))
    for item in items:line(item)
    print()

def main():
    root=Path('measured')
    result=read('verdict.json')
    print('# Exact single-step errors\n')
    print('Relative norms of discrepancies from the full directly merged update. Sum squared physical errors over thirteen projections before dividing by summed update energy and taking the square root. The first two columns are earlier continuous and integer lower bounds. The next two are attained minima with 32,769 choices per pair and with added free right angles. The final columns are earlier 21,760-byte deployments.\n')
    def pct(f):return f'{100*f:.4f}%'
    cols=('ideal','q14','direct','wide','four8','phase_turn')
    table(['Release','Ideal lower','Q14 lower','Exact','With quarter turns','Four-bit rank 8','Adaptive phase'],
          ((r['repo'],*[pct(r['relative'][k]) for k in cols]) for r in result['records']))
    table(['Release','Pairs','Exact targets','With quarter turns','4-bit beats exact','4-bit beats wider'],(
        (r['index'],f"{r['cases']:,}",f"{r['hits']['direct']:,}",f"{r['hits']['wide']:,}",
         r['strict']['four8']['direct'],r['strict']['four8']['wide']) for r in result['records']))
    print(f"Together with the five earlier exclusions, four-bit rank eight is strictly better on {result['total']['direct']}/9 releases without free right angles and {result['total']['wide']}/9 with them. All inequalities use integer sums and the exact binary row steps. Equal errors count against exclusion.\n")
    rows=[read(root/str(s)/f'{j:02d}.json') for j in IDS for s in SITES]
    names=('direct','wide')
    print('## Deployment and cost\n')
    time=read(root/'timing.json')
    print(f"All {result['applications']} scored arrays matched their second implementation and returned to the exact starting code and scale digest. Literal exhaustive checks covered {result['sampled_pairs']} pairs. Times in this table are CPU medians per projection in milliseconds. Each move includes checking both state digests and the packet, preflight and a separate write.\n")
    table(['Method','Bytes','Install ms','Undo ms'],
          ((name,rows[0]['arms'][name]['packet_bytes'],*[f"{1000*median(z['arms'][name][k]['elapsed_s'] for z in rows):.2f}"
                                                     for k in ('apply','undo')]) for name in names))
    print(f"Total {time['elapsed_s']:.2f} seconds, including {time['acquisition_s']:.2f} for source files, {sum(z['solve_s'] for z in rows):.2f} for finite optimization and {sum(z['independent_s'] for z in rows):.2f} for independent verification. Process peak RSS {time['peak_rss']:,} in native units on {time['platform']} (bytes on macOS). A separate code array of the desired target and both angle proposals coexist for scoring. The target is discarded before installation. A single live grid uses 14,155,776 bytes plus 9,216 bytes of scales. The native kernel derives a 65,538-byte sine table per call. The packet carries the instructions for each coordinate pair.\n")
    print('## All projections\n')
    def item(z):
        s,j=z['site'],z['index']
        old=read(OLD/'measured'/str(s)/f'{j:02d}.json')
        e=z['energy']
        return (f'[{j} / {s}](measured/{s}/{j:02d}.json)',*[pct((z['arms'][k]['score']/e)**.5) for k in names],
            *[pct((old['arms'][k]['exact']/e)**.5) for k in ('four8','phase_turn')],
            f"{sum(z['visits'])/3538944:.1f}",f"{z['solve_s']:.2f}")
    table(['Release / layer','Exact','With quarter turns','Four-bit','Adaptive phase','Visits per pair','Search s'],map(item,rows))
    # Extra descriptive count, after the predeclared release-level test.
    wins={k:[] for k in ('four8','phase_turn')}
    for z in rows:
        s,j=z['site'],z['index']
        old=read(OLD/'measured'/str(s)/f'{j:02d}.json')
        for k in wins:
            if old['arms'][k]['exact']>z['arms']['wide']['score']:
                wins[k].append(f"{j} / {s}")
    print(f"Descriptive check after the test. The wider angle map wins against four-bit rank eight in {len(wins['four8'])} of {len(rows)} projections. Against adaptive phase it wins in {len(wins['phase_turn'])} ({', '.join(wins['phase_turn'])}).")
if __name__=='__main__':main()
