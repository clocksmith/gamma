"""Common binary interface to three already selected representations. No model code."""
from pathlib import Path
import os,hashlib,struct,sys,json
import numpy as np
import foldcode as F

D,K=2304,64
FULL=200058
ROOT='b79c4faf549b42e7e9a0f7e8b1777fbd5a3e422b9f9de969db302db7030cd115'
LOCAL='bc4292c5a0e42cf479f15dc118ccbe030d34d1fd642922c171f373c39fc30c1f'
MANIFEST='ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17'
A,B,C=0,1,2
KEYS=('BF01','fit','binary')
IDS=np.asarray(F.IDS,'<i4')
assert len(set(IDS))==K and tuple(IDS)==F.IDS
ROUTE=(1,3,7,6,4,5,7,3,1,0)*10
CODE_BYTES=18432
KINDS=('lanes','compact')
assert sys.byteorder=='little' and F.BANK.shape==(241,8) and F.BANK.dtype==np.int32

def check(ok,detail):
    if not ok:raise ValueError(detail)
def sha(*xs):
    h=hashlib.sha256()
    for v in xs:h.update(v)
    return h.hexdigest()
def read(p):return json.loads(Path(p).read_text())
def header(slot):
    r=bytes.fromhex(ROOT)
    if slot==A:
        pin=bytes.fromhex(sha(b'Inkling-2-Mini/lm_head.weight/BF16/',r,bytes(F.IDS)))[:20]
        return struct.pack('<4sBBHHH20s',b'BF01',1,0,K,D,D,pin)
    if slot==B:return F.metadata(LOCAL)
    if slot==C:return struct.pack('<4sBBH24s',b'BIN1',K,1,D,r[:24])
    raise ValueError('no such lane')
def validate(slot,packet,pin):
    check(type(slot) is int and slot in (A,B,C),'slot')
    check(type(packet)is bytes and len(packet)==64+CODE_BYTES,'packet length')
    data=memoryview(packet)
    check(packet[:32]==header(slot) and packet[32:64].hex()==sha(data[:32],data[64:])
          and sha(packet)==pin,'bad envelope')
    if slot==B:check(np.frombuffer(packet,dtype='u1',offset=64).max()<=240,'invalid code')
def selected():
    d=Path(os.environ['FIRST'])/'runs'
    f=Path(os.environ['SECOND'])/'runs'
    meta=read(d/'locked.json')
    lock=read(f/'frozen.json')
    check(meta['base_head']==ROOT,'base head')
    def marker(k):return meta['records'][k][meta['chosen'][k]]['sha256']
    pins=[marker('BF01'),lock['fit']['sha256'],marker('binary')]
    files=[d/'BF01.bin',f/'fit.bin',d/'binary.bin']
    for i,x in enumerate(files):validate(i,x.read_bytes(),pins[i])
    return files,pins
def full_head(directory):
    raw=(directory/'manifest.json').read_bytes()
    check(sha(raw)==MANIFEST,'checkpoint revision')
    m=json.loads(raw)
    a=m['tensors']['lm_head.weight']
    check(a['shape']==[FULL,D] and a['dtype']=='BF16','format')
    data=np.empty((FULL,D),'<u2')
    buf=memoryview(data).cast('B')
    n=0
    for x in a.get('spans',[a]):
        s=m['shards'][x.get('shardIndex',x.get('shard'))]['filename']
        with (directory/s).open('rb',buffering=0) as f:
            f.seek(x['offset'])
            got=f.readinto(buf[n:n+x['size']])
            check(got==x['size'],'short read')
            n+=got
    check(n==data.nbytes and sha(data)==ROOT,'head')
    return data
