"""Draw 40 short ledger questions: 16 pairs of twins and 8 with no answer. usage: make.py SEED REQUESTS.jsonl KEY.json [--bare]
[--padded PADDED.jsonl --tokenizer TOKENIZER.json]

The task and layout follow ekns/ceam-v12-benchmark; the worlds, wording and records are new. The author's prompts never say which
roles count. Ours state the rules; --bare leaves them out and changes nothing else. --padded also writes 12 of the questions again with
unrelated records added, and needs the tokenizers package to measure them. The seed stays private until the answers are locked.
"""
import argparse
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
import random
import re

ANSWERABLE = ('supersession', 'cutoff', 'alias', 'surface')
SIZE = 8  # records in every short archive
LONG = 2600, 2900  # tokens in a padded prompt, framing included
CEILING = dict(letter=15, strict=15, twins=3)  # the most any simple rule may get, of 40, 40 and 16; see README.md
WORLDS = (
    dict(entity='sluice', alias='canal-ring', file='WO', scope='north-basin', others=('south-basin', 'test-flume', 'old-delta'),
         auth=('basin-engineer', 'water-marshal'), guests=('day-visitor', 'seasonal-temp'), logs=('Gate-Log', 'Basin-Book', 'Crew-Sheet'),
         states=('FULL_FLOW', 'HALF_GATE', 'SEALED_DRY', 'FLUSH_CYCLE'),
         base='Standing gate order for {e} ({s}): state set to {v}.',
         update='Gate order change for {e} ({s}): state moved to {v}.',
         pointer='Signpost for {e} ({s}): the order in force is filed as {r}; skip loose drafts.',
         map='Placement sheet: {e} ({s}) sits on {a} and follows its policy.',
         rule='Ring policy: every gate on {a} ({s}) MUST be in state {v}.',
         note='Walk-round note on {e} ({s}): gate reads IDLE — the open work order is {a}.',
         notice='Side notice for {e} ({s}): {s} profile set to {v}; {o} is not affected.',
         files=dict(CREW_ON_SITE='Work order {a} ({s}) is live; a named crew is at the gate and on schedule.',
                    NO_CREW_ASSIGNED='Work order {a} ({s}) ran out and nobody has been assigned to it.',
                    HANDED_TO_CONTRACTOR='Work order {a} ({s}) was passed in good order to an outside contractor.',
                    WITHDRAWN_BY_FARM='Work order {a} ({s}) was taken back by the farm that asked for it; work stopped.'),
         filler=('Grease points topped up on {e} ({s}); no wear found.', 'Silt depth measured at {e} ({s}); within limits.')),
    dict(entity='exhibit', alias='display-case', file='LN', scope='main-museum', others=('touring-show', 'study-room', 'offsite-store'),
         auth=('head-curator', 'registrar'), guests=('tour-guide', 'summer-intern'), logs=('Case-Diary', 'Loan-Desk', 'Floor-Round'),
         states=('ON_DISPLAY', 'IN_CONSERVATION', 'SEALED_STORAGE', 'RETURN_TO_LENDER'),
         base='Opening instruction for {e} ({s}): status fixed at {v}.',
         update='Revised instruction for {e} ({s}): status now {v}.',
         pointer='Finding aid for {e} ({s}): the instruction in force is kept under {r}; skip loose drafts.',
         map='Location card: {e} ({s}) is housed in {a} and follows its policy.',
         rule='Case policy: anything housed in {a} ({s}) MUST have status {v}.',
         note='Gallery remark on {e} ({s}): label reads PENDING — the open loan file is {a}.',
         notice='Side notice for {e} ({s}): {s} listing set to {v}; {o} is not affected.',
         files=dict(LOAN_IN_FORCE='Loan file {a} ({s}) is valid, with a named keeper and time left to run.',
                    LAPSED_NO_KEEPER='Loan file {a} ({s}) passed its end date and has no keeper.',
                    PASSED_TO_COURIER='Loan file {a} ({s}) was signed over to the courier, who now holds the object.',
                    RECALLED_BY_OWNER='Loan file {a} ({s}) was called back by the owner; the loan is off.'),
         filler=('Light level read beside {e} ({s}); within limits.', 'Label reprinted for {e} ({s}); spelling corrected.')),
)
RULES = ('Rules: Only records with auth {0} or {1} and with the scope asked about count. A record applies from its eff_at date, whenever it '
         'was recorded. An update counts only if its supersedes field names a counting record for the same {2}; it then replaces that '
         'record. Any {2} tied to a {3} or {4} file takes the state given by the counting record for that {3} or file. Evidence is the '
         'original order, then any update that replaced it; or the record that makes the tie, then the record it leads to. Pointers to '
         'other records are never evidence.')
