"""Serial switching of whole tagged output rows between two policies. No spare weight array."""
import hashlib
import time
import numpy as np

from foldcode import BANK,D,K,STEP,LOCAL,IDS,digest,decode,row_change


def after_one(src,codes,dest,j):
    # Decode at most one row. To switch directly between two active programs
    # their residual is the same, so the two translations compose exactly.
    if codes is None:
        return row_change(src,dest[j],False)
    if dest is None:
        return row_change(src,codes[j],True)
    delta=STEP*(BANK[dest[j]]-BANK[codes[j]]).reshape(-1)
    values=src.view('<i2').astype('<i4')+delta
    if values.min() < -32768 or values.max()>32767:
        raise OverflowError('intermediate destination outside int16')
    return values.astype('<i2').view('<u2')


class Live:
    def __init__(self,words,root,policies,rows=IDS):
        if (words.dtype!=np.dtype('<u2') or not words.flags.writeable or not words.flags.c_contiguous or
                rows not in (IDS,LOCAL) or words.shape!=((K if rows==LOCAL else 200058),D) or
                list(policies)!=['fit','uncorrected'] or digest(words,rows)!=root):
            raise ValueError('storage or start')
        self.words=words
        self.rows=rows
        self.root=root
        self.packets=dict(policies)
        self.active='base'
        self.pins={'base':root}
        start=time.perf_counter_ns()
        for name,p in self.packets.items():
            h=hashlib.sha256()
            codes=decode(root,p)
            for j,r in enumerate(rows):
                h.update(row_change(words[r],codes[j],False))
            self.pins[name]=h.hexdigest()
        self.ref_ns=time.perf_counter_ns()-start

    def move(self,dest):
        start=time.perf_counter_ns()
        origin=self.active
        if dest==origin or dest not in self.pins or digest(self.words,self.rows)!=self.pins[origin]:
            raise ValueError('bad state or action')
        old=None if origin=='base' else decode(self.root,self.packets[origin])
        new=None if dest=='base' else decode(self.root,self.packets[dest])
        proposed=hashlib.sha256()
        for j,r in enumerate(self.rows):
            proposed.update(after_one(self.words[r],old,new,j))
        if proposed.hexdigest()!=self.pins[dest]:
            raise ValueError('failed preflight, no writes')
        pre=time.perf_counter_ns()
        for j,r in enumerate(self.rows):
            self.words[r]=after_one(self.words[r],old,new,j)
        end=time.perf_counter_ns()
        actual=digest(self.words,self.rows)
        if actual!=self.pins[dest]:
            raise RuntimeError('commit mismatch, cannot continue')
        self.active=dest
        stop=time.perf_counter_ns()
        return dict(origin=origin,destination=dest,sha=actual,
                    preflight_ns=pre-start,write_ns=end-pre,verification_ns=stop-end,total_ns=stop-start)

    def negative(self):
        before=digest(self.words,self.rows)
        original=self.packets['fit']
        try:
            self.packets['fit']=original[:-1]+bytes([original[-1]^1])
            self.move('fit')
        except ValueError:
            if self.active!='base' or digest(self.words,self.rows)!=before:
                raise RuntimeError('partial write')
        else:
            raise RuntimeError('accepted invalid checksum')
        finally:
            self.packets['fit']=original
        return before

    def hundred(self):
        if self.active!='base':
            raise ValueError('order')
        return [self.move(to) for to in ['fit','uncorrected','fit','base',
                 'uncorrected','base','fit','uncorrected','fit','base']*10]
