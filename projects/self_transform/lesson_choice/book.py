"""Rebuild contexts from real files. Remove, restore, and verify unrelated lesson files."""
from hashlib import sha256
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from context import get, message
from lessons import decode, nearest, options, serialize
from common import check, clock, sha, write


def path_for(path, job, name, support, choices):
    if name in ('nearest', 'all'):
        keep = [r['id'] for r in support]
    elif name in choices:
        keep = [choices[name]]
    else:
        keep = [options(support)[0][name]]
    file = path/(job+'.json')
    check(not file.exists(), 'job exists')
    with file.open('xb') as f:
        f.write(serialize(support, keep))
    return file


def remove(file, expected):
    check(sha(file) == expected, 'changed file')
    file.unlink()


def restore(file, payload, expected):
    check(sha256(payload).hexdigest() == expected and not file.exists(), 'wrong revision')
    with file.open('xb') as f:
        f.write(payload)
    check(sha(file) == expected, 'restore mismatch')


def exercise(path, name, support, choices, future, references):
    start = clock()
    path.mkdir()
    files = {j: path_for(path, j, name, rows, choices[j]) for j, rows in support.items()}
    saved = clock()
    pins = {j: sha(f) for j, f in files.items()}
    sizes = {j: f.stat().st_size for j, f in files.items()}
    ready = clock()
    reads, retrieve, render = [], [], []
    for row in future:
        job = row['id'][:3]
        t = clock()
        payload = files[job].read_bytes()
        check(sha256(payload).hexdigest() == pins[job], 'stale job')
        memory = decode(payload, job)
        loaded = clock()
        if name == 'nearest':
            wanted = nearest(memory, row['item'])
            memory = [r for r in memory if r['id'] == wanted]
        matched = clock()
        digest = sha256(message(row, memory).encode()).hexdigest()
        done = clock()
        key = row['id'], tuple(r['id'] for r in memory)
        check(digest == references[key], 'context drift')
        reads.append(loaded-t)
        retrieve.append(matched-loaded)
        render.append(done-matched)
    served = clock()
    backup_bytes = remove_ns = restore_ns = 0
    for job, target in files.items():
        snapshot = target.read_bytes()
        backup_bytes = max(backup_bytes, len(snapshot))
        t = clock()
        remove(target, pins[job])
        remove_ns += clock()-t
        check(not target.exists(), 'delete failed')
        check(all(sha(file) == pins[j] for j, file in files.items() if j != job), 'unrelated change')
        t = clock()
        restore(target, snapshot, pins[job])
        restore_ns += clock()-t
        check(all(sha(file) == pins[j] for j, file in files.items()), 'restore changed file')
        del snapshot
    return dict(sizes=sizes, retained_bytes=sum(sizes.values()), checksums=pins,
                max_backup_bytes=backup_bytes, write_ns=saved-start, verify_ns=ready-saved,
                service_ns=served-ready, lookup_ns=sum(reads), nearest_ns=sum(retrieve),
                render_and_check_ns=sum(render), requests=len(future),
                removals=len(files), restorations=len(files), remove_ns=remove_ns, restore_ns=restore_ns,
                audit_ns=clock()-served)


def run(folder):
    support = get(folder/'support.json')
    choices = get(folder/'policy.json')
    future = get(folder/'requests.json')
    import json
    probes = map(json.loads, (folder/'out/probes.jsonl').read_text().splitlines())
    refs = {(r['id'], tuple(r['lessons'])): r['prompt_sha'] for r in probes}
    methods = ['correction', 'confirmation', 'last', 'A', 'B', 'AB']
    if folder.name == 'evaluation':
        methods += ['nearest', 'all']
    with TemporaryDirectory() as temp:
        return {m: exercise(Path(temp)/m, m, support, choices, future, refs) for m in methods}


if __name__ == '__main__':
    path = Path(sys.argv[1])
    results = run(path)
    write(path/'files.json', results)
    for method, data in results.items():
        print(method, data['retained_bytes'], 'bytes', data['requests'], 'contexts', data['removals'], 'deletions')
