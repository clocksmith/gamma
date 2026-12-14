"""Derive comparisons from unrelated scoring code. No model, logit fitting or selection."""
from pathlib import Path
from decision_check import SHAPES, SITE, FITTED, ADAPTERS
from score_duel import GROUPS
from score_signed import WALSH
from table_signed import table,load,triple,yes

def show(scores,receipts):
    assert scores['blind_locked'] and not scores['promotion']
    data=scores['groups']
    print('# Five methods at layer 23, with two recurrent reference adapters\n')
    print('Each column contains 32 public development decisions from a retired panel. Cells give correct items, strictly ordered pairs and pairs with both decisions correct. Denominators are 32, 16 and 16. S1 means disagreement, S2 exactly two consequences, S4 effective amendment parity. Binding includes a second subject. An empty cell means the control was absent.\n')
    methods=['fp16','q16','q16_offset','icl4','icl8','ridge','contrast','facts','role_ridge','role_contrast','focused']
    methods.extend(a+suffix for a in (*ADAPTERS,*SHAPES,*WALSH) for suffix in ('','_offset'))
    def row(a):
        return [a]+[triple(z[a]) if a in z else '' for z in (data[g]['validation'] for g in GROUPS)]
    table(['Method',*GROUPS],map(row,methods))
    print('## Direct comparison with trained adapters\n')
    print('The integer program uses its original zero cutoff. Each adapter gets two cuts, zero and its own fitting intercept. Each lead uses the largest adapter count for that metric, which can come from different adapters. Both leads must be positive. Fit in this table means at least one rank-four adapter achieved training loss < 0.35 and at least 22/24 ordered training pairs. Retention gives correct out of 16, then how many previously correct answers were lost. The final column requires every additional test on the conditional program. The two other programs are controls.\n')
    def differences(g,a):
        z=data[g];c=z['comparisons'][a]; r=z['retention'][a]
        items,pairs=[min(c['versus'][b+s][key] for b in ADAPTERS for s in ('','_offset'))
                     for key in ('correct_delta','complete_pairs_delta')]
        assert c['local_edge']==(items>0 and pairs>0)
        return [g,a,f'{items:+d}',f'{pairs:+d}',yes(c['local_edge']),yes(c['checks']['any_fitted_rank_four']),
                f"{r['correct']} / {r['breaks']}",yes(c['strict_coupling']) if a=='coupling' else '']
    table(['Group','Program','Items','Complete','Both','Fit','Keep / lost','Full test'],
          [differences(g,a) for g in GROUPS for a in SHAPES])
    print('## Exactly matched movement\n')
    print('Here the comparison uses raw cutoffs on both sides. Show corrections and new errors by the conditional edit relative to each alternative. See verdict.json for every item ID, both cutoffs and the check against the stronger controls.\n')
    rows=[]
    for g in GROUPS:
        for b in ('q16','translation','placebo',*ADAPTERS):
            d=data[g]['comparisons']['coupling']['versus'][b]
            rows.append([g,b,d['wins'],d['losses'],len(d['gained_pair_ids']),len(d['lost_pair_ids'])])
    table(['Group','Reference','Fixed','Broken','Gained pairs','Lost pairs'],rows)
    print('## Optimization and controls\n')
    print('Every terminal method received 48 training items and 25 updates targeting margins ±2. Fitting cells use 48 / 24 / 24. Loss denotes binary cross-entropy for comparison with the recurrent adapters. Misses count how often the local model predicted an improvement in squared error and the next exact score showed none. Movement is relative to the unedited projection. Crossings count pairs where the first change alters how the second sign acts. A zero count means no such dependence on that run.\n')
    def fitrow(g,a):
        z=data[g];r=receipts[g];v=r['arms'][a];fit=z['fit'][a]
        return [g,a,triple(fit),f"{fit['bce']:.4f}",yes(z['qualification'][a]['training_pass']),
                f"{100*v['final_movement']/r['norm']:.4f}%",v['false_improvements'],
                v.get('crossed',''),f"{v['fit_s']:.2f}",f"{r['evaluation'][a][0]:.2f}"]
    table(['Group','Method','Fit','Loss','Fitted','Movement','Misses','Crossings','Fit s','Dev s'],
          [fitrow(g,a) for g in GROUPS for a in FITTED])
    print('## Replay checks and cost\n')
    print('Parity compares the cached derivative to the full weight derivative on the first batch, and the largest absolute endpoint discrepancy across five final fits. Equivalence compares the installed translation to an external rank-one computation on development and retention. Hash verification is included in both transitions. Report all single observations. These CPU times do not estimate steady-state GPU speed.\n')
    rows=[]
    for g in GROUPS:
        z,r=data[g],receipts[g];v=r['arms']['coupling']
        assert r['factor']=='bea41bddeac29b2df68fc560ce10475f0a81ec3589a454d92f442e78f8578b4f'
        assert r['changed']==6887424
        rows.append([g,f"{r['gradient']:.3g}",f"{max(x['terminal_gap'] for x in r['arms'].values()):.3g}",
                     f"{max(z['equivalent_max_val'],z['equivalent_max_keep']):.3g}",r['cache_bytes'],
                     f"{r['cache_s']:.2f}",f"{r['peak_kib']/2**20:.2f}",f"{1000*v['install_s']:.2f}",
                     f"{1000*v['inverse_s']:.2f}",f"{r['seconds']:.1f}"])
    table(['Group','Gradient','Endpoint','Equivalent','Cache B','Cache s','Peak GiB','Apply ms','Undo ms','Total s'],rows)
    print('Each integer packet includes 64 header and check bytes and 384 bytes of column signs. Each depends on two existing readout rows (9,216 half-precision bytes) and the pinned quantized base. Decoding derives 4,608 bytes of integer amplitudes. The two-site reference retains integer codes and a separate FP32 computation view. Here a 448-byte file is a transmission cost. The cache column counts full and reduced fitting tensors, excluding the model, allocator slack, paths, signs, gradients and temporary products. The resident maximum includes the process and memory-mapped weights.')

if __name__=='__main__':
    show(load('verdict.json'),{g:load(Path('runs')/(g+'.receipt.json')) for g in GROUPS})
