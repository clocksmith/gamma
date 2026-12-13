import json
from pathlib import Path
rows=json.loads(Path('basis/capture.json').read_text())
assert len(rows)==14
print('# Greedy projection screen\n')
print('Percentage of target squared norm retained before coefficient quantization. Higher is better. Each pair of columns gives the 16-atom and 24-atom results.\n')
print('| Layer | Factor | Dictionary | Missing 16 | Missing 24 | Time 16 | Time 24 |')
print('|---:|---|---|---:|---:|---:|---:|')
for site in [23,17]:
    for name,r in rows.items():
        if not name.startswith(('output/',str(site)+'/')):continue
        factor='output' if name.startswith('output/') else 'input'
        energy=r['energy']
        values=[energy[str(k)][task+'-'+str(site)] for task in ['missing','time'] for k in [16,24]]
        assert all(0<=x<.85 for x in values)
        assert all(values[i]<=values[i+1] for i in [0,2])
        print('|',site,'|',factor,'|',name.split('/',1)[1],'|',' | '.join(f'{v*100:.2f}' for v in values),'|')
print('''
All tested dictionaries missed 85%. Even the best 24-atom input result fell below 24%. For comparison, v8 selected 88 entries directly and retained 57.42% (missing) and 43.82% (time) at layer 23. These budgets and parameterizations differ. We rejected the tested reconstructions. Greedy failure does not upper-bound the best sparse fit. No mixed dictionary, residual-coordinate supplement or new codec was evaluated.

## What the target means

For a fixed, unit-length input direction d and output perturbation u, adding u dᵀ to the output projection adds u times the scalar dᵀk at each position. We differentiated binary loss through the packed network and contracted the local gradients against that scalar. At layer 17 this sums over all three uses of the same parameter. At each top-eight routing choice the derivative is local to the selected experts. The scores here measure reconstruction of this chosen direction. They say nothing directly about accuracy after a finite step.

The v8 layer-23 keys come from the archived native run. The CPU reconstruction had cosine 0.99999993 on missing information and 0.99765942 on deadlines. For layer 17 we obtained a separate direction per pass from CPU keys and normalized the sum. It is a new diagnostic target. The VJP uses the CPU checkpoint path at each site, with FP32 accumulation and selected packed experts. The four packed matmul adjoint checks had relative errors below 0.000003. These are numerical checks, not an identity claim across runtimes.

E denotes unnormalized frozen token embeddings. The alternatives project through query, output gate, or value matrices. For value we repeat each of eight KV heads three times. Anchor refers to the real hidden states after layer 5 on the sixteen fitting prompts, with the same projection for input dictionaries. Neither those states nor the original embeddings directly equal the gated attention input. All layer-5 states were available optimistically without a packet charge. Head denotes the frozen 200,058-row output matrix. See [scores and selected atom indices](capture.json), [target construction](probe.py), [packed adjoint](transpose.c) and [selection](omp.py).''')
