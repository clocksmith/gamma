"""Conflicts go to a separate judge without the two proposed answers."""
import json
from pathlib import Path
from chronology import order, packed, digest
import sys


def load(path):
    def unique(seq):
        obj=dict(seq)
        assert len(obj)==len(seq)
        return obj
    return json.loads(path.read_bytes(),object_pairs_hook=unique)


def reconcile(root,out,final):
    a=root/'author'
    b=root/'judge'
    one,two=load(a/'key.json'),load(b/'key.json')
    target={x for _,_,x in order()}
    items=load(a/'items.json')
    assert set(one)==set(two)=={x['id'] for x in items}==target
    assert len(items)==len(target)
    assert set(one.values())|set(two.values()) <= {'00','01','10','11'}
    raised=load(b/'ambiguous.json')
    assert isinstance(raised,dict) and set(raised)<=target
    mismatched=sorted(k for k in target if one[k]!=two[k])
    disputed=sorted(set(raised)|set(mismatched))
    print('disagreements',len(mismatched),'decisions',sum(x!=y for k in target for x,y in zip(one[k],two[k])),
          'flagged',len(raised),'review',len(disputed))
    panel=packed([x for x in items if x['id'] in disputed])
    if final is None:
        out.mkdir(exist_ok=False)
        (out/'items.json').write_bytes(panel)
        for file in ('policy.json','jobs.json'):
            (out/file).write_bytes((a/file).read_bytes())
        print(digest(panel))
        return
    assert (out/'items.json').read_bytes()==panel
    review=load(out/'key.json') if disputed else {}
    assert set(review)==set(disputed) and set(review.values()) <= {'00','01','10','11'}
    combined={k:review.get(k,one[k]) for k in sorted(target)}
    with final.open('xb') as f:f.write(packed(combined))
    print('items',len(combined),'initial choices revised',sum(one[k]!=combined[k] for k in target),
          'different from second',sum(two[k]!=combined[k] for k in target),'sha256',digest(final.read_bytes()))


if __name__=='__main__':
    if not __debug__:raise SystemExit("Enable assertions")
    reconcile(Path(sys.argv[1]),Path(sys.argv[2]),Path(sys.argv[3]) if len(sys.argv)>3 else None)
