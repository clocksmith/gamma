"""Mechanical checks on item makers and solvers. Runs their code; reads no model and no answer key beyond the job file."""
import ast
import importlib.util
import json
from pathlib import Path
import random
import re
import sys

DRAWS = 400
FRESH = 74  # 50 teaching examples, the most INTENT.md allows a job, and 24 test items
MODULES = {'random', 're', 'math', 'itertools', 'collections', 'datetime', 'string', 'fractions'}


def imports(source):
    tree = ast.parse(source)
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(a.name.split('.')[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add((node.module or '').split('.')[0])
    return names


def load(path):
    spec = importlib.util.spec_from_file_location('maker_' + path.stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def well_formed(text):
    return (isinstance(text, str) and 0 < len(text) <= 110 and re.fullmatch(r'[ -~]+', text) is not None
            and '<|' not in text and '|>' not in text)


def draw(module, seed, count=DRAWS):
    rng = random.Random(seed)
    return [module.make(rng) for _ in range(count)]


def problems(job, path):
    name = job['id']
    if not path.exists():
        return [f'{name}: no file']
    source = path.read_text()
    extra = imports(source) - MODULES
    if extra or re.search(r'\b(open|exec|eval|__import__|compile|input)\s*\(', source):
        return [f'{name}: only these modules and no file or code loading: {sorted(MODULES)}; found {sorted(extra)}']
    if any(item['text'] in source for item in job['items']):
        return [f'{name}: the file contains an existing item']
    try:
        module = load(path)
        found = []
        for n, item in enumerate(job['items'], 1):
            got = module.solve(item['text'])
            if got != item['answer']:
                found.append(f"{name} item {n}: solve gave {got!r}, recorded {item['answer']!r}")
        texts = draw(module, name)
        if texts != draw(module, name):
            found.append(f'{name}: make gives different items for the same rng')
        bad = [t for t in texts if not well_formed(t)]
        if bad:
            return found + [f'{name}: {len(bad)} of {DRAWS} items are not 1 to 110 printable ASCII characters, such as {bad[0]!r}']
        answers = [module.solve(t) for t in texts]
    except Exception as error:  # the author sees what broke
        return [f'{name}: {type(error).__name__}: {error}']
    outside = sorted({str(a) for a in answers if a not in job['options']})
    if outside:
        found.append(f'{name}: answers outside the options: {outside[:5]}')
    counts = {o: answers.count(o) for o in job['options']}
    if min(counts.values()) < DRAWS // 20:
        found.append(f'{name}: every option must come up at least {DRAWS // 20} times in {DRAWS}, got {counts}')
    fresh = set(draw(module, name + ' fresh', 6000)) - {item['text'] for item in job['items']}
    if len(fresh) < FRESH:
        found.append(f'{name}: only {len(fresh)} different new items in 6000 draws, need {FRESH}')
    lengths = [len(item['text']) for item in job['items']]
    mean = sum(map(len, texts)) / DRAWS
    if not min(lengths) * .6 <= mean <= max(lengths) * 1.25:
        found.append(f'{name}: items average {mean:.0f} characters; the existing ones run {min(lengths)} to {max(lengths)}')
    return found


def second(job, path):
    """A solver written without the answers: it must run on the example texts and return an option or 'unclear'."""
    name = job['id']
    if not path.exists():
        return [f'{name}: no file']
    source = path.read_text()
    extra = imports(source) - MODULES
    if extra or re.search(r'\b(open|exec|eval|__import__|compile|input)\s*\(', source):
        return [f'{name}: only these modules and no file or code loading: {sorted(MODULES)}; found {sorted(extra)}']
    if any(item['text'] in source for item in job['items']):
        return [f'{name}: the file contains an example item']
    try:
        module = load(path)
        got = [module.solve(item['text']) for item in job['items']]
    except Exception as error:  # the author sees what broke
        return [f'{name}: {type(error).__name__}: {error}']
    return [f'{name} example {n}: solve gave {g!r}, which is neither an option nor unclear'
            for n, g in enumerate(got, 1) if g != 'unclear' and g not in job['options']]


def check(jobs, folder):
    notes = json.loads((folder/'notes.json').read_text()) if (folder/'notes.json').exists() else {}
    report, valid = [], []
    for job in jobs:
        if job['id'] in notes:
            continue
        found = problems(job, folder/f"{job['id']}.py")
        report.extend(found)
        if not found:
            valid.append(job['id'])
    return report, valid, sorted(notes)


if __name__ == '__main__':
    files = [a for a in sys.argv[1:] if a != '--second']
    jobs = [j for file in files[:-1] for j in json.loads(Path(file).read_text())['jobs']]
    if '--second' in sys.argv:
        report = [line for job in jobs for line in second(job, Path(files[-1])/f"{job['id']}.py")]
        print('\n'.join(report) if report else 'OK')
    else:
        report, valid, noted = check(jobs, Path(files[-1]))
        print('\n'.join(report) if report else 'OK')
        print(f'{len(valid)} of {len(jobs)} jobs validate; noted: {noted}')
    sys.exit(1 if report else 0)
