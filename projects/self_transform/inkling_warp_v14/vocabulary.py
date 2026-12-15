"""Causal prompt comparisons on old development cases. No labels or keys in generated inputs."""
import contextlib
import json
from pathlib import Path
import sys
from time import perf_counter

import torch as t
from common import base, check, emit, runtime, sha
from integrity import digest
from live import Resident, attach, write, PROBES

WORKER = 'ff7b424a2898c7610954a0a2b058e14cc1c9c20122385dd510ddf07110c67536'
FITS = {
    'base': (None, PROBES),
    'lora_r4_2b': ('274e1a989814ea9f080547d69346e5f48635415990767d3381a0f9ba4491010e',
                   '638770bce4809b97ea8993153fd4bcc0d9b020aec6d1d6b0ab07fd8d7b28ea0a'),
    'lora_r32_fp32': ('3dd94318341ce6dc68cc162e1d94d2e2b49725a1087b1c1bd1c8096dc43c6098',
                      '32a2d48764267190475a0b06740f65a9ac9985417a6eea3836ac93465f5ddcec')
}
SITES = (7*4+1,13*4+1,15*4+2,23*4+2,14*4+3)


def conditions(folder, tok):
    data = (folder/'st13c-worker-inputs.json').read_bytes()
    check(sha(data)==WORKER, 'worker identity')
    doc = json.loads(data)
    calls = [r['answer'].split('|') for r in doc['fit'] if r['skill']=='massive_disjoint']
    names = sorted({a[0] for a in calls})
    slots = sorted({k.split('=')[0] for a in calls for k in a[1:]})
    rows = [r for r in doc['dev'] if r['skill']=='massive_disjoint']
    check((len(calls),len(rows),len(names),len(slots))==(64,32,16,19), 'counts')
    a = 'Allowed intent names: ' + ', '.join(names) + '.\n'
    b = 'Slot names seen in training: ' + ', '.join(slots) + '.\n'
    from run_policy import trie
    results = {}
    for label,extra in [('original',''),('intents',a),('slots',b),('both',a+b)]:
        group = []
        for row in rows:
            old = row['prompt']
            check(old.count('[CALL]')==1 and row['text'] in old, 'message')
            text = old.replace('[CALL]',extra+'[CALL]')
            ids = tok.encode(text).ids
            check(row['case'] not in text and len(ids)+48 <= 900, 'unexpected ID or length')
            group.append(ids)
        counts = [len(trie(group[j:j+8]).ids) for j in range(0,32,8)]
        check(max(counts)<=880, 'too many prefill nodes')
        emit(event='prompts', condition=label, nodes=counts,
             sha=sha(json.dumps(group,separators=(',',':')).encode()))
        results[label] = group
    return results


def load_delta(folder, name, weights):
    file = folder / 'out-dev' / (name+'-params.pt')
    check(sha(file.read_bytes())==FITS[name][0], 'wrong fit')
    params = t.load(file, map_location='cpu', weights_only=True)
    check(set(params)==set(range(5)), 'site IDs')
    result = []
    for j,w in enumerate(weights):
        B,A = params[j]
        if name=='lora_r4_2b':
            B,A = base.quant_i2_ste(B),base.quant_i2_ste(A)
        delta = B @ A
        check(delta.shape==w.shape and t.isfinite(delta).all(), 'invalid update')
        result.append(delta)
    return result


@contextlib.contextmanager
def subset(weights, original, delta, selected, root):
    check(digest(weights)==root, 'initial state')
    try:
        for j in selected:
            weights[j].add_(delta[j])
        yield
    finally:
        for w,base_w in zip(weights,original,strict=True):
            w.copy_(base_w)
        check(digest(weights)==root,'failed to restore')


def run_cases(session, conditions, folder, name):
    for label,group in conditions.items():
        start = perf_counter()
        outputs = []
        for j in range(0,32,8):
            batch = {str(i):group[i] for i in range(j,j+8)}
            raw, stats = session.serve.generate(batch, [], 48)
            for ident in batch:
                seq = list(map(int,raw[ident]))
                check(seq and (seq[-1]==200010 or len(seq)==48) and 200010 not in seq[:-1], 'termination')
                outputs.append(dict(ids=seq,text=session.tok.decode([i for i in seq if i!=200010])))
            emit(event='batch', arm=name, condition=label, start=j, nodes=stats['nodes'],
                 tokens=stats['emitted'], seconds=perf_counter()-start)
        path = folder / f'{name}-{label}.json'
        write(path,outputs)
        emit(event='result', arm=name, condition=label, count=len(outputs), sha=sha(path.read_bytes()),
             seconds=perf_counter()-start)


def main(source, out):
    runtime('st14_vocabulary', 'st13c-worker-inputs.json')
    tok = attach()
    prompts = conditions(source,tok)
    if '--check' in sys.argv:
        return
    session = Resident(tok)
    weights = [session.weights[i] for i in SITES]
    root = digest(weights)
    original = [w.clone() for w in weights]
    emit(event='sites', indices=SITES, sha=root, backup_bytes=sum(w.nbytes for w in original))
    for arm,(src,ref) in FITS.items():
        delta = load_delta(source,arm,weights) if src else []
        all_sites = list(range(len(delta)))
        with subset(weights, original, delta, all_sites, root):
            facts = session.facts()
            check(facts['sha']==ref, 'different active factual logits')
            emit(event='active', arm=arm, fit=src, **facts)
            run_cases(session,prompts,out,arm)
        session.verify(arm)
        if arm=='lora_r32_fp32':
            for j in all_sites:
                for kind,subset_ids in [('only',[j]),('omit',[k for k in all_sites if k!=j])]:
                    with subset(weights, original, delta, subset_ids, root):
                        emit(event='attribution', mode=kind, site=j, active=subset_ids, **session.facts())
    session.verify('vocabulary',full=True)
    check(digest(weights)==root, 'closing state')
    emit(event='complete', original=root)


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve(),Path(sys.argv[2]).resolve())
