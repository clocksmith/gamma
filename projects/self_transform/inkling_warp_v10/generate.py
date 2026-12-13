"""Development only. 3 ordered policies plus an independent dual-policy stream."""
import json,itertools,random
from pathlib import Path
rng=random.Random(136547)
rules={
    # Every rule is a conjunction, leading ! denotes absence. First match.
    "intake":["+A B !C","-C D","+E !A F","-G B","+D !H","-F H","+C I","-J !E","+A G","-I","+B","-"],
    "appeal":["-E G !I","+I !A D","-B H","+C F !J","-D I","+A J","-H E","+B !D","-C","+G","-F","+"],
    "release":["+D G !E","-B I F","+H !J A","-A C","+J !F","-D H","+I E","-F !C","+B G","-J","+C","-"]
}
def verdict(name,s):
    for j,r in enumerate(rules[name]):
        if all((v[-1] in s)==(v[0]!='!') for v in r[1:].split()):
            return r[0]=='+',j
def answer(name,s):
    return all(verdict(k,s)[0] for k in name.split('+'))
def clauses(name):
    return name.capitalize()+' table (first match wins):\n'+'\n'.join((' & '.join(r[1:].split()) or 'otherwise')+' -> '+('YES' if r[0]=='+' else 'NO') for r in rules[name])
def make(name):
    return ('A cooperative decides cases using the listed flags only. All other flags are absent. ! means absent. & requires all conditions.\n'+'\n'.join(map(clauses,name.split('+')))+'\n'+('Return YES only if BOTH tables say YES, otherwise NO.' if '+' in name else 'Give the decision for this case.')+' Reply YES or NO.')
pool=[''.join(x) for k in range(3,8) for x in itertools.combinations('ABCDEFGHIJ',k)]
used=set()
def pairs(name,n):
    edges=[]
    for x in pool:
        for c in x:
            y=x.replace(c,'')
            if len(y)<3 or answer(name,x)==answer(name,y):continue
            if '+' in name and sum(verdict(k,x)[0]!=verdict(k,y)[0] for k in name.split('+'))!=1:continue
            edges.append((x,y))
    rng.shuffle(edges)
    rows=[]
    for i in range(n):
        # Balance additions and removals, spread across precedence levels.
        def meets(edge):
            x,y=edge
            if x in used or y in used or answer(name,x)!=(i%2==0):return False
            if '+' in name:
                k=name.split('+')[(i//2)%2]
                return verdict(k,x)[0]!=verdict(k,y)[0]
            return True
        avail=[e for e in edges if meets(e)]
        seen={v for r in rows for v in r['matches']}
        def new(edge):
            return len({(k,verdict(k,z)[1]) for z in edge for k in name.split('+')}-seen)
        pair=list(max(avail,key=new))
        used.update(pair)
        rng.shuffle(pair)
        for x in pair:
            rows.append(dict(pair=i,flags=' '.join(x),gold='YES' if answer(name,x) else 'NO',
                             matches=[(k,verdict(k,x)[1]) for k in name.split('+')]))
    return rows
if __name__=='__main__':
    train={k:pairs(k,4) for k in rules}
    val={k:pairs(k,8) for k in [*rules,'intake+appeal']}
    for split,data in [('train',train),('validation',val)]:
        for k,rows in data.items():
            for i,r in enumerate(rows):r['id']=f'{split}-{k}-{i}'
            if split=='validation':rng.shuffle(rows)
        print(split,len(used))
        Path(split+'.json').write_text(json.dumps(data,indent=2)+'\n')
    Path('prompts.json').write_text(json.dumps({k:make(k) for k in val},indent=2)+'\n')
