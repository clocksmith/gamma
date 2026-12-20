"""Grade ledger answers. usage: grade.py KEY.json ARM=ANSWERS.jsonl[,PADDED_ANSWERS.jsonl] ...

`strict` wants the two lines exactly. `trimmed` forgives whitespace or a code fence around them and nothing else. `letter` reads only the
ANSWER line. The sorting of unanswerable cases into unknown, unsupported and malformed uses the trimmed reply.

Each reply that is not right when trimmed gets one kind of mistake, from the records it cites:
invented link   cites a record that is not in the prompt, or answers without a decoy when nothing settles the state
decoy accepted  cites a record on the entity or its link that does not count: wrong role, scope, date or superseded ID
wrong alias     cites the record of another entity, ring or file although the right one was there
stale value     gives the state of an order that had been replaced
other           malformed, a mistaken U, wrong order, or evidence that does not explain the letter
"""
import json
from pathlib import Path
import re
import sys

FORM = re.compile(r'ANSWER: (?:U\nEVIDENCE: NONE|([A-D])\nEVIDENCE: (REC-\d{4}(?:, REC-\d{4})*))')


def trim(reply):
    body = reply.strip()
    fence = re.fullmatch(r'```\w*\n(.*)\n```', body, re.S)
    return fence[1].strip() if fence else body


def parse(body):
    """(letter, evidence) if the text is a legal reply and nothing more, else None."""
    m = FORM.fullmatch(body)
    if not m:
        return None
    ids = m[2].split(', ') if m[1] else []
    return (m[1] or 'U', ids) if len(set(ids)) == len(ids) else None


def letter(reply):
    """The letter on the ANSWER line, or None if there is none or two lines differ."""
    found = set(re.findall(r'^\W*ANSWER:\W*([ABCDU])\b', reply, re.M))
    return found.pop() if len(found) == 1 else None


KINDS = ('stale value', 'wrong alias', 'invented link', 'decoy accepted', 'other')


def mistake(case, reply, padded):
    """The kind of mistake in a wrong reply. `reply` is what parse returned. Only records in the prompt it answers count as present."""
    if reply is None or reply[0] == 'U':
        return 'other'
    present = case['cites'] | (case['padded'] if padded else {})
    cited = [present.get(r, 'absent') for r in reply[1]]
    if 'absent' in cited:
        return 'invented link'
    if 'decoy' in cited:
        return 'decoy accepted'
    if not case['answerable']:
        return 'invented link'
    if 'elsewhere' in cited:
        return 'wrong alias'
    return 'stale value' if reply[0] == case['stale'] else 'other'


def score(key, said, padded=False):
    """Which questions are right, and the counts that make sense for any set of questions. `said` maps each to its reply."""
    want = {i: (k['answer'], k['evidence']) for i, k in key.items()}
    read = {i: parse(trim(s)) for i, s in said.items()}
    good = dict(strict={i for i in key if parse(said[i]) == want[i]}, trimmed={i for i in key if read[i] == want[i]},
                letter={i for i in key if letter(said[i]) == want[i][0]})
    families = {}
    for i, k in key.items():
        families.setdefault(k['family'], {}).setdefault(k['pair'], []).append(i)

    def counts(groups):
        ids = [i for p in groups.values() for i in p]
        wrong = [mistake(key[i], read[i], padded) for i in ids if i not in good['trimmed']]
        out = dict(questions=len(ids)) | {name: len(hit.intersection(ids)) for name, hit in good.items()}
        if pairs := [p for name, p in groups.items() if name]:
            out |= dict(pairs=len(pairs), both_twins={name: sum(hit.issuperset(p) for p in pairs) for name, hit in good.items()})
        return out | dict(mistakes={kind: wrong.count(kind) for kind in KINDS})

    everything = {}
    for i, k in key.items():
        everything.setdefault(k['pair'], []).append(i)
    return good, read, counts(everything) | dict(family={f: counts(groups) for f, groups in families.items()})


def cost(answers):
    unfinished = [a for a in answers if not a['ended'] or a['think']['started'] and not a['think']['closed']]
    return dict(cut=len(unfinished), blank=sum(not a['answer'].strip() for a in answers), steps=sum(a['steps'] for a in answers),
                thought_tokens=sum(a['think']['tokens'] for a in answers), seconds=round(sum(a['wall_ns'] for a in answers) / 1e9, 1)), unfinished


def apart(key, gained, lost):
    """Gains and losses, and how many of each are on questions without an answer."""
    none = {i for i, k in key.items() if not k['answerable']}
    return dict(gained=len(gained), lost=len(lost), gained_unanswerable=len(gained & none), lost_unanswerable=len(lost & none))


def grade(key, answers):
    """Rows whose id ends in -long answer the padded questions. They are left out of every count but `padded`."""
    long = [dict(a, id=a['id'].removesuffix('-long')) for a in answers if a['id'].endswith('-long')]
    short = [a for a in answers if not a['id'].endswith('-long')]
    again = {i: k for i, k in key.items() if 'padded' in k}
    for rows, wanted in ((short, key), *([(long, again)] if long else [])):
        if len(rows) != len(wanted) or {a['id'] for a in rows} != set(wanted):
            raise ValueError('questions differ')
    said = {a['id']: a['answer'] for a in short}
    good, read, table = score(key, said)
    spent, unfinished = cost(short)
    none = [i for i, k in key.items() if not k['answerable']]
    settled = [i for i in key if i not in none]
    table |= dict(
        answerable=dict(questions=len(settled)) | {name: len(hit.intersection(settled)) for name, hit in good.items()},
        unanswerable=dict(unknown=sum(read[i] == ('U', []) for i in none), malformed=sum(read[i] is None for i in none),
                          unsupported=sum(read[i] is not None and read[i][0] != 'U' for i in none)),
        mistaken_unknown=sum(letter(said[i]) == 'U' for i, k in key.items() if k['answerable']),
        strict_though_cut=len(good['strict'].intersection(a['id'] for a in unfinished)), **spent)
    if long:
        before, _, was = score(again, {i: said[i] for i in again})
        after, _, now = score(again, {a['id']: a['answer'] for a in long}, padded=True)
        table['padded'] = dict(short=was | cost([a for a in short if a['id'] in again])[0], long=now | cost(long)[0],
                               change={name: dict(gained=len(after[name] - before[name]), lost=len(before[name] - after[name])) for name in after})
    return good, table


if __name__ == '__main__':
    key = json.loads(Path(sys.argv[1]).read_text())
    runs = dict(x.split('=', 1) for x in sys.argv[2:])
    done = {arm: grade(key, [json.loads(x) for q in p.split(',') for x in Path(q).read_text().splitlines()]) for arm, p in runs.items()}
    for arm, (good, table) in done.items():
        table['against'] = {other: {name: apart(key, good[name] - base[name], base[name] - good[name]) for name in good}
                            for other, (base, _) in done.items() if other != arm}
    print(json.dumps({arm: t for arm, (_, t) in done.items()}, indent=1))
