"""Checks one file of training puzzles against WRITE.md. usage: check.py FILE"""
from collections import Counter
import json
import re
import sys

KINDS, LEVELS = ('things', 'places', 'science', 'actions', 'grammar', 'numbers', 'culture'), dict(easy=4, medium=6, hard=8)


def problems(puzzles):
    found, answers, used, places, cells, sets = [], Counter(), Counter(), Counter(), Counter(), Counter()
    for n, p in enumerate(puzzles, 1):
        words = p.get('words')
        if set(p) != {'words', 'answer', 'category', 'kind', 'level'} or not isinstance(words, list) or len(words) != 5 or not all(isinstance(w, str) and re.fullmatch('[A-Za-z]{2,8}', w) for w in words):
            found.append(f'puzzle {n}: its fields, or five words of 2 to 8 letters')
            continue
        if len({w.lower() for w in words}) != 5 or len({w[0].lower() for w in words}) != 5:
            found.append(f'puzzle {n}: five different words with five different first letters: {words}')
        if p['answer'] not in words or p['kind'] not in KINDS or p['level'] not in LEVELS or not 3 <= len(p['category']) <= 60:
            found.append(f'puzzle {n}: answer, kind, level or category')
            continue
        answers[p['answer'].lower()] += 1
        used.update(w.lower() for w in words)
        places[words.index(p['answer'])] += 1
        cells[p['kind'], p['level']] += 1
        sets[frozenset(w.lower() for w in words)] += 1
    found += [f'{k} {l}: need {c}, got {cells[k, l]}' for k in KINDS for l, c in LEVELS.items() if cells[k, l] != c]
    found += [f'position {i + 1} holds the answer {places[i]} times, not 20 to 30' for i in range(5) if not 20 <= places[i] <= 30]
    found += [f'{w!r} is the answer {c} times' for w, c in answers.items() if c > 1] + [f'{w!r} appears in {c} puzzles' for w, c in used.items() if c > 3]
    found += [f'the same words {c} times: {sorted(s)}' for s, c in sets.items() if c > 1]
    kinds = len({p.get('category', '').lower() for p in puzzles})
    return found + ([f'only {kinds} different categories'] if kinds < 90 else [])


if __name__ == '__main__':
    print('\n'.join(problems(json.load(open(sys.argv[1]))['puzzles'])) or 'OK')
