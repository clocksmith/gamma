"""End-to-end cross-process smoke using one generated, full-sized key projection."""
import gc,json
from pathlib import Path
import numpy as np
from trial import Decoder,cast_table,one
from test_storage import example
import joint as j
import storage as st

def check_length(w,data,site,config,table):
    # Recompute the integrity checksum to exercise length checks inside a valid header.
    ref=st.audit(w,data,site,table)
    st.install(w,data,site,'phase16',config,ref,table)
    tile=w[-j.core.CHUNK:].ravel()
    pilot,_=j.order(tile)
    record=list(j.FORMAT.unpack(j.packed(tile[pilot]&1)))
    untouched=tile[pilot].copy()
    record[5]=len(data)+1
    tile[pilot]&=65534
    prefix=j.FORMAT.pack(*record)[:-32]
    tile[pilot]|=j.bits(prefix+j.digest(prefix,tile))
    altered=j.digest(w)
    try:st.restore(w,site,config)
    except ValueError as e:assert str(e)=='frame' and j.digest(w)==altered
    else:raise AssertionError('bad length accepted')
    tile[pilot]=untouched
    assert st.restore(w,site,config)[0]==data and j.digest(w).hex()==ref['initial']

def main():
    path=Path('learned/generators.bin')
    pin=j.digest(path.read_bytes()).hex()
    cfg=st.configuration(path,pin)
    tab=cast_table()
    site=0
    with Decoder(pin) as reader:
        w=reader.view(site)
        temp,raw,_=example(w.shape)
        w[:]=temp
        del temp
        check_length(w,raw,site,cfg,tab)
        n=32*w.shape[1]
        arrays=[(np.frombuffer(raw,'<u2')[:n].copy().reshape(32,w.shape[1]),
                 np.frombuffer(raw,'<u2')[n:].copy().reshape(w.shape[0],32))]
        del raw
        ref,results=one(site,w,arrays,cfg,tab,reader)
        assert not arrays and j.digest(w).hex()==ref['initial']
        assert set(results)==set(j.ARMS) and all('rejected' not in v for v in results.values())
        print('Cross-process decoder, four exact restorations and framed late-length fault checked.')
        del w
if __name__=='__main__':main()
