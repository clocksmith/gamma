"""Arithmetic receipt replay for the private-site tests. No checkpoint needed for these counts."""
from pathlib import Path
import json,sys,math,statistics,hashlib

def need(c):
    if not c:raise ValueError('GQA receipt mismatch')


def read(n):return json.loads(Path(n).read_bytes())


def review():
    data=read('real_sites.json')
    ranks=read('real_rank.json')
    even=read('even.json')
    root=read('../response/domain.json')['sha']
    need(root==data['before']==data['final'])
    need(len(ranks)==len(data['proof'])==10 and len(even)==2)
    roles=['Sibling','Across']
    methods=['Shift','Turn and shift','Wave and shift','Turn, wave, shift','Real and shift']
    lines=[]
    for j,q in enumerate(data['proof']):
        axis,mode=divmod(j,5)
        r=ranks[j]
        need([axis,mode]==[q['axis'],q['mode']] and r['packet']==q['packet'] and r['states']==q['sha'])
        for k in ('11','17','23'):
            x=r['weights'][k]
            a,b,n,m=q['counts'][k]
            need((a,b)==(0,0) and n==q['target'][k][1] and m==x['moves'])
            need(0<m<=2*(2304*1024-n))
            z=x['spectrum']
            lo=x['rank_lo']
            need(lo==max(x['parity'],x['minor']['rank']) and 0<lo<=x['rank_hi']==2048)
            if mode==3 and k=='11':
                follow=even[axis]
                need(follow['axis']==axis and follow['complement']==x['parity']==2042)
                need(follow['tiny']==6 and follow['lower']==follow['upper']==2048)
                need(sum(follow['patterns'].values())==2304 and follow['lower']==max(follow['scaled'],follow['difference']))
                lo=follow['lower']
            if mode==3:need(lo==2048)
            need(1<=z['stable']<=2048 and z['ranks']==[1,2,4,8,16] and
                 0<=min(z['tail'])<=max(z['tail'])<=1 and z['tail']==sorted(z['tail'],reverse=True))
            need(abs(z['stable']*(1-z['tail'][0])-1)<1e-9)
            lines.append(f"| {roles[axis]} | {methods[mode]} | {k} | {n:,} | {m:,} | {lo} | {z['stable']:.3f} | "
                f"{100*(1-z['tail'][2]):.3f}% | {100*(1-z['tail'][4]):.3f}% | {100*x['relative']:.3f}% |")
    records=[]
    expected=['','A','AB','ABC','BC','C','','B','BA','BCA','CA','A','','C','CB','CBA','BA','A','',
              'A','AC','ABC','BC','B','','B','BC','BAC','AC','C','','C','CA','CAB','AB','A','',
              'A','AB','B','','B','BA','A','','A','AB','ABC','BC','C','']
    need(len(expected)==51 and len(data['schedule'])==2)
    for part in data['schedule']:
        rows=part['records']
        table=part['active_sha']
        need(len(rows)==50 and table['']==root and len(set(table.values()))==len(set(expected))==len(table))
        for p,q,r in zip(expected[:-1],expected[1:],rows,strict=True):
            common=0
            while common<min(len(p),len(q)) and p[common]==q[common]:common+=1
            n=len(p)+len(q)-2*common
            need(r['before']==p and r['after']==q and r['steps']==3*n and r['packet_bytes']==4092*len(q))
            need(r['states']==table[q] and r['packed_workspace']==n*3*(7424+24))
            need(set(r['counts'])=={'11','17','23'} and all(x[:2]==[0,0] for x in r['counts'].values()))
            need(sum(r[k] for k in ('decode_ns','pre_ns','write_ns','hash_in_ns','hash_out_ns'))==r['total_ns'])
            records.append(r)
    return data,records,lines


def main():
    d,recs,lines=review()
    print('# Actual Inkling matrices, fixed random programs\n')
    print('The rank bound in the table is a lower bound. Where it equals 2048 it is exact. '
          'Rank 4 and 16 give the fractions of the squared change that the best approximations capture. '
          'Relative movement is the Frobenius norm of the change divided by the original norm. Excluded pairs remain untouched.\n')
    print('| Pair | Map | Layer | Excluded pairs | Changed weights | Rank bound | Stable rank | Rank 4 | Rank 16 | Movement |')
    print('|:--|:--|--:|--:|--:|--:|--:|--:|--:|--:|')
    print(*lines,sep='\n')
    print('\n## Complete transition time on one Mac CPU thread\n')
    print('The scalar path hashes the matrices before preflight and again after commit. '
          'All times include three matrices. The independently computed tensor references and direct reference states are outside the clock.\n')
    print('| Component | Median ms | p99 ms | Maximum ms |')
    print('|:--|--:|--:|--:|')
    for label,key in (('Prepare','decode'),('Incoming hash','hash_in'),('Preflight','pre'),
                      ('Commit','write'),('Outgoing hash','hash_out'),('Full change','total')):
        a=sorted(q[key+'_ns']/1e6 for q in recs)
        print('| %s | %.3f | %.3f | %.3f |'%(label,statistics.median(a),a[98],max(a)))
    print('\n| Per-site steps | Count | Median ms | Maximum ms |')
    print('|--:|--:|--:|--:|')
    for n in sorted(set(r['steps']//3 for r in recs)):
        vals=[r['total_ns']/1e6 for r in recs if r['steps']==3*n]
        print('| %d | %d | %.3f | %.3f |'%(n,len(vals),statistics.median(vals),max(vals)))
    peak=max(r['packed_workspace'] for r in recs)
    under=sum(r['total_ns']<20000000 for r in recs)
    print(f"\nAll 100 destinations matched. {under} finished under 20 ms. "
          f"Three FP32 arrays hold 84,934,656 bytes. Three packets hold 12,276 bytes. "
          f"The largest set of expanded call descriptors and arrays was {peak:,} bytes. "
          f"The process high-water mark was {d['peak_raw']:,} bytes including Python, PyTorch, loading and detached reference calculations. "
          "Peak process memory is distinct from specialist storage. "
          f"The initial and final site digests were both {chr(96)+d['before']+chr(96)}.")


if __name__=='__main__':main()
