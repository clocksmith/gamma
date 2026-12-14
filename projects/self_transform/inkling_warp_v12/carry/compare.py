"""Consume only the three private BF16 matrices. Print numerical receipts, never model tensors."""
import json,sys
from handoff import receive
from labels import HOME,need,G,gs
from owner import menus,library,paths
from oracle import image

def run(data):
    old=[json.loads(s) for s in (HOME.parent/'residues/observed.jsonl').read_text().splitlines()]
    root=gs.anchors(data)
    need(old[0]['origin']==root,'checkpoint')
    for title,packets in menus().items():
        print('checking',title,file=sys.stderr,flush=True)
        book=library(packets)
        ref={str(k):image(w,book[k]) for k,w in data.items()}
        if title=='learned':
            for j,letter in enumerate('ABC'):
                need(gs.sha(packets[j]).hex()==old[0]['packets'][letter],'menu')
                for k,rec in ref.items():
                    comp=rec['orders'][letter]
                    saved=old[-1]['singles'][letter]['stats'][k]
                    need(abs(saved['loss']/G**2-comp['fixed']['swap7']['squared'])<1e-12 and
                         abs(saved['energy']/G**2-comp['energy'])<1e-8,'wrong seven-bit comparison')
        print('applying',title,file=sys.stderr,flush=True)
        results=paths(data,packets,ref)
        need(gs.anchors(data)==root,'returned bank')
        yield dict(menu=title,root=root,packets=[gs.sha(p).hex() for p in packets],
                   size=sum(map(len,packets)),reports=ref,stream=results)


if __name__=='__main__':
    baseline=json.loads((HOME.parent/'response/domain.json').read_text())
    for record in run(receive(sys.stdin.buffer,baseline)):
        print(json.dumps(record,sort_keys=True,allow_nan=False),flush=True)
