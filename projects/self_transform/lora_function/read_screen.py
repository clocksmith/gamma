"""After the answer hashes are locked, decide whether a bin screen merits independent qualification."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

from screen_bins import STOCK, SWIFT, FILE, STATE, DECODER

sys.path.insert(0, str(Path(__file__).resolve().parent/'state'))
from state import read as state  # noqa: E402


def locked(path, digest):
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != digest:
        raise ValueError('lock mismatch ' + str(path))
    return json.loads(raw)


def sealed(folder, lock, draw_path):
    """Everything about a screen that can be checked without the key: screen.json, its receipts and the draw's hashes."""
    screen = locked(folder/'screen.json', lock)
    draw = json.loads(draw_path.read_text())
    arms = screen['arms']
    if screen['status'] != 'sealed' or screen['reason'] is not None or any(screen['skipped'].values()):
        raise ValueError('incomplete screen')
    if set(arms) != set(screen['skipped']) or set(arms) not in ({STOCK, SWIFT, FILE}, {STOCK, STATE, FILE}, {STOCK, STATE}):
        raise ValueError('unexpected comparison')
    receipts = {a: locked(folder/a/'receipt.json', digest) for a, digest in arms.items()}
    pinned = ('data', 'prompts', 'weights', 'model', 'tokenizer', 'worker', 'bins', 'orders', 'lanes', 'threads', 'window', 'answer_cap')
    for a, r in receipts.items():
        if (r['arm'] != a or r['count'] != screen['count'] or r['decoder'] != DECODER
                or any(r[k] != receipts[STOCK][k] for k in pinned) or not 0 <= r['switch_ns'] <= r['serve_ns']
                or sha256((folder/a/'answers.jsonl').read_bytes()).hexdigest() != r['answers']):
            raise ValueError('invalid arm ' + a)
    if FILE in arms and (receipts[FILE]['weights_moved'] or {}).get('moved', 0) <= 0:
        raise ValueError('no edit')
    if any(r['data'] != draw['requests'] for r in receipts.values()):
        raise ValueError('the run asked another draw')
    return screen, receipts, draw


def read(folder, lock, key_path, draw_path):
    """draw_path is the published draw.json. Draws share ids, so only its hashes tell this draw's key from another's."""
    screen, receipts, draw = sealed(folder, lock, draw_path)
    arms = screen['arms']
    key = locked(key_path, draw['key'])
    if len(key) != screen['count']:
        raise ValueError('key length')
    got = {a: state.arm(key, folder/a) for a in arms}
    stock, correct, baseline = got[STOCK]
    checks, evidence = {}, {}
    for a, (answers, good, totals) in got.items():
        if totals['steps'] != receipts[a]['steps']:
            raise ValueError('step mismatch ' + a)
        if a == STOCK:
            continue
        interval = state.interval(key, answers, stock)
        evidence[a] = dict(gained=len(good - correct), lost=len(correct - good), interval=interval)
        checks[a + ' fewer steps'] = totals['steps'] < baseline['steps'] and interval[1] < 0
        if a == FILE or FILE not in arms:  # beside a file, the teacher needs only the steps
            checks[a + ' fewer seconds'] = totals['serve_ns'] < baseline['serve_ns']
        if a != FILE:
            checks[a + ' close to stock'] = len(correct) - len(good) <= screen['max_losses']
    if FILE in arms:
        teacher = STATE if STATE in arms else SWIFT
        checks['matches teacher'] = len(got[FILE][1]) >= len(got[teacher][1])
        checks['matches stock'] = len(got[FILE][1]) >= len(correct)
    return dict(next_action='qualify' if all(checks.values()) else 'stop', checks=checks, against_stock=evidence,
                totals={a: totals for a, (_, _, totals) in got.items()}, lock=lock)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('folder', type=Path)
    parser.add_argument('lock', help='previously published SHA256 of screen.json')
    parser.add_argument('key', type=Path)
    parser.add_argument('draw', type=Path, help='the draw.json published before the run')
    args = parser.parse_args()
    result = read(args.folder, args.lock, args.key, args.draw)
    print(json.dumps(result, indent=1))
    if result['next_action'] == 'stop':
        raise SystemExit(3)
