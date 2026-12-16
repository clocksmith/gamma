"""Compute factual, generation, work and storage checks from the recorded run."""
import json
import sys
from recount import RAW,ST14,base,logits,require,read,score,digest


def passes(s):
    return {k for k,v in s['items'].items() if v['pass_native']}


def main(name):
    rows=[json.loads(s) for s in (RAW/(name+'.jsonl')).read_text().splitlines()]
    def get(ev,a=None):
        q,=[r for r in rows if r['event']==ev and r.get('arm')==a]
        return q
    require(rows[-1]==get('complete') and rows[-1]['seconds']<2700 and
            rows[-1]['peak_kib']<52*2**20,'resources')
    require(get('runtime')['threads']==6 and get('open')['logits']==logits
            and get('open')['model']==base,'start')
    p=get('plan')
    require(p['packet']==digest(ST14/'task_packets/rank1.bin') and
            p['fixture']==dict(blocks=192,conv=768,bytes_saved=2064360),'fixture')
    compare=get('comparison')
    require(compare['copy']>compare['split'] and all(len(compare[k])==64 for k in ('first','second')),'layout')
    print('# Full decoding with a short prompt history\n')
    print('Last two digits give earlier visits and number of final prompt tokens at full depth. '
          'Each family uses its own original unsplit reference. Each quality count is out of 16, facts out of 15.\n')
    print('| Arm | Native | With translator | Facts | New | Lost | Text changes |')
    print('|---|---:|---:|---:|---:|---:|---:|')
    reports=[]
    advances=[]
    for family,ref in (('edit',read(RAW/'family01_v111.score.json')),
                       ('shot',read(ST14/'receipts/shots.score.json'))):
        for ident in ('31','21','24'):
            a=family+ident
            p,k=map(int,ident)
            s=score(name,get,a,ref)
            if p==3:
                valid=passes(s)==passes(ref) and get('active',a)['kept']==15
            r=[x for x in rows if x['event']=='batch' and x.get('arm')==a]
            total=lambda u:sum(h[u] for h in r)
            require(total('n')==16 and total('tail')==16*k and total('early_blocks')==(12+12*p)*total('nodes')
                    and total('suffix_blocks')==48*total('tail'),'work')
            require(total('emitted')==sum(x['tokens'] for x in s['items'].values()),'token count')
            for h in r:
                want=0 if p==3 else 12*2*h['n']*8*(h['capacity']-96-k)*128*4-8*h['n']
                require(h['bytes_saved']==h['reference']-h['allocated']==want,'storage')
            pm=total('early_s')+total('split_s')+total('suffix_s')
            saved=100*total('bytes_saved')/total('reference')
            blocks=total('early_blocks')+total('suffix_blocks')
            work=100*(1-blocks/(48*(total('nodes')+total('tail'))))
            ok=valid and passes(ref)<=passes(s) and get('active',a)['kept']==15
            reports.append(f"| {a} | {blocks:,} | {work:.2f}% | {max(h['allocated'] for h in r):,} | "
                           f"{saved:.2f}% | {pm:.2f} | {total('decode_s'):.2f} | {total('emitted')} | {ok} |")
            if p==2 and ok:
                advances.append(a)
    print('\n| Arm | Prompt block rows | Fewer | Largest history B | Less across batches | Prompt s | Decode s | Tokens | Preserves |')
    print('|---|---:|---:|---:|---:|---:|---:|---:|---:|')
    print(*reports,sep='\n')
    print('\nPrompt work savings use the same prefix sharing and suffix split. '
          'Storage counts allocated persistent history tensors summed over request batches against independent full slots. '
          'Timing is a single run.\n')
    print('Eligible short variants for a separate check — '+(', '.join(advances) or 'none')+'.')


if __name__=='__main__':
    main(sys.argv[1])
