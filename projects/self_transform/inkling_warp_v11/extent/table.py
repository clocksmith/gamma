"""Digest the fixed-distance certificate, checking the public scalars and units."""
import json, math
from pathlib import Path
from check import arithmetic, expect

r=json.loads(Path('distance.json').read_text())
check=json.loads(Path('independent.json').read_text())
expect(arithmetic(r)==check['checked'],'verdict')
expect(all(v==r[k] for k,v in check['data'].items()),'replication')

def pct(value):
    # A lower bound stays a lower bound after printing.
    x=value*10000//r['fixed']
    return f'{x//100}.{x%100:02d}%'

print("""# Uniform lower bounds on relative error

The rank column is a certified minimum. All percentage columns are lower bounds on error in the entire projection, in Frobenius norm relative to the desired change. Values are rounded down. Every row uses identical absolute displacement at every entry. The last column allows a real rank-four change to round to the nearest Q16 code at each coordinate.

| Edit | Rank | Rank 1 | Rank 4 | Rank 8 | Rank 16 | Rank 64 | Rank 4, FP32 endpoints | Rank 4, Q16 rounding |
|---|---:|---:|---:|---:|---:|---:|---:|---:|""")
for name,a in r['arms'].items():
    limits=a['limits']
    values=[pct(limits[str(rank)]['exact_floor']) for rank in (1,4,8,16,64)]
    values.extend([pct(limits['4']['fp32_floor']),pct(a['rounded4_floor'])])
    print('|',name,'|',a['binary_rank'],'|',' | '.join(values),'|')

a=r['arms']['coupling']
print(f"""
There are {a['rows']:,} active rows and {a['cols']:,} pairs per row. Each accepted program changes exactly {a['rows']*3072:,} of {2304*3072:,} entries on the clean base. Relative to the starting projection, the displacement has norm {100*math.sqrt(a['energy']/r['frobenius_squared']):.4f}%. A large percentage of that small displacement can still be small relative to the weight matrix.

The two right columns answer separate questions. The first compares the difference of two rounded computation views to a real low-rank change. The second compares exact stored code changes after rounding a competing low-rank update once on the same fixed row grid.""")
