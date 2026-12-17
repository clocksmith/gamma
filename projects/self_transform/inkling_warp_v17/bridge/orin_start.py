"""Jetson launch wrapper. Vulkan needs free pages, not the reclaimable amount.
Only read and give the kernel discard hints on our own clean Inkling shard pages.
"""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

GIB=2**30
base=Path(os.environ['MODEL'])
inputs=sorted(base.glob('shard_*.bin'))
assert len(inputs)==282
run,seq,*peers=sys.argv[1:]
assert len(peers)==3 and not Path(run).exists()
events=Path(run)/'events.jsonl'
assert all(Path('/proc',x).exists() for x in peers)


def memory():
    values={k.rstrip(':'):int(val)*1024 for k,val,*_ in map(str.split,Path('/proc/meminfo').read_text().splitlines())}
    return values['MemFree'],values['MemAvailable']


def advise(rows):
    for p in rows:
        with p.open('rb') as f:
            os.posix_fadvise(f.fileno(),0,0,os.POSIX_FADV_DONTNEED)


def announce(label):
    print(time.time(),label,'free,available',*(round(x/GIB,2) for x in memory()),flush=True)


def stage():
    announce('before')
    assert memory()[1]>19*GIB
    buf=bytearray(2**20)
    # Walk the actual input once. These are the only pages we will release.
    for i,p in enumerate(inputs):
        if memory()[0]>14*GIB:
            break
        if i%16==0:
            assert memory()[1]>19*GIB
        with p.open('rb',buffering=0) as f:
            while f.readinto(buf): pass
    announce('after read')
    advise(inputs)
    announce('after discard')
    assert memory()[0]>=10*GIB and memory()[1]>19*GIB


stage()
cmd=['/usr/bin/node','guard.mjs',run,seq,*peers]
child=subprocess.Popen(cmd)
while child.poll() is None:
    if events.is_file():
        tags=set()
        for line in events.read_text().splitlines():
            try: tags.add(json.loads(line)['event'])
            except json.JSONDecodeError: pass
        if 'pipeline' in tags or 'error' in tags or 'gpu_error' in tags:
            break
    if memory()[0]<5.3*GIB:
        advise(inputs)
        announce('during initial allocation')
    time.sleep(.35)
announce('after allocation')
sys.exit(child.wait())
