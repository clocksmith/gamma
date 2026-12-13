"""Recount decisions directly from margins. No torch, model or private data."""
import json,math,hashlib,statistics
from pathlib import Path
def load(name): return json.loads(Path(name+'.json').read_text())
rows={v['id']:v for v in load('dev') if v['part']=='dev'}
assert len(rows)==24 and sum(r['gold']=='YES' for r in rows.values())==12
choices=load('choices')
assert choices['signs']=={k:1 if x<=y else -1 for k,(x,y) in choices['losses'].items()}
table={arm:{} for arm in ('q',*choices['signs'],'retrieve')}
for r in load('primary')+load('retrieved'):
    col=table[r['arm']]
    assert r['id'] in rows and r['id'] not in col and math.isfinite(r['margin'])
    col[r['id']]=r['margin']>0
assert all(c.keys()==rows.keys() for c in table.values())
def good(k):return {i for i,r in rows.items() if table[k][i]==(r['gold']=='YES')}
base=good('q')
stats={}
for k,c in table.items():
    wins=good(k)
    stats[k]=dict(correct=len(wins),pairs=sum(all(f'dev-{i}-{j}' in wins for j in range(2)) for i in range(4,16)),
                  yes=sum(c.values()),fixed=sorted(wins-base),lost=sorted(base-wins),
                  differs_from_sine=sum(c[i]!=table['sine'][i] for i in rows))
edits=('translation','rotation','sine','sineOnly')
oracle=set.union(base,*(good(k) for k in edits))
errors=rows.keys()-base
gates=dict(headroom=.30<=len(base)/24<=.55,both_errors=len({rows[i]['gold'] for i in errors})==2,
           positive=max(len(good(k)) for k in ['lora','retrieve'])>=len(base)+2)
features=[v.split() for v in Path('deviation.txt').read_text().splitlines()]
summary={}
for arm in ['translation','rotation']:
    a=[float(x) for _,m,x in features if m==arm]
    assert len(a)==24
    summary[arm]=dict(median=statistics.median(a),maximum=max(a))
out=dict(gates=gates,eligible_for_confirmation=all(gates.values()),scores=stats,feature_change_vs_sine=summary,
         oracle_correct=len(oracle),recoverable=sorted(oracle-base),errors=len(errors),more_than_one_sixth=len(oracle-base)*6>len(errors))
print(json.dumps(out,indent=2))
