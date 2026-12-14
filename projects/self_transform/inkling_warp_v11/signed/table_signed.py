"""Generate complete development tables from the fixed scorer and execution ledger."""
from pathlib import Path
from batches import GROUPS
from score_signed import INT8, WALSH
from score_duel import ADAPTERS, decode

def load(p):
    return decode(Path(p).read_text())

def yes(b):
    return 'yes' if b else 'no'

def table(labels,rows):
    print('| '+' | '.join(labels)+' |')
    print('|---|'+'---:|'*(len(labels)-1))
    for row in rows:
        assert len(row)==len(labels)
        print('| '+' | '.join(map(str,row))+' |')
    print()

def triple(row):
    return ' / '.join(str(row[k]) for k in ('correct','ordered','complete_pairs'))

def diagnostic(x):
    return f"{x:.2f}"

def present(verdict,ledger):
    assert verdict['scope']=='development_only' and verdict['blind_locked'] and not verdict['claim_authorized']
    assert not verdict['holdout_qualified'] and verdict['selected_arm'] is None
    study=verdict['groups']
    assert set(study)==set(GROUPS)
    observations={(r['group'],r['size']):r for r in ledger['costs']}
    assert len(observations)==len(ledger['costs'])==len(GROUPS)*len(WALSH)
    assert set(observations)=={(g,int(w[5:])) for g in GROUPS for w in WALSH}
    print('# Independently learned integer changes and reversible adapter deployment\n')
    print('These are public development cases. The raw decision is YES for a strictly positive margin. S1 checks disagreement, S2 exactly two findings, S4 parity of effective amendments. Solo concerns one subject. Binding requires identifying a specified subject. Each contrast contains two opposite decisions. A complete contrast needs both answers right. Ordering requires a strictly higher margin on the positive case.\n')
    print('## Did each method learn the fitting pairs?\n')
    print('Each endpoint uses 25 full-data updates. Fit requires final binary cross-entropy below 0.35 and at least 22 ordered pairs.\n')
    rows=[]
    for g,z in study.items():
        for a in (*ADAPTERS,*WALSH):
            fit=z['fit'][a]['25'] if a in ADAPTERS else z['fit'][a]
            rows.append((g,a,f"{fit['bce']:.5f}",triple(fit),yes(z['qualification'][a]['training_pass'])))
    table(['Group','Method','Loss','Correct / ordered / complete (48 / 24 / 24)','Fit'],rows)
    print('## Which decisions transfer?\n')
    print('Each cell gives correct / ordered / complete, out of 32 / 16 / 16. Offsets use the same 48 fitting scores for that method. They are extra controls for LoRA and diagnostic only for the integer method. Empty cells indicate controls unavailable on the corresponding panel.\n')
    methods=('fp16','q16','q16_offset','icl4','icl8','ridge','contrast','facts','role_ridge','role_contrast','focused',*ADAPTERS,*(a+'_offset' for a in ADAPTERS),*WALSH,*(a+'_offset' for a in WALSH),*INT8)
    table(['Method',*GROUPS],[(a,*[triple(study[g]['validation'][a]) if a in study[g]['validation'] else '' for g in GROUPS]) for a in methods])
    print('### Direct comparison with both trained adapters\n')
    print('Differences compare raw WH01 with the largest counts among both adapters at zero and at their own fitting offsets. Reference winners can differ by metric. A local win requires strict gains on both counts. The stronger screen additionally requires the training, control and unrelated question checks. A win over two underfits cannot establish superiority to a well-trained adapter.\n')
    rows=[]
    for g in GROUPS:
        z=study[g]
        for a in WALSH:
            checks=z['qualification'][a]
            c=checks['strict_checks']
            comps=list(z['walsh_comparisons'][a].values())
            diff=[min(r[k] for r in comps) for k in ('correct_delta','complete_pairs_delta')]
            assert (min(diff)>0)==c['all_four_local_edges']
            rows.append((g,a,yes(z['either_raw_lora_fitted']),*(f'{x:+d}' for x in diff),
                         yes(c['all_four_local_edges']),yes(c['stronger_control']),z['retention'][a]['breaks'],yes(checks['strict_screen'])))
    table(['Group','Packet','Any LoRA fit','Item gain','Pair gain','Local win','Beats controls','Breaks','Strict'],rows)
    print('### Deploying each LoRA as a reversible integer program\n')
    print('I801 uses 43,104 bytes, including the header, integer factors and multipliers. Each reference is that particular 172,032-byte float adapter with the same Q16 base. A ratio at or above 98% concerns correct count only. Different decisions can give the same count.\n')
    rows=[]
    for g in GROUPS:
        for a,b in INT8.items():
            val=study[g]['quantization'][a]['validation']
            ok=val['correct']
            rows.append((g,b,ok['reference'],ok['current'],val['wins'],val['losses'],
                         val['complete_pairs']['delta'],yes(ok['at_least_98_percent']) if ok['reference'] else 'undefined',f"{val['max_abs_logit_difference']:.5f}"))
    table(['Group','Source','Float','Integer','Fixed','Lost','Pair change','98%','Max margin change'],rows)
    print('### Unrelated controls\n')
    print('Correct / newly broken relative to Q16 on the same 16 public questions. Repetition across groups adds no independent controls.\n')
    table(['Method',*GROUPS],[(a,*[f"{r['correct']} / {r['breaks']}" for r in (study[g]['retention'][a] for g in GROUPS)]) for a in ('q16',*ADAPTERS,*WALSH,*INT8)])
    print('## CPU resources\n')
    print('Each fit has a separate launch. Preparation includes building the prefix cache. Rescoring is shown separately. Model loading and validation belong to wall time. Backward includes the corresponding forward pass. The preparation cost of I801 includes its separate source adapter fit, reported with the two LoRA controls. RSS includes mapped weights. Values below are in seconds unless indicated.\n')
    table(['Group','Bytes','Preparation','Rescore','Backward','Encode and change','Wall','Cache MiB','Peak GiB'],
          [(g,size,*(diagnostic(e[k]) for k in ('train_s','fit_rescore_s','backward_s','encode_commit_s','wall_s')),diagnostic(e['cache_bytes']/2**20),diagnostic(e['peak_kib']/2**20)) for (g,size),e in observations.items()])
    rows=[]
    for (g,size),e in observations.items():
        assert (e['replay_val'],e['replay_other'])==(32,16)
        for a,d in e['tests'].items():
            moved=sum(j['changed'] for j in d['displacement'].values())
            ratio=[j['relative']*100 for j in d['displacement'].values()]
            rows.append((g,a,moved,*(f"{x:.4f}" for x in ratio),*(diagnostic(d[k]*1000) for k in ('install_s','undo_s')),diagnostic(e['base_dev_s']),diagnostic(d['dev_s'])))
    print('Each installation and inverse includes signed overflow preflight, commit, SHA-256 and verification of the float view. Displacement is relative Frobenius movement in percent. Evaluation is the entire 32-item batch. These are single CPU timings, separate from the earlier projection-only GPU switches.\n')
    table(['Group','Arm','Changed','L17 %','L23 %','Install ms','Undo ms','Base s','Edited s'],rows)
    stack=ledger['stack']
    assert stack['transitions']==12 and len(stack['states'])==6
    print('The conversion run evaluated each source adapter immediately before its own conversion in the same process. Read includes verification of the factor file. The conversion is charged in addition to fitting, writing the file and installing it. Raw execution times are a single ordered observation per group.\n')
    table(['Group','Source adapter','Read ms','Conversion ms','Source s','Merged s'],
          [(g,d['arm'],diagnostic(d['read_s']*1000),diagnostic(d['encode_s']*1000),diagnostic(d['dev_s']),diagnostic(e['dev_s'])) for g in GROUPS for name in INT8 for e in [observations[g,512]['tests'][name]] for d in [e['conversion']]])
    print('Each replay checks exact validation and retention logits and both starting lattice hashes. A separate 12-transition stack checks six distinct states including out-of-order removal, finishing with the original hashes and margins. This measures restoration only. The two sites use 28,311,552 bytes of codes, 18,432 bytes of scales and 56,623,104 bytes of float computation views. The procedure writes no additional clean backup of the two weight matrices.\n')

if __name__=='__main__':
    present(load('verdict.json'),load('ledger.json'))
