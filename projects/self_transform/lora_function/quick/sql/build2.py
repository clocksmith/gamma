"""Row 49, round 2: every prompt file again from in/. usage: python3 build2.py [OUT], OUT is made/ beside this file unless named.

It reads the 128 questions without answers and the author's training rows. It opens nothing else: no dev file, answer, mark or key.
The lookup uses what a server has: the question and its tables. A word that names a table or a column of the question's own database is
blanked, because "how many _ are in each _" finds a query of the same shape, where "tractor" finds one about tractors. What is left, and each
pair of neighbours in it, is weighed by how rare it is among the training questions, and the closest three rows are shown.
"""
from collections import Counter
from hashlib import sha256
import json, math, re, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IN = HERE/'in'
MARK = '\n\nQuestion: '  # run2.sh passes the same text to --share. What stands before it is read once for each database
SHOW, LONGEST = 3, 300   # examples a question, and the most characters in one example's question and query together

# Every sentence comes from counts over the training part (ROUND2.md has them; count_form.py prints them).
RULES = '''The result must have this form:
- Return only the columns the question asks for, in the order it names them. Leave out ids, counts and the value you sort by unless it asks for them.
- Keep repeated rows. Use DISTINCT only if the question says different, distinct or unique.
- Sort only if the question asks for an order, or for the most, the least, the highest and so on. For those, sort and use LIMIT, with one row unless it asks for more.
- For a number per group, return the group and its number, and leave out groups with nothing to count.
- Return values as they are stored. Do not merge columns into one, round them or rename them.'''
OPENING = 'Solved questions on other databases, whose tables are not shown:'

lines = lambda p: [json.loads(x) for x in p.read_text().splitlines()]


def split(text):
    """The tables and the question. The mark stands once in every prompt of the author's."""
    tables, question = text.split(MARK)
    return tables, question


def stem(w):
    if len(w) > 4 and w.endswith('ies'):
        return w[:-3] + 'y'
    return w[:-1] if len(w) > 3 and w.endswith('s') and not w.endswith('ss') else w


def names(tables):
    """The words in the names of the tables and columns, and the few SQL words of the statements around them."""
    apart = re.sub(r'([a-z])([A-Z])', r'\1 \2', tables).replace('_', ' ')
    return {stem(w) for w in re.findall(r'[a-z]+', apart.lower())}


def features(question, own):
    """Words and pairs of neighbours, with the database's own words blanked and quoted values left out. A run of blanks counts as one."""
    plain = re.sub(r"\"[^\"]*\"|'[^']*'(?!s\b)", ' ', question).lower()
    seen = ['^']
    for w in (stem(w) for w in re.findall(r'[a-z]+', plain)):
        w = '_' if w in own else w
        if not w == seen[-1] == '_':
            seen.append(w)
    seen.append('$')
    return set(seen) - {'_', '^', '$'} | {a + ' ' + b for a, b in zip(seen, seen[1:])}


class Lookup:
    def __init__(self, rows):
        own, self.rows = {}, []
        for r in sorted(rows, key=lambda r: int(r['id'].rsplit('-', 1)[1])):
            system, user, reply = r['messages']
            tables, question = split(user['content'])
            own.setdefault(tables, names(tables))
            query = reply['content'].rstrip('; \n')
            self.rows.append(dict(id=r['id'], tables=tables, question=question.strip(), query=query, has=features(question, own[tables])))
        spread = Counter(x for r in self.rows for x in r['has'])
        self.rare = {x: math.log(len(self.rows)/n)**2 for x, n in spread.items()}
        for r in self.rows:
            r['size'] = math.sqrt(math.fsum(sorted(self.rare[x] for x in r['has']))) or 1.
        self.rows = [r for r in self.rows if len(r['question']) + len(r['query']) <= LONGEST]

    def closest(self, tables, question, count=SHOW):
        """The closest rows of other databases, the closest last, so that it stands next to the question. No query is shown twice."""
        has = features(question, names(tables)) & self.rare.keys()
        score = lambda r: math.fsum(sorted(self.rare[x] for x in has & r['has']))/r['size']
        found = []
        for _, r in sorted(((-score(r), n) for n, r in enumerate(self.rows)), key=lambda x: x):
            r = self.rows[r]
            if r['tables'] != tables and r['query'].lower() not in {x['query'].lower() for x in found}:
                found.append(r)
            if len(found) == count:
                return found[::-1]


def shown(rows):
    return '\n\n'.join([OPENING] + [f"Q: {r['question']}\nSQL: {r['query']}" for r in rows])


def build():
    """Each file's name and text."""
    ask, train = lines(IN/'requests.jsonl'), lines(IN/'hf'/'sft_effort_none.jsonl')
    lookup, made, picks = Lookup(train), {k: [] for k in ('told', 'both')}, []
    for r in ask:
        system, user = r['messages']
        tables, question = split(user['content'])
        near = lookup.closest(tables, question)
        for name, parts in dict(told=[RULES], both=[RULES, shown(near)]).items():
            # tables, then the rules, then the examples, then the question: what a database's questions share comes first and is read once
            made[name].append(dict(id=r['id'], messages=[system, dict(role='user', content='\n\n'.join([tables, *parts]) + MARK + question)]))
        picks.append(dict(id=r['id'], shown=[x['id'] for x in near]))
    text = lambda rows: ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)
    # `examples` shows round 1's three before the question, `prefill` opens the answer so that stock cannot think, `room` is for longer thoughts
    arm = lambda file, level, examples=False, prefill=False, room=0: dict(requests=file, level=level, examples=examples, prefill=prefill, room=room)
    arms = dict(told=arm('told.jsonl', 'none', examples=True), best=arm('both.jsonl', 'high', room=1024),
                both=arm('both.jsonl', 'none'), fast=arm('both.jsonl', 'none', prefill=True))
    out = {f'{k}.jsonl': text(v) for k, v in made.items()} | {'arms2.json': json.dumps(arms, indent=1) + '\n', 'picks.jsonl': text(picks)}
    return out | {'MADE.sha256': ''.join(f'{sha256(v.encode()).hexdigest()}  {k}\n' for k, v in sorted(out.items()))}


def main():
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE/'made'
    folder.mkdir(exist_ok=True)
    for name, text in build().items():
        (folder/name).write_text(text)
        print(name, len(text.encode()), 'bytes')


if __name__ == '__main__':
    main()
