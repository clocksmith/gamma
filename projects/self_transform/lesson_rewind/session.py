"""Exercise reversible demonstrations on one model without committing any trial answer."""
from hashlib import sha256
import struct

from protocol import Book, OPENING, QUESTIONS, append, probe, single
from common import check, clock, log, write


def digest(data):
    return sha256(data).hexdigest()


def fingerprint(text, ids, outputs):
    hidden, logits, gap = outputs
    return dict(text=digest(text.encode()), ids=digest(struct.pack('<'+'I'*len(ids), *ids)),
                hidden=digest(hidden), logits=digest(logits), gap=gap, tokens=len(ids))


def session(out, records, rows, encode, forward, answers=None):
    start = clock()
    live = answers is None
    book = Book(out/'private', records, 6 if live else 5)
    original = book.snapshot()
    prepared = clock()
    journal = out/'events.jsonl'
    turns = []
    n = 0
    history = OPENING
    saved = {}

    def run(kind, text, keep=False, **meta):
        nonlocal n, saved
        first = clock()
        ids = encode(text)
        call = clock()
        outputs = forward(ids)
        end = clock()
        state = fingerprint(text, ids, outputs)
        logged = clock()
        if keep:
            saved = dict(text=text, ids=ids, outputs=outputs, state=state)
        n += 1
        log(journal, dict(kind=kind, state=state, **meta, encode_ns=call-first, forward_ns=end-call,
                          hash_ns=logged-end, prompt_bytes=len(text.encode())))
        print(n, kind, len(ids), 'seconds', round((clock()-start)/1e9, 2), flush=True)
        return state

    def verify_chat():
        data = fingerprint(saved['text'], saved['ids'], saved['outputs'])
        check(data == saved['state'] and history == saved['text'], 'pending action changed conversation')
        return data

    def anchors(index):
        for k in range(len(QUESTIONS)):
            run('probe', probe(history, k), index=index, question=k)
            verify_chat()

    def skill(kind, row):
        t = clock()
        memory = book.read(row['id'][:3])
        prompt = single(row, memory)
        return run(kind, prompt, id=row['id'], lessons=[r['id'] for r in memory],
                   render_ns=clock()-t)

    def trial(position, subject, partner, baseline, untouched):
        name = subject['id'][:3]
        before = verify_chat()
        check(book.snapshot() == original, 'starting state')
        t = clock()
        new, payload = book.drop(name, position % 5)
        elapsed = clock()-t
        changed = book.snapshot()
        check(changed == {**original, name: new} and new != original[name], 'bad removal')
        during = verify_chat()
        skill('reduced', subject)
        check(skill('partner', partner) == untouched, 'other specialty changed')
        verify_chat()
        t = clock()
        book.replace(name, new, payload)
        restore = clock()-t
        check(book.snapshot() == original, 'restoration')
        check(skill('restored', subject) == baseline, 'restored prediction changed')
        after = verify_chat()
        log(journal, dict(kind='undo', id=subject['id'], dropped=position % 5,
            before=before, during=during, after=after, active=changed, restored=book.snapshot(),
            delete_ns=elapsed, restore_ns=restore, backup_bytes=len(payload)))

    run('chat', history, True, index=0)
    anchors(0)
    for i in range(0, 20, 2):
        pair = rows[i:i+2]
        if live:
            left, right = [skill('full', r) for r in pair]
            trial(i, pair[0], pair[1], left, right)
            trial(i+1, pair[1], pair[0], right, left)
            votes = ['Yes' if r['gap'] > 0 else 'No' for r in (left, right)]
        else:
            for r in pair:
                skill('reduced', r)
            votes = answers[i//2]
        turns.append(votes)
        history = append(history, pair, votes)
        run('chat', history, True, index=len(turns))
    active = verify_chat()
    clear_time = clock()
    book.clear()
    cleared = clock()
    try:
        skill('denied', rows[0])
    except ValueError as err:
        check(str(err) == 'not active', 'expected denial')
    else:
        raise ValueError('revoked job accepted')
    check(verify_chat() == active, 'revoke changed conversation')
    anchors(len(turns))
    write(out/'visible.json', turns)
    return dict(starting_files=original, calls=n, build_ns=prepared-start, clear_ns=cleared-clear_time,
                chat=active, visible_bytes=len(history.encode()), elapsed_ns=clock()-start,
                removed_all=not book.snapshot(), denied=True)
