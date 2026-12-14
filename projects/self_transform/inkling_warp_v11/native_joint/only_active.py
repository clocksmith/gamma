"""Isolated importer. The shared projection and its index are the entire changing input."""
from pathlib import Path
import json,sys,time,resource
from multiprocessing.shared_memory import SharedMemory
import numpy as np
from storage import restore,configuration,shape

def rss():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin' else 1024)
def decode(block,index,config):
    w=np.ndarray(shape(index),dtype='<u2',buffer=block.buf)
    raw,receipt=restore(w,index,config)
    receipt.update(size=len(raw),rss=rss())
    sys.stdout.buffer.write(json.dumps(receipt,separators=(',',':')).encode('ascii')+b'\n')
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()

def main(name,config):
    segment=SharedMemory(name=name,track=False)
    try:
        print('ready',flush=True)
        for b in sys.stdin.buffer:
            pos=int(b)
            decode(segment,pos,config)
    finally:segment.close()

if __name__=='__main__':
    main(sys.argv[1],configuration('learned/generators.bin',sys.argv[2]))
