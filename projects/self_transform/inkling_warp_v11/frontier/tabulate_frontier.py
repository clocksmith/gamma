"""One or two scored adapters. Treat all ceilings as hindsight, never as trained rules."""
from pathlib import Path
from score_duel import decode
from batches import GROUPS
from capacity import METRICS,SOURCES

def show(verified,raw):
    assert set(verified)==set(raw['groups'])==set(GROUPS)
    def cell(d):
        return ' / '.join(str(d['complete_pairs' if k=='complete' and k not in d else k]) for k in METRICS)
    print('# Best possible decisions from one or two LoRA scores\n')
    print('Numbers show correct items / complete pairs / ordered pairs, out of 32 / 16 / 16. Each of the three maxima can use its own monotone function and all true answers. A deployed classifier cannot use these answers. The zero rows give outcomes at the original decision threshold.\n')
    print('| Group | Plain zero | SVD zero | Plain ceiling | SVD ceiling | Joint ceiling |')
    print('|---|---:|---:|---:|---:|---:|')
    for g in GROUPS:
        v=raw['groups'][g]['validation']
        top=verified[g]
        for a in SOURCES[:2]:
            assert top[a]['complete']==v[a]['increasing_ceiling']
            assert top[a]['ordered']==v[a]['ordered']
            assert all(top[a][k]<=top['both'][k] for k in METRICS)
        print('|',g,'|',' | '.join([cell(v[a]) for a in SOURCES[:2]]+[cell(top[a]) for a in SOURCES]),'|')
    print('\nWhere both adapters score a negative example at least as high as its paired positive, every jointly nondecreasing combiner must also tie or reverse that pair. Other obstructions can arise from comparisons across different pairs. The verified maxima account for both. They give no bound for another layer, another optimizer, nonmonotone functions, or a model retrained on new evidence.\n')
if __name__=='__main__':show(decode(Path('verified.json').read_text()),decode(Path('../duel/verdict.json').read_text()))
