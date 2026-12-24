"""How well the lookup finds a query of the right form, tried on the training part alone. usage: python3 try_lookup.py

1,200 training questions, in the order of a hash, look among the training questions of the other databases. A find is right in form if it has
as many columns and the same use of DISTINCT, GROUP BY, ORDER BY, LIMIT, set operations and inner queries as the question's own query.
"""
from hashlib import sha256
import re

import build2


def form(query):
    t = ' '.join(re.sub(r"\"[^\"]*\"|'[^']*'", 'v', query.lower()).split())
    head = re.split(r' from\b', t)[0]
    return (head.count(',') + 1, 'distinct' in head, *(w in t for w in ('group by', 'order by', 'limit')), bool(re.search(r'\b(except|intersect|union)\b', t)), bool(re.search(r'\(\s*select', t)))


def main():
    train, names, features = build2.lines(build2.IN/'hf'/'sft_effort_none.jsonl'), build2.names, build2.features
    fixed = {form(x['answer']) for x in build2.lines(build2.IN/'examples.jsonl')}
    words = lambda q, own: {x for x in features(q, own) if ' ' not in x}
    ways = {'as built': (names, features), 'single words, own names blanked': (names, words), 'words and pairs, nothing blanked': (lambda t: set(), features), 'plain word overlap': (lambda t: set(), words)}
    for what, (build2.names, build2.features) in ways.items():
        lookup = build2.Lookup(train)
        held = sorted(lookup.rows, key=lambda r: sha256(f"held|{r['id']}".encode()).hexdigest())[:1200]
        finds = [[form(x['query']) == form(r['query']) for x in lookup.closest(r['tables'], r['question'], 8)[::-1]] for r in held]
        print(f'{what}:', ', '.join(f'{100*sum(any(f[:k]) for f in finds)/len(held):.0f}% in the first {k}' for k in (1, 3, 5, 8)))
    print(f'the three fixed examples of round 1: {100*sum(form(r["query"]) in fixed for r in held)/len(held):.0f}%')


if __name__ == '__main__':
    main()
