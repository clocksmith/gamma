"""Optional once-only allowance for the *next* group of GPU allocations on a shared Jetson.
Use between model staging phases, never in a timed interval. Arguments: job directory
and phase (experts or pipeline). Limit reservations to already available memory.
"""
import json
import mmap
from pathlib import Path
import sys
from time import time


def mem():
    d={x.split(':')[0]:int(x.split()[1])/2**20 for x in Path('/proc/meminfo').read_text().splitlines()}
    return d['MemFree'],d['MemAvailable'],d['SwapFree']


def prepare(folder,phase):
    before=time()
    old=mem()
    cap,floor,stop={'experts':(54,6.25,'audit'),'pipeline':(26,6.6,'pipeline')}[phase]
    pages=[]
    assert folder.is_dir() and all(p.name!=folder.name+'.rc' for p in folder.parent.iterdir())
    events=folder/'events.jsonl'
    print('before',old)
    try:
        while mem()[1]>floor and len(pages)<cap and mem()[2]>old[2]-.06:
            seen={json.loads(line)['event'] for line in events.read_text().splitlines()}
            if mem()[0]>7 or seen&{stop,'pipeline','error','gpu_error'}:break
            if phase=='pipeline' and 'audit' not in seen:break
            p=mmap.mmap(-1,128<<20,flags=mmap.MAP_PRIVATE|mmap.MAP_ANONYMOUS)
            pages.append(p)
            for i in range(0,len(p),4096):p[i]=1
        print('held',len(pages)/8,mem())
    finally:
        for p in pages:p.close()
    print('released',mem(),time()-before)


if __name__=='__main__':
    prepare(Path(sys.argv[1]),sys.argv[2])
