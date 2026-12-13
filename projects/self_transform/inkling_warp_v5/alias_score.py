"""Audit the permutation against the same answers and the equivalent rewrite."""
import hashlib,json
from pathlib import Path
from score import score
from rescore_iq03 import derive, read_rows

events=read_rows(Path('a2.jsonl'))
setup=read_rows(Path('q1.jsonl'))[2]
assert events[0]['source']==hashlib.sha256(Path('alias.mjs').read_bytes()).hexdigest()
assert events[0]['start']==events[-1]['end'] and events[-1]['type']=='done'
assert events[2]['base']==setup['base']
p=next(r for r in events if r['type']=='dictionary')
pkt=bytes.fromhex(p['hex'])
assert len(pkt)==52 and pkt[:4]==b'SW05' and hashlib.sha256(pkt[:36]).digest()[:16]==pkt[36:]
assert pkt[4:20].hex()==events[0]['pin'][:32]
assert [int.from_bytes(pkt[i:i+4],'little') for i in range(20,36,4)]==[45210,86675,45504,109065]
s,t=[r for r in events if r['type']=='swap']
assert not s['undo'] and t['undo']
assert s['after']==[p['before'][i^1] for i in range(4)] and t['after']==p['before']
raw=[r for r in events if r['type']=='answer']
by={(r['id'],r['arm']):r['text'] for r in raw}
assert len(raw)==len(by)==43
answers=read_rows(Path('all.jsonl'))
cases=json.loads(Path('cases.json').read_text())
gate=score(cases,answers+[r for r in raw if r['arm'] in ('swap','rewrite')])
assert by['2-birch','reset']==next(r['text'] for r in answers if r['arm']=='base' and r['id']=='2-birch')
arithmetic=[r for r in read_rows(Path('../inkling_warp_v4/prompts.jsonl')) if r['task']=='retention']
retained={a:sum(by[r['id'],a].strip()==derive(r) for r in arithmetic) for a in ['control','retained']}
assert len(arithmetic)==8
b,e=gate['arms']['base'],gate['arms']['swap']
report=dict(score=gate,matched_rewrite=sum(by[x['id'],'swap']==by[x['id'],'rewrite'] for x in cases),
            retention=retained,allows_composition=e['net_correct_pairs']>=3 and
            e['wrong_no']<=b['wrong_no'] and retained['retained']==retained['control']==8,
            collision={i:dict(original=by[i,'rewrite'],swapped=by['reverse-'+i,'reverse'])
                       for i in ['2-birch','2-cedar']},
            verified_ms=[s['verifiedMs'],t['verifiedMs']], move_ms=[s['ms'],t['ms']],
            prepare_ms=p['prepareMs'],packet_bytes=len(pkt),swap_command_and_scratch_bytes=24,
            verifier_readback_bytes=p['stride']*4,peak_process_KiB=events[-1]['peakKiB'])
print(json.dumps(report,indent=2))
