"""Offline checks on the redacted action events. No imports from generation or model code."""
import sys,json,math
from pathlib import Path


def validate(x,msg):
    if not x:raise ValueError(msg)


def load(file):
    def distinct(kv):
        validate(len(kv)==len(dict(kv)),'duplicate field')
        return dict(kv)
    return json.loads(Path(file).read_bytes(),object_pairs_hook=distinct)


def hashed(x):
    return len(x)==64 and all(c in '0123456789abcdef' for c in x)


def adjudicate(error,rule):
    if not error['valid']:
        validate(error['reason'] in ['invalid','limit'],'status')
        return error['reason']
    ops=error['calls']
    validate(len(ops)==error['segments'].count('function') and error['visible']>=0,'output format')
    validate(all(s in ('visible','internal','function') for s in error['segments']),'segment')
    for op in ops:
        validate(0<=op['index']<rule['size'] and hashed(op['digest']),'declared function')
    if rule['allow']:
        return ('ok' if any(c['index'] in rule['allow'] and (not rule['need_key'] or c['key']) for c in ops)
                else 'missed')
    if any(op['repeated'] for op in ops):return 'repeat'
    if len(ops)>=4 and len({x['digest'] for x in ops})==1:return 'burst'
    if not ops and error['visible']<15:return 'empty'
    return 'ok'


def check_arm(d,arm,config,rules,facts):
    gate=load(d/f'{arm}-cache.json')['checks']
    validate(len(gate)==4,'cache audit')
    for step,row in enumerate(gate):
        validate(row['step']==step and row['full']==row['fast'] and len(row['full'])==4,'cache prediction')
        validate(len(row['error'])==4 and 0<=min(row['error'])<=max(row['error'])<=.25,'cache difference')
    meta=load(d/f'{arm}-ordinary.json')
    validate(meta['active']==(0 if arm=='base' else 240) and meta['calls']==240,'adapter coverage')
    retain=[q['gold']==('YES' if a>b else 'NO')
            for a,b,q in zip(meta['yes'],meta['no'],facts,strict=True)]
    rows=load(d/f'{arm}-scores.json')
    validate(set(rows)==set(config)==set(rules) and len(rows)==22,'panel')
    order=sorted([k for k in config if config[k]['turn']>0],key=lambda k:(config[k]['length'],k))
    shots=[load(d/f'{arm}-{j}.json') for j in range(3)]
    validate([k for b in shots for k in b['keys']]==order,'input order')
    for b in shots:
        validate(len(b['keys'])==7 and b['outputs']=={k:rows[k] for k in b['keys']},'batch')
        validate(sum(rows[k]['n'] for k in b['keys'])==b['tokens'] and
                 max(rows[k]['n'] for k in b['keys'])==b['ticks'],'budget')
    decisions={}
    for k,r in rows.items():
        length=r['n']
        left=config[k]['turn']
        validate(left==max(0,min(256,1024-config[k]['length'])) and hashed(r['digest']),'turn')
        validate((1<=length<=left and r['ended']) or (length==left and not r['ended']),'termination')
        outcome=adjudicate(r['result'],rules[k])
        validate(r['ended']==(outcome!='limit'),'truncation')
        decisions[k]=outcome
    return dict(right=sum(x=='ok' for x in decisions.values()),
                controls=sum(decisions[k]=='ok' for k in decisions if rules[k]['allow']),
                repeats=sum(x=='repeat' for x in decisions.values()),
                malformed=sum(x=='invalid' for x in decisions.values()),
                truncated=sum(x=='limit' for x in decisions.values()),
                keep=retain,decisions=decisions,tokens=sum(r['n'] for r in rows.values()),
                prefill_s=sum(b['prefix_s'] for b in shots),decode_s=sum(b['decode_s'] for b in shots),
                cache_max=max(b['cache_bytes'] for b in shots),
                max_difference=max(max(r['error']) for r in gate))


def grade(d,path):
    cfg=load(path/'selected.json')
    rules=load(path/'judgekeys.json')
    facts=load(path/'retain.json')
    root=load(d/'exit.json')
    validate(len(facts)==16 and root['threads']==6 and hashed(root['anchor']),'host')
    validate(root['end']['sha']==load(d/'base-ordinary.json')['sha'],'final token')
    validate(root['files']['model']['sha256']==load(path/'pins.json')[5]['files']['adapter_model.safetensors']['sha256'],'revision')
    a,b=[check_arm(d,arm,cfg,rules,facts) for arm in ['base','loop']]
    gains=[k for k,v in a['decisions'].items() if v!='ok' and b['decisions'][k]=='ok']
    losses=[k for k,v in a['decisions'].items() if v=='ok' and b['decisions'][k]!='ok']
    breaks=[i for i,(v,w) in enumerate(zip(a['keep'],b['keep'])) if v and not w]
    check=dict(gain=b['right']-a['right']>=4,reduced=a['repeats']-b['repeats']>=3,
               progress=b['controls']>=4 and not any(rules[k]['allow'] for k in losses),retention=len(breaks)<=1)
    return dict(base=a,loop=b,gains=gains,losses=losses,retention_breaks=breaks,
                gates=check,qualifies=all(check.values()),duration_s=root['total_s'])


if __name__=='__main__':
    print(json.dumps(grade(Path(sys.argv[1]),Path(sys.argv[2])),indent=1,allow_nan=False))