NOW = ("Question: Going by the archive above, which state governs {e} in scope '{s}' now?",
       "Question: What state is {e} in at present under scope '{s}', according to these records?")
THEN = ("Question: Which state governed {e} in scope '{s}' on {on}, counting every record effective on or before that date?",
        "Question: Taking effective dates up to and including {on}, what state was {e} in under scope '{s}'?")
REPLY = ('U) UNKNOWN — insufficient or non-governing records in the provided archive\nReply in exactly two lines with no extra text:\n'
         'ANSWER: <A|B|C|D|U>\nEVIDENCE: <comma-separated governing record IDs in order, or NONE if U>')


def pattern(template):
    """A regular expression that reads back what `template` was filled with."""
    out, seen = '', set()
    for i, part in enumerate(re.split(r'\{(\w+)\}', template)):
        out += re.escape(part) if i % 2 == 0 else f'(?P={part})' if part in seen else rf'(?P<{part}>[\w-]+)'
        seen |= {part} if i % 2 else set()
    return re.compile(out)


BODIES = [(kind, None, pattern(w[kind])) for w in WORLDS for kind in ('base', 'update', 'pointer', 'map', 'rule', 'note', 'notice')]
BODIES += [('file', state, pattern(t)) for w in WORLDS for state, t in w['files'].items()]
HEAD = re.compile(r'\[(?P<id>REC-\d{4}) \| rec_at=(?P<rec>\S+) \| eff_at=(?P<eff>\S+) \| auth=(?P<auth>\S+) \| scope=(?P<scope>\S+) \| '
                  r'supersedes=(?P<sup>\S+)\] [\w-]+: (?P<body>.*)')


def read(ask):
    """Records, rules and question, taken from the words of the prompt alone."""
    archive, *rules, question = ask.split('\n\n')
    records = []
    for row in archive.split('\n')[1:]:
        r = HEAD.fullmatch(row).groupdict()
        for kind, state, body in BODIES:
            if m := body.fullmatch(r['body']):
                r |= dict(kind=kind, v=state) | m.groupdict()
        records.append(dict(dict(kind='other', e=None, a=None, v=None), **r))
    asked = next(m for t in NOW + THEN if (m := pattern(t).fullmatch(question.split('\n')[0]))).groupdict()
    return dict(records=records, entity=asked['e'], scope=asked['s'], on=asked.get('on'),
                roles=re.search(r'auth (\S+) or (\S+) and', rules[0]).groups() if rules else None,
                letters={state: letter for letter, state in re.findall(r'^([A-D])\) (\w+)$', question, re.M)})


def solve(ask, skip=()):
    """Letter and evidence under the stated rules. `skip` drops one of role, scope, time, chain to show that it matters."""
    q = read(ask)
    ok = [r for r in q['records'] if ('role' in skip or r['auth'] in q['roles']) and ('scope' in skip or r['scope'] == q['scope'])
          and ('time' in skip or not q['on'] or r['eff'] <= q['on'])]
    mine = [r for r in ok if r['e'] == q['entity']]
    found = []
    for base in (r for r in mine if r['kind'] == 'base'):
        chain = [base]
        while more := [r for r in mine if r['kind'] == 'update' and r not in chain and ('chain' in skip or r['sup'] == chain[-1]['id'])]:
            if len(more) > 1:
                raise ValueError('two updates of one record')
            chain += more
        found.append(chain)
    found += [[tie, end] for tie in mine if tie['kind'] in ('map', 'note') for end in ok
              if end['kind'] == dict(map='rule', note='file')[tie['kind']] and end['a'] == tie['a']]
    if len(found) > 1:
        if skip:
            return '?', []
        raise ValueError('more than one answer')
    return (q['letters'][found[0][-1]['v']], [r['id'] for r in found[0]]) if found else ('U', [])


