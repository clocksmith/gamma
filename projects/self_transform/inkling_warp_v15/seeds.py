"""Post hoc comparison of three fits. No forward pass and no new labels."""
from hashlib import sha256
from itertools import combinations
from math import fsum, sqrt
from pathlib import Path
import json
import runpy
import struct
import sys

from recount import RAW, ST14, read, require, digest

ARMS=[f'attention{i}' for i in (1,2,3)]
GRAMMAR=ST14.parent/'inkling_warp_v12/languages/semantics.py'
AST=RAW/'breadth01.trees.json'


def hashes(directory,prompts):
    syntax=runpy.run_path(str(GRAMMAR))['Grammar']
    names={x['id']:x['name'] for x in read(prompts)}
    result={}
    for arm in ARMS:
        report=read(RAW/f'breadth01_{arm}.score.json')['sha256']
        f=directory/(arm+'.predictions')
        require((digest(prompts),digest(f),digest(GRAMMAR))==
                tuple(report[k] for k in ('prompts','predictions','semantics.py')),'sources')
        data=read(f)
        require(data.keys()==names.keys(),'cases')
        def ast(k):
            tree=syntax(data[k]['text']).program(names[k])
            return sha256(json.dumps(tree,separators=(',',':')).encode()).hexdigest()
        result[arm]={'source':report['predictions'],'trees':{k:ast(k) for k in sorted(names)}}
    print(json.dumps(result,indent=2,sort_keys=True))


def factors(arm):
    packet=(RAW/(arm+'.bin' if arm.startswith('start') else f'breadth01_{arm}.bin')).read_bytes()
    require(packet[:4]==b'S15P' and len(packet)==12360 and sha256(packet[:-32]).digest()==packet[-32:],'format')
    start=8
    gains=struct.unpack('<72f',packet[12040:-32])
    for i,n in enumerate((3072,1024,1024)):
        u=struct.unpack_from(f'<{n}b',packet,start)
        v=struct.unpack_from('<2304b',packet,start+n)
        yield u,v,gains[i::3]
        start+=n+2304
    require(start==12040,'frame')


def dot(x,y):
    return fsum(i*j for i,j in zip(x,y,strict=True))


def cross(x,y):
    return dot(x[0],y[0])*dot(x[1],y[1])*dot(x[2],y[2])


def norm(x,y):
    return sqrt(cross(x,x)*cross(y,y))


def compare():
    ast=read(AST)
    reports={a:read(RAW/f'breadth01_{a}.score.json') for a in ARMS}
    fac={a:list(factors(a)) for a in ARMS}
    for a in ARMS:
        require(ast[a]['source']==reports[a]['sha256']['predictions'],'predictions')
        require(ast[a]['trees'].keys()==reports[a]['items'].keys() and len(ast[a]['trees'])==16,'trees')
    print('## Do similar answers require similar edits?\n')
    print('| Fits | Same text /16 | Same syntax tree /16 | Both passed /16 | Q cosine | K cosine | V cosine | Combined cosine | Absolute-site bound |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    for i,j in combinations(ARMS,2):
        a,b=reports[i]['items'],reports[j]['items']
        text=sum(a[k]['sha_text']==b[k]['sha_text'] for k in a)
        same=sum(ast[i]['trees'][k]==ast[j]['trees'][k] for k in a)
        ok=sum(a[k]['pass_native'] and b[k]['pass_native'] for k in a)
        x,y=fac[i],fac[j]
        z=list(zip(x,y,strict=True))
        den=sqrt(fsum(cross(q,q) for q in x)*fsum(cross(q,q) for q in y))
        total=fsum(cross(v,w) for v,w in z)/den
        unsigned=fsum(abs(dot(v[0],w[0])*dot(v[1],w[1]))*
                      fsum(abs(r*s) for r,s in zip(v[2],w[2],strict=True)) for v,w in z)/den
        require(abs(total)<=unsigned+1e-10 and unsigned<=1+1e-10,'Cauchy bound')
        values=[cross(v,w)/norm(v,w) for v,w in z]+[total,unsigned]
        print(f"| {i[-1]} and {j[-1]} | {text} | {same} | {ok} | "+' | '.join(f'{q:.6f}' for q in values)+' |')
    print('\nOne physical matrix counted once. All cosines refer to ideal rank-one differences before any backend rounding. '
          'The last column lets every site choose its own sign independently. Syntax compares the evaluator’s parsed trees, ignoring annotations and whitespace.')


def movement(log):
    seeds={}
    for x in map(json.loads,log.read_text().splitlines()):
        if x['event']=='initialize' and x['arm'] in ARMS:
            seeds[x['arm']]=x['initial']
    records={}
    for a in ARMS:
        require(digest(RAW/f'start{a[-1]}.bin')==seeds[a],'start hash')
        before=list(factors('start'+a[-1]))
        after=list(factors(a))
        records[a]=[tuple(x-y for x,y in zip(v[k],u[k],strict=True))
                    for u,v in zip(before,after,strict=True) for k in (0,1)]
    print('\n## Which factor changes agree across different starts?\n')
    print('Signed cosine after subtracting the exact initialized factor from each final factor. Read is the input vector. Write is the output vector.\n')
    print('| Fits | Q write | Q read | K write | K read | V write | V read |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    for i,j in combinations(ARMS,2):
        cc=[dot(a,b)/sqrt(dot(a,a)*dot(b,b)) for a,b in zip(records[i],records[j],strict=True)]
        print('| '+i[-1]+' and '+j[-1]+' | '+' | '.join(f'{q:.6f}' for q in cc)+' |')


if __name__=='__main__':
    if len(sys.argv)==3:
        hashes(Path(sys.argv[1]),Path(sys.argv[2]))
    else:
        compare()
        movement(Path(sys.argv[1]) if len(sys.argv)==2 else RAW/'breadth01.jsonl')
