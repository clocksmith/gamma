"""Independent arithmetic tests on all already published site arrays, in a pipe."""
from pathlib import Path
import sys,json,os
import numpy as np
import handoff,intervene
from read_cases import need


def main():
    weights=handoff.receive(sys.stdin.buffer,intervene.read(sys.argv[1]))
    harness=intervene.Images(Path(sys.argv[2]),sys.argv[3],os.environ['LIFT'])
    results={}
    for i,w in weights.items():
        pin=intervene.sha(w)
        changes={}
        row={}
        for k in ('S','R','H','C','P','U','C'):
            trial,d=harness.image(k,i,w)
            need(not np.shares_memory(trial,w) and pin==intervene.sha(w),'source write')
            need(row.setdefault(k,d)==d,'repeat')
            # Only keep an arithmetic sample, never a matrix-sized dense change.
            changes[k]=(trial[::67,::9]-w[::67,::9])*intervene.GRID
            del trial
        need(np.array_equal(changes['P'],changes['R']+changes['H']-changes['S']),'addition')
        results[i]=row
    print(json.dumps(results,sort_keys=True,indent=1))


if __name__=='__main__':main()