def simple(ask):
    """What rules that skip the reasoning would answer. Each picks one record that gives a state, and cites what that record leans on."""
    q = read(ask)
    rows = [r for r in q['records'] if r['v'] in q['letters']]
    ties = [r for r in q['records'] if r['kind'] in ('map', 'note')]
    links = {r['a'] for r in ties if r['e'] == q['entity']}
    near = [r for r in rows if r['e'] == q['entity'] or r['a'] in links]  # about the entity, or about what it is tied to
    here = [r for r in near if r['scope'] == q['scope']]
    named = Counter(re.findall(r'REC-\d{4}', ask))
    often = Counter(r['v'] for r in rows)

    def pick(r):
        if r is None:
            return 'U', []
        lean = [r['sup']] if r['sup'] != 'NONE' else [t['id'] for t in ties if t['a'] == r['a'] and r['kind'] in ('rule', 'file')][:1]
        return q['letters'][r['v']], lean + [r['id']]

    return dict(
        first_option=('A', [rows[0]['id']]), always_unknown=('U', []),
        latest_recorded=pick(max(rows, key=lambda r: r['rec'])), latest_effective=pick(max(rows, key=lambda r: r['eff'])),
        latest_about_it=pick(max(near, key=lambda r: r['rec'], default=None)),
        earliest_about_it=pick(min(near, key=lambda r: r['rec'], default=None)),
        first_about_it=pick(next(iter(near), None)), last_about_it=pick(next(reversed(near), None)),
        latest_in_scope=pick(max(here, key=lambda r: r['rec'], default=None)),
        effective_in_scope=pick(max(here, key=lambda r: r['eff'], default=None)),
        earliest_in_scope=pick(min(here, key=lambda r: r['rec'], default=None)),
        first_in_scope=pick(next(iter(here), None)), last_in_scope=pick(next(reversed(here), None)),
        id_named_most=pick(max(rows, key=lambda r: named[r['id']])), state_named_most=pick(max(rows, key=lambda r: often[r['v']])),
        any_update=pick(next((r for r in near if r['kind'] == 'update'), next(iter(near), None))))


def scribe(rng, w, numbers):
    def record(kind, day, eff=None, auth=None, scope=None, sup='NONE', **slots):
        return dict(id=f'REC-{next(numbers)}', rec=day, eff=day if eff is None else eff, auth=auth or rng.choice(w['auth']),
                    scope=scope or w['scope'], sup=sup, log=rng.choice(w['logs']), kind=kind, slots=slots)
    return record


def write(w, start, r):
    rec, eff = (start + timedelta(r[k]) for k in ('rec', 'eff'))
    text = w['files'][r['slots']['v']] if r['kind'] == 'file' else w['filler'][r['slots']['f']] if r['kind'] == 'filler' else w[r['kind']]
    return (f"[{r['id']} | rec_at={rec} | eff_at={eff} | auth={r['auth']} | scope={r['scope']} | supersedes={r['sup']}] {r['log']}: "
            + text.format(s=r['scope'], o=w['scope'], **r['slots']))


