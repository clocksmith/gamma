"""Apply every emitted, frozen naming choice to the exposed 80-program oracle suite."""
import argparse
import ast
from collections import Counter
import hashlib
import json
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
EXPERIMENT = HERE.parents[1]
LIT = EXPERIMENT.parent
sys.path[:0] = [str(HERE.parent),str(EXPERIMENT), str(LIT/'b3-dict64-transfer-v1')]
from rewrite_eval import variants
import cohort_loader
from replay import verify_inputs


def digest(b):
    return hashlib.sha256(b).hexdigest()


def js_harness():
    tree = ast.parse((LIT/'verify_execution.py').read_text())
    source = next(ast.literal_eval(x.value) for x in tree.body if isinstance(x,ast.Assign) and
                  any(isinstance(n,ast.Name) and n.id=='HARNESS' for n in x.targets))
    return source.replace('packet.interface === "function" ? "solve" : "Solution"','packet.entry')


def observations(src, problem, root):
    packet = {'interface':'class' if problem['original_interface']=='class' else 'function',
              'entry':problem['original_entry'],'method':problem['method'],
              'calls':[{'args':c['args']} for c in problem['cases']]}
    (root/'inputs.json').write_text(json.dumps(packet))
    (root/'program.js').write_bytes(src)
    try:
        done = subprocess.run(['node','--jitless','--single-threaded','--max-old-space-size=64','harness.cjs'],
                       cwd=root,capture_output=True,timeout=8,check=True)
        obs = [json.loads(s) for s in done.stdout.splitlines()]
        if obs[-1] != {'done':len(packet['calls'])} or len(obs)!=len(packet['calls'])+1:
            return [],'incomplete'
        if any(o.get('i')!=i for i,o in enumerate(obs[:-1])):
            return [],'bad_indices'
        return obs[:-1],''
    except (subprocess.SubprocessError,ValueError, IndexError) as exc:
        return [],type(exc).__name__


def run():
    verify_inputs('behavior')
    cohort=cohort_loader.load_matched80()
    problems=cohort['problems']
    raw=[p['original_source'].encode() for p in problems]
    all_variants=variants(raw)
    rows=[]
    secs=0
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d)
        (tmp/'harness.cjs').write_text(js_harness())
        for p,source,(status,canon,terser,choices) in zip(problems,raw,all_variants,strict=True):
            forms = dict(original=source,canonical=canon,terser=terser)
            forms.update({f'choice_{i}':v for i,v in enumerate(choices)})
            verified={}; ref=None
            count=len(p['cases'])
            for code in dict.fromkeys(forms.values()):
                begin=time.monotonic(); obs,err=observations(code,p,tmp); secs+=time.monotonic()-begin
                passed=[]; failures=Counter()
                for i,case in enumerate(p['cases']):
                    if i>=len(obs): success,reason=False,err or 'missing'
                    else:
                        success,reason=cohort_loader.check_matched80_case(p['id'],i,case,obs[i],cohort['check_modules'],
                                                                     None if ref is None else ref[i])
                    if not success:failures[reason]+=1
                    passed.append(success)
                if code==source:
                    ref=[{k:o.get(k) for k in ('result','args_after','error')} for o in obs]
                    if len(ref)!=count:
                        ref=[{} for _ in range(count)]
                verified[code]=(passed,failures)
            by_form={k:sum(verified[v][0]) for k,v in forms.items()}
            rows.append(dict(id=p['id'],status=status,cases=count,passed=by_form,
                canonical_changed=canon!=source,terser_changed=terser!=source,
                choices=len(choices),distinct_executions=len(verified),
                all_choices_passed=sum(all(verified[c][0][i] for c in choices) for i in range(count)),
                hashes={k:digest(v) for k,v in forms.items()},
                errors={k:dict(verified[v][1]) for k,v in forms.items() if verified[v][1]}))
    assert len(rows)==80 and sum(r['cases'] for r in rows)==8412
    def summary(k):
        return {'passed_cases':sum(r['passed'][k] for r in rows),
                'passed_programs':sum(r['passed'][k]==r['cases'] for r in rows)}
    totals={k:summary(k) for k in ('original','canonical','terser')}
    totals['every_palette_choice']={'passed_cases':sum(r['all_choices_passed'] for r in rows),
                 'passed_programs':sum(r['all_choices_passed']==r['cases'] for r in rows)}
    return dict(inputs='exposed matched80 original JavaScript; source bytes and all 8,412 historical cases',
        commit=cohort['pin_commit'],pin_verified=cohort['git_pin_verified'],
        native_harness_sha256=digest(js_harness().encode()),
        checks={str(p.relative_to(LIT)):digest(p.read_bytes()) for p in [LIT/'checks.py',LIT/'scale-v2/checks.py',
            LIT/'clusters-v1/checks.py',LIT/'b3-dict64-transfer-v1/cohort_loader.py',EXPERIMENT/'rewrites/variants.cjs']},
        node=subprocess.check_output(['node','--version'],text=True).strip(),python=platform.python_version(),
        programs=len(rows), cases=8412, totals=totals,changed_canonical=sum(r['canonical_changed'] for r in rows),
        changed_terser=sum(r['terser_changed'] for r in rows), total_distinct_executions=sum(r['distinct_executions'] for r in rows),
        total_distinct_case_executions=sum(r['cases']*r['distinct_executions'] for r in rows),
        statuses=dict(Counter(r['status'] for r in rows)),subprocess_wall_seconds=secs,rows=rows)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--out',type=Path,required=True); a=parser.parse_args()
    receipt=run()
    a.out.write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps(receipt['totals']))
    if any(row['passed_cases'] != 8412 or row['passed_programs'] != 80 for row in receipt['totals'].values()):
        raise SystemExit(1)
