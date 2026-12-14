"""Prepare immutable packets. A separate process checks every destination from the original shards."""
from pathlib import Path
import time,json,resource,os
import torch as t
import independent_fields as proof
import lattice as L
import train
from schedule import SITES,STATES,GROUPS

def reference(root,adapters,output):
    start=time.monotonic()
    matrices=[proof.file_codes(root,index) for index in (0,1)]
    scales={s:t.from_numpy(matrices[i][1]) for i,s in enumerate(SITES)}
    methods={}
    packet={}
    info={}
    for k,g in GROUPS.items():
        folder=adapters/g
        expected=json.loads((folder/'locked.json').read_text())['svd_lora']
        a=folder/'svd_lora.f32'
        t0=time.monotonic()
        params=train.decode(a,expected)
        blob=packet[k]=L.rank_packet(params,scales)
        t1=time.monotonic()
        with (output/(k+'.bin')).open('xb') as f:f.write(blob)
        methods[k]=[proof.packet(blob,i,a.read_bytes(),scale) for i,(_,scale) in enumerate(matrices)]
        checked=time.monotonic()
        info[k]=dict(group=g,source_sha=expected,packet_sha=proof.sha(blob),bytes=len(blob),
                     compile_s=t1-t0,packet_check_save_s=checked-t1)
    refs={}
    for state in sorted(set(STATES)):
        begin=time.monotonic()
        items=[proof.materialize(q,s,[methods[k][i] for k in state]) for i,(q,s) in enumerate(matrices)]
        refs[state]=dict(sha=[x['codes'] for x in items],sites=items,seconds=time.monotonic()-begin)
    assert refs['']['sha']==list(proof.Q16)
    assert len(set(tuple(v['sha']) for v in refs.values()))==len(refs)
    return dict(packets=info,states=refs,seconds=time.monotonic()-start,
                rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
if __name__=='__main__':
    print(json.dumps(reference(Path(os.environ['MODEL']),Path('reference'),Path('receipts')),indent=2))