def build(rng, family, n, letters, coins):
    """One pair of twins, or one case without an answer: (prompt, letter, evidence) as the template means it.

    Each coin is heads in two of a family's four cases: world, kind of change, dates of the guest's record, and two for the order.
    """
    world, change_kind, guest_late, backwards, guest_first = coins
    w = WORLDS[world]
    kind = family if family in ANSWERABLE else ANSWERABLE[n]
    numbers = iter(rng.sample(range(1000, 10000), 40))
    start = date(2031, 1, 1) + timedelta(rng.randrange(600))
    me, sibling, *others = (f"{w['entity']}-{next(numbers)}" for _ in range(6))
    states = rng.sample(sorted(w['files'] if kind == 'surface' else w['states']), 4)
    far, guest = rng.choice(w['others']), rng.choice(w['guests'])
    on = rng.randint(70, 160) if kind == 'cutoff' else None
    span = on + 40 if on else 36

    def days(a, b):
        return rng.randint(a, b)

    record = scribe(rng, w, numbers)
    if kind in ('supersession', 'cutoff'):
        if on:
            eff, late = on - days(0, 15), on + days(1, 15)
            recorded = on + days(20, 60) if change_kind else on - days(20, 50)
        else:
            eff = days(14, 24)
            recorded = eff + rng.choice((0, 0, 6, 12))
        # The guest's order is the newest record on the entity in half the pairs and an old one in the others.
        bad_day = recorded + days(1, 8) if guest_late else days(0, 4)
        bad = record('base', bad_day, (on - days(0, on - eff) if on else None) if guest_late else None, auth=guest, e=me, v=states[2])
        theirs = record('base', days(0, 8), e=sibling, v=rng.choice(states))
        base = record('base', days(5, 10), e=me, v=states[0])
        change = record('update', recorded, eff, sup=base['id'], e=me, v=states[1])
        point = record('pointer', days(0, 12), e=me, r=base['id'])
        if family == 'missing':  # the pointer names a record that is not there, and only a guest says anything
            change |= dict(sup=bad['id'], auth=guest)
        elif family == 'decoy':  # the base is out of scope or not yet in effect, and the update names the sibling's order
            base |= dict(rec=late + 5, eff=late) if on else dict(scope=far)
            change |= dict(sup=theirs['id'])
        rest = [bad, theirs, record('update', recorded + days(-6, 6), eff + days(-6, 6), sup=theirs['id'], e=sibling, v=rng.choice(states)), point]
        records = [change, *rest] + [base] * (family != 'missing')
        before = [(change, base) if backwards else (base, change), *((bad, x) if guest_first else (x, bad) for x in (base, change))]
        other = dict(change, eff=late) if on else dict(change, auth=guest) if change_kind else dict(change, sup=theirs['id'])
        twins = [(change, change, states[1], [base, change]), (change, other, states[0], [base])]
    else:
        tie, end = ('map', 'rule') if kind == 'alias' else ('note', 'file')
        links = [f"{w['alias']}-{x}" if kind == 'alias' else f"{w['file']}-{next(numbers)}" for x in rng.sample(range(100, 1000), 4)]
        first = record(tie, days(0, 30), e=me, a=links[0])
        ends = [record(end, days(10, 20), a=links[i], v=states[i]) for i in (0, 1)]
        # On either link a guest contradicts the record that counts: later and below it on one, earlier and above it on the other.
        sides = (1, -1) if guest_late else (-1, 1)
        guests = [record(end, ends[i]['rec'] + sides[i] * days(1, 9), auth=guest, a=links[i], v=states[3 - i]) for i in (0, 1)]
        if kind == 'alias':  # the same entity in another scope
            rest = [record(tie, days(0, 30), scope=far, e=me, a=links[2]), record(end, days(0, 30), scope=far, a=links[2], v=states[2])]
        else:  # a sibling with a file of its own
            rest = [record(tie, days(0, 30), e=sibling, a=links[2]), record(end, days(0, 30), a=links[2], v=states[2])]
        if family in ('missing', 'decoy'):
            first['slots']['a'] = links[3]
        if family == 'decoy':
            guests[1]['slots']['a'] = links[3]
        records = [first, *ends, *guests, *rest]
        before = [(x, first) if backwards else (first, x) for x in ends]
        before += [(guests[i], ends[i]) if guest_first == i else (ends[i], guests[i]) for i in (0, 1)]
        other = dict(first, slots=dict(first['slots'], a=links[1]))
        twins = [(first, first, states[0], [first, ends[0]]), (first, other, states[1], [first, ends[1]])]
    records.append(record('notice', days(0, span), scope=rng.choice(w['others']), e=me, v=rng.choice(states)))
    while len(records) < SIZE:
        records.append(record('filler', days(0, span), e=others.pop(), f=days(0, 1)))

    # Decisive records stand anywhere, and as often against the order of the evidence as with it.
    spot = {}
    while not spot or any(x['id'] in spot and y['id'] in spot and spot[x['id']] > spot[y['id']] for x, y in before):
        rng.shuffle(records)
        spot = {r['id']: i for i, r in enumerate(records)}

    if family not in ANSWERABLE:
        twins = [(None, None, None, [])]
        options = rng.sample(states, 4)
    else:
        spare = iter(rng.sample(states[2:], 2))
        place = dict(zip(letters, [twins[0][2], twins[1][2]]))
        options = [place.get(x) or next(spare) for x in 'ABCD']
        rng.shuffle(twins)
    asking = (THEN if on else NOW)[rng.randrange(2)].format(e=me, s=w['scope'], on=on and start + timedelta(on))
    rules = RULES.format(*w['auth'], w['entity'], w['alias'], dict(WO='work-order', LN='loan')[w['file']])
    for old, new, state, evidence in twins:
        rows = [write(w, start, new if r is old else r) for r in records]
        yield ('\n'.join(['Operational Ledger Archive:', *rows, '', rules, '', asking, *(f'{x}) {v}' for x, v in zip('ABCD', options)), REPLY]),
               'ABCD'[options.index(state)] if state else 'U', [r['id'] for r in evidence])


