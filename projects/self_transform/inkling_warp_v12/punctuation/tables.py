"""Emit numbers from the independent scorer, including third-token outcomes."""
import json
from pathlib import Path
from judge_cue import KEYS,FAMILY,read,gap

HERE=Path(__file__).resolve().parent
names=dict(zip(FAMILY,('S','R','H','C')))
names.update({'C':'C virtual','shift':'separate shift','real':'real shears','cross':'cross-group'})
cases=read(HERE/'cue-score.json')['cases']
def show(t):
    return {11:'comma',25:'colon',None:'—'}.get(t,str(t))

print("""# One next token after the name and first argument

All scores are the final capped logits for comma minus colon. In particular a positive number favors comma over colon. The winner column uses **all 200,058 tokens**. A dash in the observed column means the original free generation did not share this prefix or the method was evaluated only on the forced context.

## After `fn paddle(a`

| Intervention | Comma | Colon | Difference | Winner | Lead over second | Observed |
|:--|--:|--:|--:|:--|--:|:--|""")
for key in KEYS:
    u=read(HERE/'cue-run'/(key+'.json'))['rows']['paddle']
    print(f"| {names.get(key,key)} | {u['comma']:.5f} | {u['colon']:.5f} | {gap(u):+.5f} | {show(u['top'][0])} | {u['gap']:.5f} | {show(u['prior'])} |")

print("""
## All requests

S keeps only the fixed shift. R adds the turn and H adds the waves, each in isolation. C combines them. L0 adds logits under R and H and subtracts S. P makes that same addition on the weights before a forward pass. U rescales S to match the size of C in each layer. The two differences after U split C − L0 into the downstream effect and the effect of composing the two transformations. Prefix agreement checks the four original freely generated winners at this point.

| Request | S | R | H | C | L0 | P | U | P − L0 | C − P | Prefix agreement |
|:--|--:|--:|--:|--:|--:|--:|--:|--:|--:|:--|""")
for name,x in cases.items():
    print('|',name,'|',' | '.join('%+.5f'%x['gaps'][a] for a in (*FAMILY,'L0','P','U')),
          '| %+.5f | %+.5f | %s |'%(x['downstream'],x['composition'],'yes' if x['exact'] else 'no'))

print("""
| Request | S | R | H | C | L0 | P | U | Inconsistent next tokens |
|:--|:--|:--|:--|:--|:--|:--|:--|:--|""")
for name,x in cases.items():
    print('|',name,'|',' | '.join(show(x['top'][a]) for a in (*FAMILY,'L0','P','U')),
          '|',', '.join(x['disagreements']) or '—','|')
print("""
## Movement relative to C

| Site | S | R | H | P | U | U multiplier |
|:--|--:|--:|--:|--:|--:|--:|""")
for site,v in read(HERE/'images.json').items():
    print('|',site,'|',' | '.join('%.8f'%v[k]['relative_norm'] for k in 'SRHPU'),
          '| %.8f |'%v['U']['scale'])
