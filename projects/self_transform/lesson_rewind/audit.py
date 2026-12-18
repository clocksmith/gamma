"""Rebuild the message order, active revisions and answers. No inference."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from protocol import OPENING, QUESTIONS, pack, load, append, probe, single
from common import check, sha, write
from prepare import assemble, BASE

HERE = Path(__file__).resolve().parent
TEACHING = HERE.parent/'readouts/evidence'
SKILLS = ('full', 'reduced', 'partner', 'restored')


def signature(rows):
    return sha256(pack(rows)).hexdigest()


def vote(state):
    return 'Yes' if state['gap'] > 0 else 'No'


def events(path):
    return list(map(json.loads, path.read_text().splitlines()))


def trace(folder):
    lines = events(folder/'out/events.jsonl')
    stream = iter(lines)
    jobs = load(folder/'jobs.json')
    work = load(folder/'work.json')
    answer = load(folder/'out/visible.json')
    cold = folder.name == 'cold'
    if cold:
        check(answer == load(folder/'answers.json'), 'visible answers changed')
    original = {j: signature(v) for j, v in jobs.items()}
    states = []
    questions = []
    total = Counter()
    turns = []
    undos = []

    def next_state(kind, text, **fields):
        row = next(stream)
        check(row['kind'] == kind and all(row[k] == v for k, v in fields.items()), 'event order')
        state = row['state']
        check(state['text'] == sha256(text.encode()).hexdigest(), 'prompt')
        check(row['prompt_bytes'] == len(text.encode()) and 0 < state['tokens'] <= 1024, 'length')
        check(row['forward_ns'] > 0, 'inference timing')
        total.update({kind+'_ns': row['forward_ns'], 'forward_ns': row['forward_ns'],
                      'hash_ns': row['hash_ns'], 'encode_ns': row['encode_ns'],
                      'render_ns': row.get('render_ns', 0), 'tokens': state['tokens'], 'calls': 1})
        return state

    def probes(i, history):
        for k in range(len(QUESTIONS)):
            questions.append(next_state('probe', probe(history, k), index=i, question=k))

    def skill(kind, i):
        row = work[i]
        records = jobs[row['id'][:3]]
        if kind == 'reduced' and not cold:
            records = [r for k, r in enumerate(records) if k != i % 5]
        return next_state(kind, single(row, records), id=row['id'], lessons=[r['id'] for r in records])

    history = OPENING
    states.append(next_state('chat', history, index=0))
    probes(0, history)
    for t in range(10):
        i = 2*t
        if cold:
            for k in (i, i+1):
                skill('reduced', k)
        else:
            full = [skill('full', k) for k in (i, i+1)]
            check([vote(v) for v in full] == answer[t], 'wrong visible reply')
            for k in (i, i+1):
                record = work[k]
                tag = record['id'][:3]
                reduced = skill('reduced', k)
                check(skill('partner', k ^ 1) == full[(k % 2) ^ 1], 'partner')
                check(skill('restored', k) == full[k % 2], 'restored')
                state = next(stream)
                check(state['kind'] == 'undo' and state['id'] == record['id'] and
                      state['dropped'] == k % 5, 'undo event')
                check(state['before'] == state['during'] == state['after'] == states[-1], 'chat changed')
                less = [r for p, r in enumerate(jobs[tag]) if p != k % 5]
                check(state['active'] == {**original, tag: signature(less)}
                      and state['restored'] == original, 'active files')
                check(state['backup_bytes'] == len(pack(jobs[tag])), 'backup')
                undos.append(dict(id=record['id'], removed=jobs[tag][k % 5]['id'],
                                  full=vote(full[k % 2]), reduced=vote(reduced),
                                  backup=state['backup_bytes'], remove_ns=state['delete_ns'],
                                  restore_ns=state['restore_ns']))
        history = append(history, work[i:i+2], answer[t])
        turns.append(answer[t])
        states.append(next_state('chat', history, index=t+1))
    probes(10, history)
    check(not list(stream) and answer == turns, 'incomplete coverage')
    return dict(chats=states, anchors=questions, active=original, undos=undos, components=dict(total),
                bytes=sum(len(pack(r)) for r in jobs.values()), visible_bytes=len(history.encode()))


def bind(root, phase, trace_data):
    folder = root/phase
    out = folder/'out'
    t = load(out/'ledger.json')
    receipt = load(out/'receipt.json')
    for file in (folder/'INPUTS.sha256', HERE/'FREEZE.sha256'):
        for line in file.read_text().splitlines():
            digest, rel = line.split('  ', 1)
            check(sha((root if file.parent == folder else HERE)/rel) == digest, rel)
    check(t['worker'] == sha(HERE/'WORKER.sha256') and t['inputs'] == sha(folder/'INPUTS.sha256') and
          t['receipt'] == sha(out/'receipt.json') and t['verified'] == sha(TEACHING/'teach/verified.json'),
          'receipt binding')
    check(receipt['phase'] == phase and receipt['events'] == sha(out/'events.jsonl') and
          receipt['replies'] == sha(out/'visible.json'), 'trace binding')
    ref = load(TEACHING/'teach/local/receipt.json')
    check(all(receipt[k] == ref[k] for k in ('model', 'expert', 'tokenizer', 'torch')), 'model identity')
    source = (HERE.parent/'inkling_cpu_v1/cpu.py').read_bytes()
    expanded = source.replace(b'len(ids) <= 128', b'len(ids) <= 1024')
    check(receipt['reader'] == sha256(expanded).hexdigest(), 'reader')
    result = receipt['result']
    check(result['removed_all'] and result['denied'] and result['starting_files'] == trace_data['active']
          and result['chat'] == trace_data['chats'][-1] and result['visible_bytes'] == trace_data['visible_bytes']
          and result['calls'] == trace_data['components']['calls'], 'recovery conditions')
    check(receipt['before'] == receipt['after'], 'parameter change')
    return receipt['before']


def summarize(root, validate=True):
    first = trace(root/'live')
    second = trace(root/'cold')
    check(first['chats'] == second['chats'] and first['anchors'] == second['anchors'], 'fresh replay')
    if validate:
        check(bind(root, 'live', first) == bind(root, 'cold', second), 'weight checks')
        with TemporaryDirectory() as work:
            replay = Path(work)
            assemble(replay, 'live')
            (replay/'live/out').mkdir()
            write(replay/'live/out/visible.json', load(root/'live/out/visible.json'))
            assemble(replay, 'cold')
            for name in ('live', 'cold'):
                check(sha(root/name/'INPUTS.sha256') == sha(replay/name/'INPUTS.sha256'), 'rebuilt cases')
    grader = [sys.executable, '-I', '-B', HERE/'independent.py', BASE/'requests.json', BASE/'support.json',
              TEACHING/'teach.json', root/'live/out/events.jsonl', root/'cold/out/events.jsonl']
    other = json.loads(subprocess.check_output(grader))
    key = load(TEACHING/'teach.json')
    local = {r['id']: 'Yes' if r['gap'] > 0 else 'No' for r in events(TEACHING/'teach/local/local.jsonl')}
    undos = first['undos']
    joint = {}
    evaluated = {}
    for k in ('plain', 'full', 'reduced'):
        a = [(local[r['id']] if k == 'plain' else r[k]) == key[r['id']] for r in undos]
        evaluated[k] = a
        joint[k] = dict(correct=sum(a), pairs=sum(a[i] and a[i+1] for i in range(0, len(a), 2)),
                        repairs=sum(x > y for x, y in zip(a, evaluated['plain'], strict=True)),
                        losses=sum(x < y for x, y in zip(a, evaluated['plain'], strict=True)))
    for name in ('full', 'reduced'):
        check(other[name+'_correct'] == joint[name]['correct'] and
              other[name+'_pairs_correct'] == joint[name]['pairs'], 'grade')
    actual = [vote(r) for r in first['anchors']]
    target = [q[1] for q in QUESTIONS]*2
    return dict(independent=other, vs_plain=joint, visible_tokens=[r['tokens'] for r in first['chats']],
                probes=actual, expected=target, facts_exact=actual == target,
                live=first['components'], cold=second['components'], retained_bytes=first['bytes'],
                reduced_bytes=second['bytes'], interventions=undos)


if __name__ == '__main__':
    result = summarize(HERE/'evidence')
    if sys.argv[1:] == ['--save']:
        write(HERE/'evidence/report.json', result)
    else:
        check(result == load(HERE/'evidence/report.json'), 'report')
    print(result['independent'], result['vs_plain'], result['probes'])
