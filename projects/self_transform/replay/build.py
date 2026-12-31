"""Fill source.html from the saved records. Every number on the page is read here or pinned to the report that states it."""
import json, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
TOP = HERE.parent
RUN = TOP/'inkling_warp_v12/generation/functions-run'
LOOPS = TOP/'inkling_warp_v15/receipts'
read = lambda p: json.loads(p.read_text())

ARMS = {
 'base': 'Inkling as it is', 'syntax': 'The language’s rules in the prompt', 'shots': 'Four solved examples in the prompt',
 'teacher': 'A public LoRA, whole', 'rank4': 'A rank 4 LoRA', 'q2': 'A two-bit rank 1 LoRA of the same size',
 'fwht': 'A rank 1 LoRA, fewer numbers at eight bits', 'shift': 'An edit in the weights: shifts only', 'real': 'An edit in the weights: three shears',
 'sibling': 'This edit: a turn and sine waves', 'cross': 'The same kind of edit, other pairs of weights',
 'no-spin': 'This edit without its turn', 'no-wave': 'This edit without its waves', 'no-both': 'This edit without either'}

def methods():
    order = [e['arm'] for e in map(json.loads, (RUN.parent/'functions-log.jsonl').read_text().splitlines()) if e['event'] == 'generated']
    assert order == list(ARMS)
    counts = read(RUN.parent/'audit.json')['counts']
    rows = []
    for arm in order:
        marks = read(RUN/f'{arm}-scored.json')
        right = sum(v['success'] for v in marks.values())
        assert len(marks) == 8 and right == len(counts[arm]['correct'])
        record = read(RUN/f'{arm}.json')
        size = record['cold']['info']['size'] if arm == 'teacher' else record['action'].get('packed')
        rows.append(dict(arm=arm, name=ARMS[arm], right=right, translated=sum(v['semantic'] for v in marks.values()),
                         facts=counts[arm]['facts'], bytes=size))
    return rows

def edit():
    r = read(RUN/'sibling.json')
    a, b = r['action']['install'], r['action']['undo']
    first, last = read(RUN/'opening.json'), read(RUN/'closing.json')
    assert first['root'] == b['states'] == r['root'] == last['root'] != a['states']
    assert first['full'] == last['whole'] and first['facts']['raw_sha'] == last['facts']['raw_sha'] == read(RUN/'base.json')['facts']['raw_sha']
    assert a['counts'] == b['counts']
    changed = {k: v[3] for k, v in a['counts'].items()}
    total = 3*3072*2304
    assert total*4 == 84934656
    same = [arm for arm in ARMS if arm != 'sibling' and all(v['sha'] == read(RUN/'sibling-scored.json')[k]['sha'] for k, v in read(RUN/f'{arm}-scored.json').items())]
    return dict(start=first['root'], inside=a['states'], back=b['states'], whole_open=first['full'], whole_close=last['whole'],
                facts_open=first['facts']['raw_sha'], facts_close=last['facts']['raw_sha'], file=a['packet_bytes'],
                apply_ms=round(r['action']['start_s']*1000, 1), undo_ms=round(r['action']['return_s']*1000, 1), changed=changed, sum=sum(changed.values()), total=total, same=same)

def functions():
    texts, asks = read(HERE/'texts.json'), {}
    source = (RUN.parent/'functions_data.py').read_text()
    task, tail = (re.search(rf"^{n}='([^']+)'$", source, re.M)[1] for n in ('TASK', 'SUFFIX'))
    for k, cond, yes, no in re.findall(r"^ \('(\w+)','([^']+)','([^']+)','([^']+)'\),?$", source.split('DEV=[')[1].split(']')[0], re.M):
        asks[k] = f'{task}{k} with two integer arguments a and b. If {cond}, return {yes}. Otherwise return {no}.{tail}'
    base, new = read(RUN/'base-scored.json'), read(RUN/'sibling-scored.json')
    assert set(asks) == set(base) == set(new) == set(texts['base']) and len(asks) == 8
    out = []
    for k in asks:
        assert not base[k]['success'] and base[k]['semantic'] and new[k]['success'] and new[k]['raw']['hits'] == 324
        out.append(dict(name=k, ask=asks[k], before=texts['base'][k], after=texts['sibling'][k], language=base[k]['source'].capitalize(), hits=new[k]['raw']['hits']))
    return out

def stored():
    text, rows = (TOP/'lora_function/lifting/real.txt').read_text(), []
    for tag, name, kept in (('cut-near', 'Plain cut of a real LoRA, rounded to the nearest step', 'BF16'), ('cut-hash', 'The same cut, rounded by a fixed hash', 'BF16'),
                            ('sine-bf16', 'Sine of the weights, made-up numbers', 'BF16'), ('tanh-f32', 'Tanh of the weights, made-up numbers', 'float32')):
        size, moved = re.search(rf'^{tag}: packet (\d+) bytes, moved ([\d.]+)% of weights', text, re.M).groups()
        ok, of, wrong = re.search(rf'^{tag}: changed 120, restored bit for bit (\d+) of (\d+), wrong weights (\d+)', text, re.M).groups()
        rows.append(dict(name=name, kept=kept, file=int(size), moved=float(moved), ok=int(ok), of=int(of), wrong=int(wrong)))
    return rows

def loops():
    def one(name):
        log, arm = name.split('_', 1)
        total = read(LOOPS/f'{name}.score.json')['totals']
        assert total['cases'] == 16
        kept = [e['kept'] for e in map(json.loads, (LOOPS/f'{log}.jsonl').read_text().splitlines()) if e['event'] == 'active' and e['arm'] in (arm, 'split_o1_' + arm)]
        assert len(kept) == 1, (name, kept)
        return total['pass_native'], kept[0]
    rows = []
    for name, numbers, runs in (
        ('Loop 2 alone', '1,536', ['loop01_v2_o1_primary', 'loop01_v2_o1_equal']),
        ('Loop 3 alone', '1,536', ['loop01_v3_o1_primary', 'loop01_v3_o1_equal']),
        ('Half the layers in loop 2, the other half in loop 3', '1,536', ['split01_primary', 'split01_equal']),
        ('Loops 2 and 3', '3,072', ['blend01_calibrated', 'orders01_logit2', 'orders01_logit3']),
        ('Loops 2 and 3, then cut down', '3,072, then 720 kept', ['bits01_bits1', 'bits02_bits2', 'bits02_bits3'])):
        got = [one(n) for n in runs]
        rows.append(dict(name=name, numbers=numbers, right=[g[0] for g in got], facts=[g[1] for g in got]))
    text = (TOP/'inkling_warp_v15/SPLIT-LOOP-RESULT.md').read_text()
    assert all(x in text for x in ('1,536', '3,072', '720 nonzero'))
    shots = read(LOOPS/'device01_shots.score.json')['totals']
    assert shots['cases'] == 16
    return [dict(name='No edit: four solved examples in the prompt', numbers='none', right=[shots['pass_native']], facts=[])] + rows

def build():
    page = (HERE/'source.html').read_text()
    for name, value in (('EDIT', edit()), ('FUNCTIONS', functions()), ('METHODS', methods()), ('STORED', stored()), ('LOOPS', loops())):
        mark = f'@@{name}@@'
        assert page.count(mark) == 1, name
        page = page.replace(mark, json.dumps(value, ensure_ascii=False, separators=(',', ':')).replace('<', '\\u003c'))
    assert '@@' not in page
    return page

if __name__ == '__main__':
    sys.stdout.write(build())
