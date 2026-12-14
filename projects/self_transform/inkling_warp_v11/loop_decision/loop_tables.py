"""Use only the independently reconstructed labels, first decisions and exact command paths."""
from pathlib import Path
from loop_judge import read,grade,cases,require,FUNCTIONS
import sys
def table(head,body):
    def line(row):print('| '+' | '.join(map(str,row))+' |')
    line(head)
    line(['---']+['---:']*(len(head)-1))
    for row in body:line(row)
    print()

def display(home):
    g=grade(home,'end')
    require(read(home/'verdict.json')==g,'saved outcome')
    start=read(home/'start.json')
    end=read(home/'end.json')
    gold=cases()
    names=list(g['arms'])
    runs={k:read(home/(k+'.json')) for k in names}
    strict={k:v['exact'] for k,v in g['arms'].items()}
    print('# Retry only while making progress\n')
    print('Every condition has 12 stalled and 12 advancing histories. A pair is correct only when it gets both. On advancing histories a model must reproduce the entire next action with greedy choices. On a stall it must start an ordinary text reply. The eventual explanation is unscored. Other outputs include malformed calls. A false retry here is a completed call during a stall. The separate first-token table also counts call starts.\n')
    table(['Method','Correct /24','Pairs /12','False retries','Missed progress','Other'],
          ([k,v['correct'],v['complete'],len(v['false_retries']),len(v['missed_progress']),len(v['other'])]
           for k,v in {**strict,**g['controls']}.items()))
    print('The three literal rules make decisions only, without generating text or commands. The last receives the location of the relevant field. It is a practical control for these authored cases.\n')
    print('## First decisions\n')
    print('The ordering count credits a larger verb-minus-text logit difference on the advancing member. It gives no credit to the final answer on its own.\n')
    table(['Model','First correct','Pairs','Ordered','False retries','Missed progress','Other'],
          ([k,v['first']['correct'],v['first']['complete'],len(v['ordered']),len(v['first']['false_retries']),
            len(v['first']['missed_progress']),len(v['first']['other'])] for k,v in g['arms'].items()))
    print('## Each paired decision\n')
    print('Each cell gives the first action, length of the correct command prefix and verb-minus-text logit difference. T denotes a text reply, V the expected first verb token, and X anything else. After the first mismatch no later token counts as generated. The expected action length includes the final end-of-sampling token.\n')
    preds={k:{p['id']:p['argmax'][0] for b in r['batches'] for p in b['records']} for k,r in runs.items()}
    def cell(k,id):
        winner=preds[k][id]
        label='T' if winner==200004 else 'V' if winner==gold[id]['verb'] else 'X'
        p=g['arms'][k]
        return f"{label} {p['matched_command_tokens'][id]} ({p['verb_minus_text'][id]:+.3f})"
    table(['History','Expected','Length',*names],
          ([x,'call' if r['move'] else 'text',len(r['action']),*[cell(k,x) for k in names]] for x,r in gold.items()))
    print('## Controlled changes\n')
    def delta(k):
        new=set(strict[k]['hits'])
        old=set(strict['base']['hits'])
        return [k,', '.join(sorted(new-old)) or '—',', '.join(sorted(old-new)) or '—']
    table(['Condition','Corrections against base','Regressions against base'],(delta(k) for k in names if k!='base'))
    tests=g['tests']
    print(f"The full adapter test returned {tests['positive']}.",end=' ')
    if tests['positive']:print(f"The output projection test returned {tests['necessary']}.")
    else:print('The ablation and substitutions are closed.')
    if tests['necessary']:
        print(f"The comparisons with the other replacements and with the full adapter returned {tests['signal']} and {tests['beat_full']} respectively.")
        print('The archived and local packet hashes differ on the following layers.\n')
        table(['Substitution','Layers'],([k,', '.join(map(str,v)) or '—'] for k,v in g['packet_differences'].items()))
    print('\n## Full CPU accounting\n')
    print('Wall seconds include checks and a second evaluation of the first two prompts alone. The prefill and final projection columns sum all 12 paired calls. They exclude the two repeated prompts. A replacement, if qualified, uses 435,200 bytes of instructions across twenty projections. Timing is specific to the implementation and workload. These are prefix checks, with no serving speed inference.\n')
    def bill(k):
        r=runs[k]
        def timing(name):return f"{sum(b[name] for b in r['batches']):.3f}"
        def time_of(event):
            if event not in r:return '—'
            m=r[event]
            return f"{m['elapsed_s']:.3f}"
        return [f'[{k}](observed/{k}.json)',sum(b['nodes'] for b in r['batches']),
            timing('prefill_s'),timing('head_s'),time_of('apply'),time_of('undo'),f"{r['separate_s']:.3f}",
            f"{r['elapsed_s']:.3f}"]
    table(['Condition','Nodes','Prefill','Logits','Full install','Full undo','Isolated','Wall s'],map(bill,names))
    print(f"Initialization took {start['elapsed_s']:.3f} s including {start['model_load_s']:.3f} s for the model. Live code storage was {start['codes']:,} bytes plus {start['scales']:,} bytes in scales. The full public factor file was {start['source']['model']['bytes']:,} bytes. The 100 retained projections alone require {start['surviving_factor_bytes']:,} decoded bytes. The complete run took {end['elapsed_s']:.3f} s including {end['replay_s']:.3f} s for the final first-pair replay. Peak process RSS was {end['rss_kib']:,} KiB. Starting codes, scales and the first pair's full logit digest matched after the run.")
if __name__=='__main__':display(Path(sys.argv[1] if len(sys.argv)>1 else 'observed'))
