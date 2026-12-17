"""A fit-only, per-action rule. This module never has access to development labels."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from inputs import DESKS_FILE, TOKEN, canonical, sha, key, DESKS
from score import check

CLOSE=38
MODES=("unsupported","unanimous")


def encode(schema, action, examples):
    check(len(schema)==32 and 0<=action<32 and len(examples) in (3,6),"table shape")
    pairs=bytes(v for pair in examples for v in pair)
    check(len(pairs)==len(examples)*2,"role pairs")
    body=b"RF01"+schema+bytes((action,len(examples)))+pairs
    return body+sha256(body).digest()


def decode(schema, action, record):
    body,checksum=record[:-32],record[-32:]
    check(sha256(body).digest()==checksum and body[:36]==b"RF01"+schema,"bad entry")
    check(len(body)>=38 and body[36]==action and body[37] in (3,6),"scope")
    check(len(body)==38+2*body[37],"entry length")
    pairs=list(zip(body[38::2],body[39::2],strict=True))
    check(all(a<CLOSE and b<=CLOSE for a,b in pairs),"unrecognized role")
    return pairs


def vote(values, base, legal, mode):
    check(mode in MODES,"mode")
    check(base in legal,"base not legal")
    if len(values)<3:
        return base,False
    c=Counter(values)
    alt,n=c.most_common(1)[0]
    if mode=="unsupported":
        active=base not in c and n>=3 and n*2>len(values)
    else:
        active=n==len(values)
    if not active:
        return base,False
    return (alt,False) if alt in legal else (base,True)


def rule(examples, first, second, allowed, mode):
    first_choice, skipped=vote([a for a,b in examples],first,range(CLOSE),mode)
    if first_choice!=first:
        return "first",first_choice,skipped
    next_choice,skipped=vote([b for a,b in examples if a==first],second,allowed,mode)
    if next_choice!=second:
        return "second",next_choice,skipped
    return "first",first,skipped


def build(desks,tokenizer):
    from tokenizers import Tokenizer
    check(sha(desks.read_bytes())==DESKS_FILE and sha(tokenizer.read_bytes())==TOKEN,"sources")
    tok=Tokenizer.from_file(str(tokenizer))
    tasks=json.loads(desks.read_bytes())
    raw={k:[] for s in DESKS.values() for k in s.split()}
    names=set()
    for task in tasks.values():
        for row in task["fit"]:
            action,*args=tok.decode(row["goal"][:-1],skip_special_tokens=False).split("|")
            roles=[a.split("=")[0] for a in args]
            names.update(roles)
            raw[action].append(roles[:2])
    names=sorted(names)
    check(len(raw)==32 and len(names)==38 and all(len(v)==6 for v in raw.values()),"fit")
    actions=sorted(raw)
    codes={tuple(tok.encode(s,add_special_tokens=False).ids):i for i,s in enumerate(actions)}
    schema=sha256(canonical([actions,names])).digest()
    tables={}
    for n in (3,6):
        table={}
        for i,k in enumerate(actions):
            pairs=[(names.index(p[0]),names.index(p[1]) if len(p)>1 else CLOSE) for p in raw[k][:n]]
            table[i]=encode(schema,i,pairs)
            check(decode(schema,i,table[i])==pairs,"codec")
        tables[n]=table
    return schema,codes,tables


def detach_check(schema,table):
    # Verify removal restores the empty overlay for this action and does not
    # alter another record. This is a host-side lookup, no device mutation.
    live=dict(table)
    def lookup(i):
        return decode(schema,i,live[i]) if i in live else []
    baseline=[lookup(i) for i in table]
    for i in table:
        record=live.pop(i)
        check(lookup(i)==[],"detached rule accessible")
        check(all(lookup(j)==baseline[j] for j in table if j!=i),"cross-action effect")
        live[i]=record
        check(live==table and lookup(i)==baseline[i],"reattach")
    live.clear()
    check(all(lookup(i)==[] for i in table),"remaining effect")


def plan(desks,tokenizer,events):
    schema,codes,tables=build(desks,tokenizer)
    for table in tables.values():
        detach_check(schema,table)
    data=events.read_bytes()
    records={k:{} for k in ("optional","panel")}
    for r in map(json.loads,data.splitlines()):
        if r["event"] in records:
            rows=records[r["event"]]
            tag=key(r["case"])
            check(tag not in rows,"duplicate")
            rows[tag]=r
    check(len(records["panel"])==64 and records["panel"].keys()==records["optional"].keys(),"incomplete")
    picks={};sizes={}
    for n,table in tables.items():
        for mode in MODES:
            series={}
            for tag,F in records["panel"].items():
                S=records["optional"][tag]
                action=codes[tuple(F["base"][:F["base"].index(91)])]
                # Only the list of legal alternatives is visible. Never read a forced tail.
                legal={z["role"] for z in S["branches"]}
                rows=decode(schema,action,table[action])
                series[tag]=rule(rows,F["baseRole"],S["baseRole"],legal,mode)
            picks[f"{mode}-{n}"]=series
        sizes[str(n)]=dict(per_action=len(table[0]),total=sum(map(len,table.values())),
                           bank_digest=sha(b"".join(table.values())))
    return dict(source=sha(data),schema=schema.hex(),sizes=sizes,picks=picks)


def recount(picks,grades):
    out={}
    for mode,choices in picks.items():
        check(set(choices)==set(grades["first"]),"incomplete series")
        a={m:dict(rescue=0,spoil=0,exact=0) for m in ("direct","corrected")}
        changed=skipped=0
        for i,(fork,j,blocked) in choices.items():
            s=grades[fork][i]
            check(j in s["legal"],"invalid proposal")
            changed+=int(j!=s["base_role"])
            skipped+=int(blocked)
            for m,result in a.items():
                base=s[m]["base"]
                after=s[m]["branches"][j]
                result["rescue"]+=int(after>base)
                result["spoil"]+=int(after<base)
                result["exact"]+=after
        out[mode]=dict(changed=changed,skipped=skipped,**a)
    return out


if __name__=="__main__":
    source,token,trace,out=map(Path,sys.argv[1:])
    with out.open("xb") as f:
        f.write(canonical(plan(source,token,trace)))