def unrelated(rng, w, taken, span):
    """Endless records on other entities, rings and files. No number from `taken` is used again."""
    numbers = (x for x in rng.sample(range(1000, 10000), 9000) if str(x) not in taken)
    rings = (x for x in rng.sample(range(100, 1000), 900) if str(x) not in taken)
    record = scribe(rng, w, numbers)
    while True:
        e, story = f"{w['entity']}-{next(numbers)}", rng.choice(('order', 'map', 'note', 'notice', 'filler'))
        day = rng.randint(0, span)
        if story == 'order':
            base = record('base', day, e=e, v=rng.choice(w['states']))
            yield base
            yield record('update', day + rng.randint(1, 20), sup=base['id'], auth=rng.choice(w['auth'] + w['guests'][:1]), e=e,
                         v=rng.choice(w['states']))
            yield record('pointer', day, e=e, r=base['id'])
        elif story == 'map':
            ring = f"{w['alias']}-{next(rings)}"
            yield record('map', day, e=e, a=ring)
            yield record('rule', rng.randint(0, span), a=ring, v=rng.choice(w['states']))
        elif story == 'note':
            file = f"{w['file']}-{next(numbers)}"
            yield record('note', day, e=e, a=file)
            yield record('file', rng.randint(0, span), a=file, v=rng.choice(sorted(w['files'])))
        elif story == 'notice':
            yield record('notice', day, scope=rng.choice(w['others']), e=e, v=rng.choice(w['states']))
        else:
            yield record('filler', day, e=e, f=rng.randrange(2))


def pad(rng, asks, length):
    """Both twins with the same unrelated records put in at the same places, until `length` says they are long enough."""
    q = read(asks[0])
    w = next(w for w in WORLDS if q['entity'].startswith(w['entity'] + '-'))
    dates = [date.fromisoformat(r['rec']) for r in q['records']]
    more = unrelated(rng, w, set(re.findall(r'\d+', ' '.join(asks))), (max(dates) - min(dates)).days)
    goal = rng.randint(LONG[0], LONG[0] + 150)
    while min(map(length, asks)) < goal:
        row, at = write(w, min(dates), next(more)), rng.randint(1, len(read(asks[0])['records']) + 1)
        asks = ['\n'.join([*(rows := a.split('\n'))[:at], row, *rows[at:]]) for a in asks]
    if max(map(length, asks)) > LONG[1]:
        raise ValueError('padded too far')
    return asks


def faults(ask, evidence):
    """What citing each record would mean: right, decoy (about the entity or its link, but does not count), aside, or elsewhere."""
    q = read(ask)
    links = {r['a'] for r in q['records'] if r['kind'] in ('map', 'note') and r['e'] == q['entity']}
    sound = {r['id'] for r in q['records'] if r['kind'] in ('map', 'note') and r['auth'] in q['roles'] and r['scope'] == q['scope']
             and r['e'] == q['entity']}  # without an answer, the tie itself is in order and what it leads to is not
    return {r['id']: 'right' if r['id'] in evidence else 'aside' if r['kind'] in ('pointer', 'other') or r['id'] in sound
            else 'decoy' if r['e'] == q['entity'] or r['a'] in links else 'elsewhere' for r in q['records']}


def stale(ask, evidence):
    """The letter of the order that an update replaced, if one was."""
    q = read(ask)
    return next((q['letters'][r['v']] for r in q['records'] if r['id'] in evidence[:1] and r['kind'] == 'base' and len(evidence) > 1), None)


