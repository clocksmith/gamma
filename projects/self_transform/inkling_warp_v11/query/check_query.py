"""Compare the production CPU path with an independent, single-tensor proof."""
import os,json
from pathlib import Path
from types import SimpleNamespace
import numpy as np
import torch as t
import qr, reference

def check_at(w,ref):
    handle=SimpleNamespace(layers={23:{qr.SITE:w}},d={'model.layers.23.'+qr.SITE:w})
    live=qr.Query(handle)
    base=ref['base']
    qr.require(live.base==base['codes'] and live.compute==base['compute'] and
               live.original==base['raw'] and live.half==base['half'],'starting state')
    for code,j in enumerate([0,-1,1]):
        packet=qr.packet(live.base,np.full(qr.PAIRS,code))
        rec=live.move(packet)
        target=ref['instructions'][str(j)]
        qr.require(rec['roots']==(target['codes'],target['compute']),'program')
        qr.require(rec['changed']==target['changed'],'movement')
        undo=live.move(packet,True)
        qr.require(undo['roots']==(live.base,live.compute),'return')
    print('All actions agree across the complete projection. Original state here means Q16.')

if __name__=='__main__':
    t.set_num_threads(1)
    w=t.from_numpy(reference.array(Path(os.environ['MODEL'])))
    check_at(w,json.loads(Path('pins.json').read_text()))
