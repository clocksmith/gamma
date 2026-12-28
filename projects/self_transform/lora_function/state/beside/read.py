"""Applies PLAN.md's rule to a run of beside.py.

usage: read.py check FOLDER            holds the run to the plan and prints what follows. No key is needed
       read.py right FOLDER KEY.json   counts the right answers of every block, and says whether a set reads as a tie
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PINS = {n: d for d, n in (x.split() for x in (HERE/'BESIDE.sha256').read_text().splitlines())}
PAIRS = ('written', 'beside'), ('beside', 'written')
LEAD, SIZE = .05, 12  # the same 5% is the line for a larger file's side products
WEIGHTS = '9fc9726e99cb1668c8a613e37c9b919ce50d16f0c1dac259a4cbb423accb0222'  # ../even's receipt: the same stored bytes
MOVED = dict(moved=443_646_751, off_grid=205_241)
CLOCKS = ('in_ns', 'prefill_ns', 'decode_ns', 'out_ns')


def seconds(block):
    """Unpacking the file and switching in, reading, writing, switching out."""
    return sum(block[k] for k in CLOCKS) / 1e9


def pair(blocks, which):
    """Seconds of each form on one set. `same` has equal tokens: the natural blocks, or the replay in place of the second one."""
    natural, replay = ({b['form']: seconds(b) for b in blocks if b['questions'] == which and b['how'] == how} for how in ('natural', 'replay'))
    return dict(natural=natural, same=natural | replay)


def lead(t):
    """How much less time writing in takes, as a share of the time beside."""
    return 1 - t['written'] / t['beside']


def follows(leads):
    """What PLAN.md does next. `leads` holds one lead for each set, on equal tokens."""
    return 'look into the runner first' if min(leads) >= LEAD else 'stop spending on the written-in form'


def shares(blocks, dispatch):
    """The side products of one step of 12, timed alone, as a share of what writing 12 tokens took with the file beside."""
    beside = [b for b in blocks if b['form'] == 'beside' and b['how'] == 'natural']
    step = SIZE * sum(b['decode_ns'] for b in beside) / sum(b['steps'] for b in beside)
    return {k.removesuffix('_ns'): v / step for k, v in dispatch.items()}


def spoken(folder, block):
    """Each lane's tokens, steps and endings. The files have to be the hashed ones, and the steps have to add up from the tokens."""
    here = folder/f"{block['block']}-{block['form']}"
    names = dict(answers='answers.jsonl', tokens='private_tokens.json')
    if any(sha256((here/n).read_bytes()).hexdigest() != block[k] for k, n in names.items()):
        raise ValueError(f"block {block['block']}: other files than the receipt's")
    rows, tokens = [json.loads(x) for x in (here/names['answers']).read_text().splitlines()], json.loads((here/names['tokens']).read_text())
    out = {r['id']: (*tokens[r['id']], r['steps'], r['think']['closed'], r['ended']) for r in rows}
    # A thought costs its tokens and four steps to open and close it. Without one, a single step opens the answer.
    right = all((len(t), len(a)) == (r['think']['tokens'], r['answer_tokens']) and steps == len(t) + len(a) + (4 if r['think']['started'] else 1)
                for r, (t, a, steps, *_) in zip(rows, out.values()))
    if not (len(rows) == len(out) == len(tokens) == SIZE and right and sum(x[2] for x in out.values()) == block['steps']):
        raise ValueError(f"block {block['block']}: the steps don't add up")
    return out


def held(folder):
    r = json.loads((folder/'receipt.json').read_text())
    want = dict(file=PINS['r2b4.stlr'], data=PINS['requests.jsonl'], worker=PINS['beside.py'], decoder=PINS['generate.py'], weights=WEIGHTS, threads=6,
                lanes=SIZE, window=1152, answer_cap=64, stock_repeated=True)
    wrong = [k for k, v in want.items() if r[k] != v]
    order = [x for q, (one, two) in enumerate(PAIRS) for x in [(q, one, 'natural'), (q, two, 'natural')] + [(q, two, 'replay')] * (r['same_tokens'][q] < SIZE)]
    if [(b['questions'], b['form'], b['how']) for b in r['blocks']] != order:
        wrong.append('order')
    if any(b['moved'] != (MOVED if b['form'] == 'written' else None) or b['requests'] != SIZE or min(b[k] for k in (*CLOCKS, 'steps')) <= 0 for b in r['blocks']):
        wrong.append('blocks')
    if wrong:
        raise ValueError('not the run of PLAN.md: ' + ', '.join(wrong))
    for q in (0, 1):
        one, two, *replay = (spoken(folder, b) for b in r['blocks'] if b['questions'] == q)
        same = [sum(one[i] == two[i] for i in one), sum(one[i][1] == two[i][1] for i in one)] if set(one) == set(two) else None
        if same != [r['same_tokens'][q], r['same_answers'][q]] or any(x != one for x in replay):
            raise ValueError(f'set {q}: the paired replies are not what the receipt says')
    return r


def check(folder):
    r = held(folder)
    sets = [pair(r['blocks'], q) for q in (0, 1)]
    leads = [lead(s['same']) for s in sets]
    keep = ('block', 'questions', 'form', 'how', 'steps', *CLOCKS, 'check_ns', 'tensor_bytes', 'switch_added_bytes', 'block_added_bytes', 'load')
    side = shares(r['blocks'], r['dispatch'])
    return dict(follows=follows(leads), leads=leads, leads_natural=[lead(s['natural']) for s in sets], sets=sets, side_share_of_a_step=side,
                rank32_could_still_matter=side['rank32'] >= LEAD, blocks=[{k: b[k] for k in keep} for b in r['blocks']],
                **{k: r[k] for k in ('same_tokens', 'same_answers', 'file_bytes', 'apart', 'far', 'dispatch', 'stock_numbers_equal')})


def quality(rows):
    """For each set, whether the right answers of the two forms' own replies are near enough to read as a tie."""
    own = [{r['form']: r['right'] for r in rows if r['questions'] == q and r['how'] == 'natural'} for q in (0, 1)]
    return [dict(x, reads_as='a tie' if abs(x['written'] - x['beside']) <= 1 else 'not a tie: the forms differ by more than one') for x in own]


def right(folder, key):
    import importlib.util
    sys.path.insert(0, str(HERE.parent))
    spec = importlib.util.spec_from_file_location('state_read', HERE.parent/'read.py')
    state = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(state)
    rows = lambda b: state.rows(folder/f"{b['block']}-{b['form']}"/'answers.jsonl').items()  # noqa: E731
    out = [dict(block=b['block'], questions=b['questions'], form=b['form'], how=b['how'], right=sum(state.right(key[i], x) for i, x in rows(b))) for b in held(folder)['blocks']]
    return dict(blocks=out, sets=quality(out))


if __name__ == '__main__':
    folder = Path(sys.argv[2])
    print(json.dumps(check(folder) if sys.argv[1] == 'check' else right(folder, json.loads(Path(sys.argv[3]).read_text())), indent=1))