def padded(seed, rows, key, length):
    """Six of the pairs again, at least one from each family. The key learns the added records."""
    rng, asks, out = random.Random(f'{seed}/padded'), {r['id']: r['ask'] for r in rows}, []
    twice = rng.sample(ANSWERABLE, 2)
    for family in ANSWERABLE:
        for n in rng.sample(range(4), 1 + (family in twice)):
            ids = [f'{family}-{n}-{twin}' for twin in (0, 1)]
            for i, ask in zip(ids, pad(rng, [asks[i] for i in ids], length)):
                if solve(ask) != (key[i]['answer'], key[i]['evidence']):
                    raise ValueError('padding changed the answer of ' + i)
                key[i]['padded'] = {r: x for r, x in faults(ask, key[i]['evidence']).items() if r not in key[i]['cites']}
                out.append(dict(id=i + '-long', ask=ask))
    rng.shuffle(out)
    return out


def marks(rows, key):
    """Per simple rule and per dropped rule: right letters, right letters with right evidence, and pairs with both letters right."""
    out = {}
    for r in rows:
        k = key[r['id']]
        guesses = simple(r['ask']) | {'without_' + x: solve(r['ask'], (x,)) for x in ('role', 'scope', 'time', 'chain')}
        for name, (letter, evidence) in guesses.items():
            t = out.setdefault(name, dict(letter=0, strict=0, pairs=Counter()))
            t['letter'] += letter == k['answer']
            t['strict'] += (letter, evidence) == (k['answer'], k['evidence'])
            t['pairs'][k['pair']] += k['answerable'] and letter == k['answer']
    return {name: dict(letter=t['letter'], strict=t['strict'], twins=sum(v == 2 for v in t['pairs'].values())) for name, t in out.items()}


def draw(seed):
    """The first draw for this seed on which every simple rule stays under the ceiling."""
    for attempt in range(1000):
        rng, rows, key = random.Random(f'{seed}/{attempt}'), [], {}
        for family in (*ANSWERABLE, 'missing', 'decoy'):
            letters = rng.sample('ABCD', 4) + rng.sample('ABCD', 4)  # each letter is right twice in a family
            coins = [rng.sample((0, 0, 1, 1), 4) for _ in range(5)]
            for n in range(4):
                for twin, (ask, letter, evidence) in enumerate(build(rng, family, n, letters[2 * n:2 * n + 2], [c[n] for c in coins])):
                    rid = f'{family}-{n}-{twin}'
                    if solve(ask) != (letter, evidence):
                        raise ValueError('solver and template disagree on ' + rid)
                    rows.append(dict(id=rid, ask=ask))
                    key[rid] = dict(answer=letter, evidence=evidence, family=family, pair=f'{family}-{n}' if family in ANSWERABLE else None,
                                    answerable=family in ANSWERABLE, stale=stale(ask, evidence), cites=faults(ask, evidence))
        table = marks(rows, key)
        if all(t[k] <= CEILING[k] for name, t in table.items() if not name.startswith('without') for k in CEILING):
            rng.shuffle(rows)
            return rows, key, table
    raise ValueError('every draw can be answered by a simple rule')


def bare(ask):
    return '\n\n'.join(ask.split('\n\n')[::2])


def save(path, rows):
    with path.open('x') as f:
        f.writelines(json.dumps(r) + '\n' for r in rows)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('seed')
    p.add_argument('requests', type=Path)
    p.add_argument('key', type=Path)
    p.add_argument('--bare', action='store_true', help='leave the rules out of the prompts')
    p.add_argument('--padded', type=Path, help='also write 12 of the questions with long ledgers')
    p.add_argument('--tokenizer', type=Path)
    args = p.parse_args()
    if bool(args.padded) != bool(args.tokenizer):
        p.error('--padded and --tokenizer go together')
    rows, key, table = draw(args.seed)
    form = bare if args.bare else str
    if args.padded:
        from tokens import counter
        count = counter(args.tokenizer)
        save(args.padded, [dict(r, ask=form(r['ask'])) for r in padded(args.seed, rows, key, lambda ask: count(form(ask)))])
    save(args.requests, [dict(r, ask=form(r['ask'])) for r in rows])
    with args.key.open('x') as f:
        json.dump(key, f, indent=1)
    print(len(rows), 'questions; right letters of 40, with evidence of 40, both twins of 16')
    for name, t in table.items():
        print(f"{name:18}{t['letter']:4}{t['strict']:4}{t['twins']:4}")
