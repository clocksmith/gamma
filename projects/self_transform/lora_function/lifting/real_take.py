"""Undo with nothing but the edited weights and the packet. usage: real_take.py FOLDER"""
import sys, time
from pathlib import Path
import torch as t
import lifting as a1
folder = Path(sys.argv[1]); t.set_num_threads(6); begin = time.time(); w = t.load(folder/'edited.pt'); p = a1.unpack_packet((folder/'packet.sttl').read_bytes()); a1.apply_torch_packet(w, p, -1); t.save(w, folder/'undone.pt'); print(f'undone in {time.time()-begin:.0f} s')
