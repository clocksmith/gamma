"""BF01, finite sign changes on single-storage CPU BF16 heads. Only caller holds write access."""
import hashlib
import struct
import sys
import time

import numpy as np
import torch

from panel import IDS

D, K = 2304, 64
HEADER = struct.Struct('<4sBBHHH20s')
GROUPS = (56,248,2304)


def digest_tensor(t):
    if not t.is_contiguous() or t.device.type!='cpu':
        raise ValueError('need contiguous CPU bytes')
    return hashlib.sha256(memoryview(t.detach().view(torch.uint8).numpy())).hexdigest()


def make_header(root,n):
    bind = bytes.fromhex(root)
    if len(bind)!=32 or n not in GROUPS or len(set(IDS))!=K:
        raise ValueError('wrong contract')
    tag = hashlib.sha256(b'Inkling-2-Mini/lm_head.weight/BF16/'+bind+bytes(IDS)).digest()[:20]
    return HEADER.pack(b'BF01',1,0,K,D,n,tag)


def pack(root,flip):
    if flip.dtype!=torch.bool or flip.device.type!='cpu' or flip.ndim!=2 or flip.shape[0]!=K:
        raise ValueError('expected Boolean row masks')
    header=make_header(root,flip.shape[1])
    raw=np.packbits(flip.numpy(),bitorder='little').tobytes()
    return header+hashlib.sha256(header+raw).digest()+raw


def parse(root,packet):
    if not isinstance(packet,bytes) or len(packet)<64:
        raise ValueError('bad packet')
    n=HEADER.unpack_from(packet)[5]
    if (packet[:32]!=make_header(root,n) or len(packet)!=64+K*n//8 or
            hashlib.sha256(packet[:32]+packet[64:]).digest()!=packet[32:64]):
        raise ValueError('invalid packet or base')
    return n

def expanded(root,packet):
    g=parse(root,packet)
    raw=np.frombuffer(packet,dtype=np.uint8,offset=64)
    b=np.unpackbits(raw,bitorder='little').reshape(K,g)
    return torch.from_numpy(b[:,np.arange(D)%g].copy()).bool()


def selected_sha(head):
    h=hashlib.sha256()
    for r in IDS:
        h.update(memoryview(head[r].view(torch.uint8).numpy()))
    return h.hexdigest()


def reference(head,root,packet):
    """Independent scalar reference. Keep one row temporarily, before the first write."""
    g=parse(root,packet)
    h=hashlib.sha256()
    for k,r in enumerate(IDS):
        raw=bytearray(memoryview(head[r].view(torch.uint8).numpy()))
        for c in range(D):
            b=k*g+c%g
            if packet[64+b//8] & (1<<(b%8)):
                raw[2*c+1]^=128
        h.update(raw)
    return h.hexdigest()


def check_site(head):
    if (head.dtype!=torch.bfloat16 or head.ndim!=2 or head.shape[0]<=max(IDS)
        or head.shape[1]!=D or not head.is_contiguous() or head.device.type!='cpu'
        or head.requires_grad or sys.byteorder!='little'):
        raise ValueError('wrong storage')


def toggle(head,root,packet,before,after):
    """No original weights, sign plane or edited matrix retained. Call under exclusive ownership."""
    start=time.perf_counter_ns()
    check_site(head)
    n=parse(root,packet)
    if selected_sha(head)!=before:
        raise ValueError('unexpected state')
    # The entire mask and all addresses are checked before changing a parameter.
    # Fixed workspace, reused row by row. Every possible sign pattern is admissible.
    sign=np.array([0,-32768],dtype=np.int16)
    lookup=np.arange(D)%n
    raw=np.frombuffer(packet,dtype=np.uint8,offset=64).reshape(K,n//8)
    rows=head.view(torch.int16)
    prepared=time.perf_counter_ns()
    for k,r in enumerate(IDS):
        bits=np.unpackbits(raw[k],bitorder='little')
        rows[r].bitwise_xor_(torch.from_numpy(sign[bits[lookup]]))
    done=time.perf_counter_ns()
    actual=selected_sha(head)
    if actual!=after:
        raise RuntimeError('transition mismatch, reject session')
    end=time.perf_counter_ns()
    return dict(preflight_ns=prepared-start,write_ns=done-prepared,check_ns=end-done,
                total_ns=end-start,digest=actual)


def partition(root,packet):
    if parse(root,packet)!=D:
        raise ValueError('partition expects full width')
    x=expanded(root,packet)
    row=torch.arange(K).view(-1,1)%3
    return [pack(root,x & (row==j)) for j in range(3)]


def xor_packet(root,parts,mask):
    if len(parts)!=3 or not 0<=mask<8:
        raise ValueError('bad component set')
    flags=torch.zeros(K,D,dtype=torch.bool)
    for j,p in enumerate(parts):
        if mask&(1<<j):
            flags.logical_xor_(expanded(root,p))
    return pack(root,flags)
