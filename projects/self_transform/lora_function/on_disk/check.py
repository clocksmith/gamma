"""Two adapters that nobody had run here, checked against a way that needs no adapter. Loads no model.

usage: check.py POLICY_PY POLICY_DATA EXTRACT_REPO
POLICY_PY     quick/policy/policy.py from this repository
POLICY_DATA   RoosterCogburn77/policy-adjudicate-v1, the files at the revision named in quick/policy/PLAN.md
EXTRACT_REPO  github.com/arihantbansal/inkling-extract, the author's code and published replies
"""
import ast
from hashlib import sha256
import importlib.util
from itertools import product
import json
from pathlib import Path
import random
import sys
from typing import Any

POLICY = {'train.jsonl': 'bd7d354c3e26f64ae1fb01d5218d1d7f1973beac09d7c3b7c3a8c74235d0c9a5',
          'eval_ood.jsonl': 'f77cc32080ffb340837d6cde75a9b10fb2fda6942d5b51273ca5a21795bc324a',
          'eval_seen.jsonl': '9f077c8b52a468f9b498ca48b0db8d804dd63447aa3b54a1ab0ecfc60de2115e',
          'counterfactual.jsonl': '37719dce789b355f334133edf006ae71a660f26ea502554d595af5d6f0573479'}
EXTRACT = {'src/generate_hard_bench.py': 'f4ed400227cc8db7050ac35ddf63570dde17a09f09be3f208010269193014961',
           'results/inkling-zero-cot/hard_null_calib.jsonl': 'b8776687951347d9fbae730c554688e96669af6da5e89453fe55db2136d3c522',
           'results/inkling-sft-lora/hard_null_calib.jsonl': '3572318772c7bc79110a47cf71984b955a8420e1ff53f037b74551b52c9143ea'}
# Right answers of stock and of the LoRA, and the number of cases they were asked, copied from the policy adapter's card. It names no cases,
# so these are totals and not pairs.
CARD = {'eval_ood.jsonl': (38, 45, 45), 'eval_seen.jsonl': (63, 74, 76), 'counterfactual.jsonl': (12, 19, 20)}


def pinned(folder, pins):
    for name, digest in pins.items():
        if sha256((folder/name).read_bytes()).hexdigest() != digest:
            raise SystemExit(name + ' is not the pinned file')


def policy_check(code, data):
    spec = importlib.util.spec_from_file_location('policy', code)
    policy = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(policy)
    pinned(data, POLICY)
    sets = {name: [(r['messages'][-1]['content'], r['answer']) for r in policy.rows(data/name)] for name in POLICY}
    solved = lambda name, habits: sum(policy.solve(q, *habits) == a for q, a in sets[name])
    # Four habits of the answer key are not stated in the question. The training cases alone choose among the 16 ways to read them.
    by_training = {h: solved('train.jsonl', h) for h in product((True, False), repeat=4)}
    ranked = sorted(by_training.items(), key=lambda x: -x[1])
    if ranked[0][1] == ranked[1][1]:
        raise SystemExit('the training cases do not choose one reading')
    print(json.dumps(dict(set='train.jsonl', cases=len(sets['train.jsonl']), best=ranked[0][1], next_best=ranked[1][1], habits=ranked[0][0])))
    shown = {q for q, _ in sets['train.jsonl']}
    for name, (stock, lora, asked) in CARD.items():
        cases = sets[name]
        line = lambda answer: '<answer>' + json.dumps(answer) + '</answer>'
        right = sum(policy.mark(line(policy.solve(q, *ranked[0][0])), a)[0] for q, a in cases)
        turn = {'deny': 'approve', 'approve': 'deny', 'escalate': 'deny'}
        print(json.dumps(dict(set=name, cases=len(cases), also_in_training=sum(q in shown for q, _ in cases), program_right=right,
            card_asked=asked, card_stock_right=stock, card_lora_right=lora,
            planted_wrong_decision_passed=sum(policy.mark(line(dict(a, decision=turn[a['decision']])), a)[0] for _, a in cases),
            planted_neighbour_answer_passed=sum(policy.mark(line(cases[i - 1][1]), a)[0] for i, (_, a) in enumerate(cases)))))


def same(a, b):
    number = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    return a == b and (type(a) is type(b) or number(a) and number(b))


def extract_check(repo):
    pinned(repo, EXTRACT)
    # The 40 questions and their key come from the author's own function, taken out of the file without running the rest of it.
    tree = ast.parse((repo/'src/generate_hard_bench.py').read_text())
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'generate_hard_null_calib'
            or isinstance(n, ast.Assign) and getattr(n.targets[0], 'id', '').startswith('_TEST_')]
    space = dict(random=random, Any=Any)
    exec(compile(ast.Module(body=keep, type_ignores=[]), 'generator', 'exec'), space)
    key = {r['id']: r['expected'] for r in space['generate_hard_null_calib'](40)}

    def right(tag, zero_is_empty):
        found = {}
        for line in (repo/'results'/tag/'hard_null_calib.jsonl').read_text().splitlines():
            row = json.loads(line)
            text = row['answer_text']
            try:
                said = json.loads(text[text.find('{'):text.rfind('}') + 1])
            except ValueError:
                said = {}
            if zero_is_empty:
                said = {k: None if same(v, 0) else v for k, v in said.items()}
            want = key[row['id']]
            found[row['id']] = set(said) == set(want) and all(same(said[k], want[k]) for k in want)
        if set(found) != set(key):
            raise SystemExit(tag + ' does not answer the 40 questions')
        return found

    stock, fixed, lora = right('inkling-zero-cot', False), right('inkling-zero-cot', True), right('inkling-sft-lora', False)
    print(json.dumps(dict(set='null traps', cases=len(key), keys_that_hold_a_zero=sum(same(v, 0) for e in key.values() for v in e.values()),
        stock_right=sum(stock.values()), stock_right_zero_as_empty=sum(fixed.values()), lora_right=sum(lora.values()),
        lora_only_right=sum(lora[i] and not fixed[i] for i in key), stock_only_right=sum(fixed[i] and not lora[i] for i in key))))


if __name__ == '__main__':
    policy_check(Path(sys.argv[1]), Path(sys.argv[2]))
    extract_check(Path(sys.argv[3]))
