"""Solve every projected class again. The private grading join is separate."""
from hashlib import sha256
import json
from pathlib import Path
import sys
import zlib

from cells import N, ROOT, check, masks, package, source


def report(root):
    r=source()
    blob=(root/'cells.zlib').read_bytes()
    data=zlib.decompress(blob)
    result=json.loads((root/'grade.json').read_bytes())
    check(sha256(data).hexdigest()==result['geometry'],'geometry digest')
    rows=json.loads(data)
    hits=masks(rows,r)
    check(sha256(package(hits)).hexdigest()==result['sets'],'set digest')
    strict,bounded,free_strict,free=cols=list(zip(*hits,strict=True))
    check(all(0<x<1<<17 for x in bounded),'nonempty')
    scores=result['counts']
    check(result['original']==[748,1,748] and len(scores)==4,'fixed totals')
    check(all(len(s)==3 and all(type(n)==int for n in s) for s in scores),'counts')
    for a,b in [(0,1),(2,3),(0,2),(1,3)]:
        check(all(i<=j for i,j in zip(scores[a],scores[b])),'monotonicity')
    print('# Which decisions can the two earlier states reach?\n')
    print('| Geometry | All reachable word and class pairs | Third-pass decisions reachable /959 | Correct words /959 | Complete sentences /64 | Correct third-pass decisions retained /748 |')
    print('|---|---:|---:|---:|---:|---:|')
    for desc,col,(words,docs,retained) in zip(
            ['Disk, strict','Disk, ties allowed','Plane, strict','Plane, ties allowed'],cols,scores,strict=True):
        count=sum(int(bool(m&(1<<row[-1]))) for m,row in zip(col,rows,strict=True))
        check(0<=words<=N and 0<=docs<=64 and 0<=retained<=min(748,words,count)
              and 0<=words-retained<=211 and 0<=count-retained<=211,'label join')
        print(f'| {desc} | {sum(x.bit_count() for x in col):,} | {count} | {words} | {docs} | {retained} |')
    check(scores[1][2]<=748-r['held_losses'],'previous losses')
    print(f'\nAmbiguous class memberships between strict and relaxed tests '
          f'within the disk {sum((x^y).bit_count() for x,y in zip(strict,bounded))}, '
          f'on the entire plane {sum((x^y).bit_count() for x,y in zip(free_strict,free))}.')
    print('\n| Upper bound | Below third pass (748) | Below independently fitted second pass (624) |')
    print('|---|---|---|')
    for k,label in [(1,'Disk'),(3,'Entire plane')]:
        print(f'| {label} | {scores[k][0]<748} | {scores[k][0]<624} |')
    print('\nAll 16,303 word and class pairs were solved again from the projections. '
          'The correct-answer columns use the separate validation label join. '
          'The feasible coefficients can differ at every word and can depend on its answer.')


if __name__=='__main__':
    report(Path(sys.argv[1]) if len(sys.argv)>1 else ROOT/'cells01')
