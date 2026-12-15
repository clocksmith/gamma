"""Verify every primal and dual certificate from the recorded edge lists."""
from hashlib import sha256
from pathlib import Path
import json
import struct

ROOT=Path(__file__).resolve().parent/'receipts'/'bias01'
KEYS=('side','greedy','degree','chosen')


def require(value):
    if not value:
        raise ValueError('invalid router receipt')


def verify(row):
    s,steps,v=[row[k] for k in ('sign','steps','values')]
    require(len(s)==len(steps)==len(v)==128)
    require(all(d in (-1,1) and type(x)==type(y)==int and 0<=x<=16384 and
                (y>0 if x else y==0) for d,x,y in zip(s,steps,v)))
    e={tuple(t) for t in row['conflicts']}
    require(len(e)==len(row['conflicts']))
    for a,b in e:
        require(0<=a<128 and 0<=b<128 and s[a]==-1 and s[b]==1 and v[a]*v[b]>0)
    scores={}
    for k in KEYS:
        mask=row[k]
        require(len(mask)==128 and all(x in (0,1) and (not x or value>0) for x,value in zip(mask,v)))
        require(not any(mask[i] and mask[j] for i,j in e))
        scores[k]=sum(x*y for x,y in zip(v,mask))
    prices=[0]*128
    for i,j,p in row['dual']:
        require(type(p)==int and p>0 and (i,j) in e)
        prices[i]+=p
        prices[j]+=p
    require(all(p<=w for p,w in zip(prices,v)))
    require(sum(prices)==2*(sum(v)-scores['chosen']))
    require(row['potential']==sum(v) and row['retained']==scores['chosen']==max(scores.values()))
    return scores


def main():
    events=[json.loads(l) for l in (ROOT/'events.jsonl').read_text().splitlines()]
    def event(key,arm=None):
        x,=[v for v in events if v['event']==key and (arm is None or v.get('arm')==arm)]
        return x
    require(events[-1]==dict(event='complete',count=2))
    source=event('input')
    graph=event('graph')
    data=(ROOT/'packing.json').read_bytes()
    require(sha256(data).hexdigest()==graph['edges_sha'])
    table=json.loads(data)
    require([q['layer'] for q in table]==list(range(24)))
    costs=list(map(verify,table))
    totals={k:sum(c[k] for c in costs) for k in KEYS}
    require(totals==graph['objectives'])
    require(sum(r['points'] for r in table)==source['decisions'])
    require(sum(len(r['conflicts']) for r in table)==graph['pairs'])
    require(sum(sum(r['chosen']) for r in table)==graph['chosen'])
    library=None
    for arm in ('all','chosen'):
        packet=(ROOT/(arm+'.rb')).read_bytes()
        active=event('active',arm)
        require(len(packet)==active['bytes']==12740 and packet[:4]==b'RB01' and packet[4:36].hex()==source['bias'])
        require(sha256(packet[:-32]).digest()==packet[-32:] and sha256(packet).hexdigest()==active['packet'])
        require(library in (None,packet[36:12324]))
        library=packet[36:12324]
        bits=[(packet[12324+i//8]>>(7-i%8))&1 for i in range(3072)]
        expected=[x for r in table for x in (r['chosen'] if arm=='chosen' else [int(y>0) for y in r['steps']])]
        require(bits==expected)
        require([int(x!=0) for x in struct.unpack('<3072I',library)]==[int(y>0) for r in table for y in r['steps']])
        if arm=='all':
            require(sum(bits)==graph['eligible'] and bool(active['changed'])==bool(graph['pairs']))
        else:
            require(active['changed']==0 and active['digest']==source['route'] and active['sha']==source['logits'])
        after=event('restored',arm)
        require(after['sha']==source['logits'] and after['model']==source['model'])
    print('# Selection under exact protected-route constraints\n')
    print(f"The {source['decisions']:,} protected positions produced {graph['pairs']:,} unique conflicts. "
          f"The cut kept {graph['chosen']:,} of {graph['eligible']:,} individually safe moves.\n")
    print('| Feasible method | Total priority | Layers matching optimum |')
    print('|---|---:|---:|')
    for key in KEYS:
        print(f"| {key} | {totals[key]:,} | {sum(q[key]==q['chosen'] for q in costs)}/24 |")
    print(f"\nTotal priority before compatibility checks was {sum(x['potential'] for x in table):,}. "
          f"The graph and certificate file occupies {len(data):,} bytes.\n")
    print('| Protected replay | Order changes | Set changes | Logits identical | Install ms | Undo ms |')
    print('|---|---:|---:|---|---:|---:|')
    for key in ('chosen','all'):
        a,b=event('active',key),event('closed',key)
        print(f"| {key} | {a['changed']:,} | {a['membership']:,} | {a['sha']==source['logits']} | "
              f"{b['install_ms']:.3f} | {b['undo_ms']:.3f} |")
    c=event('transfer')
    print(f"\nOn {c['positions']:,} other positions, {c['changed']:,} ordered lists and {c['membership']:,} sets changed. "
          f"First choices changed on {c['first_changes']} of 16 prompts. "
          f"Mean per-layer peak to average traffic changed from {event('outside')['imbalance']:.4f} to {c['imbalance']:.4f}.")


if __name__=='__main__':
    main()
