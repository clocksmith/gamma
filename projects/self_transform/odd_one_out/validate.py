"""Mechanical checks on an authored puzzle file. Needs the private Inkling tokenizer; reads no model."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

from tokenizers import Tokenizer

TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'
KINDS = ('things', 'places', 'science', 'actions', 'grammar', 'spelling', 'numbers', 'culture')
LEVELS = ('easy', 'medium', 'hard')
RULE = 'Four of the five words share a category. Name the word that does not belong.'


def request(words):
    """The text the worker builds from a request, as in the helper screen's shared contract."""
    return ('Answer with one of: ' + ', '.join(words) + '. Use only this rule and item.\n' + RULE
            + '\nItem: ' + ', '.join(words))


def problems(data, tokenizer, count=120):
    found = []
    puzzles = data.get('puzzles', [])
    if len(puzzles) != count:
        found.append(f'need {count} puzzles, got {len(puzzles)}')
    answers, used, places, cells, sets = Counter(), Counter(), Counter(), Counter(), Counter()
    for n, p in enumerate(puzzles, 1):
        if set(p) != {'words', 'answer', 'category', 'kind', 'level'}:
            found.append(f'puzzle {n}: fields')
            continue
        words = p['words']
        if (not isinstance(words, list) or len(words) != 5 or len(set(w.lower() for w in words)) != 5
                or not all(isinstance(w, str) and re.fullmatch(r'[A-Za-z]{2,8}', w) for w in words)):
            found.append(f'puzzle {n}: needs five different words of 2 to 8 letters')
            continue
        if len({w[0].lower() for w in words}) != 5:
            found.append(f'puzzle {n}: the five words must start with five different letters: {words}')
        if p['answer'] not in words:
            found.append(f'puzzle {n}: the answer is not one of the words')
            continue
        if p['kind'] not in KINDS or p['level'] not in LEVELS:
            found.append(f'puzzle {n}: kind or level')
            continue
        if not isinstance(p['category'], str) or not 3 <= len(p['category']) <= 60:
            found.append(f'puzzle {n}: category must be 3 to 60 characters')
        first = [tokenizer.encode(' ' + w, add_special_tokens=False).ids[0] for w in words]
        if len(set(first)) != 5:
            clash = sorted({w for w, t in zip(words, first) if first.count(t) > 1})
            found.append(f'puzzle {n}: the reader cannot tell these words apart, replace one: {clash}')
        prompt = ('<|message_system|><|content_text|>Thinking effort level: 0<|end_message|><|message_user|>'
                  '<|content_text|>' + request(words) + '<|end_message|><|message_model|><|content_text|>Answer:')
        if len(tokenizer.encode(prompt, add_special_tokens=False).ids) > 128:
            found.append(f'puzzle {n}: the request is too long')
        answers[p['answer'].lower()] += 1
        used.update(w.lower() for w in words)
        places[words.index(p['answer'])] += 1
        cells[p['kind'], p['level']] += 1
        sets[frozenset(w.lower() for w in words)] += 1
    if len(puzzles) == count and not found:
        found += [f'{kind} {level}: need 5, got {cells[kind, level]}' for kind in KINDS for level in LEVELS
                  if cells[kind, level] != 5]
        found += [f'position {i + 1} holds the answer {places[i]} times; keep each between 20 and 28'
                  for i in range(5) if not 20 <= places[i] <= 28]
    found += [f'{w!r} is the answer {c} times' for w, c in answers.items() if c > 1]
    found += [f'{w!r} appears in {c} puzzles, limit 3' for w, c in used.items() if c > 3]
    found += [f'the same five words appear {c} times: {sorted(s)}' for s, c in sets.items() if c > 1]
    return found


if __name__ == '__main__':
    raw = Path(sys.argv[2]).read_bytes()
    if sha256(raw).hexdigest() != TOKENIZER:
        sys.exit('wrong tokenizer file')
    report = problems(json.loads(Path(sys.argv[1]).read_text()), Tokenizer.from_str(raw.decode()))
    print('\n'.join(report) if report else 'OK')
    sys.exit(1 if report else 0)
