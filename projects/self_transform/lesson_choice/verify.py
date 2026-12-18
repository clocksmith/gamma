"""Reproduce teaching, eligibility, strategy choices, prompt hashes, scores and retained bytes."""
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from assess import learn, select, summarize, HERE, ORIGINAL
from book import run
from common import sha, check
from context import get
from prepare import prepare


def manifest(root, file):
    lines = file.read_text().splitlines()
    check(lines and len(lines) == len(set(lines)), file.name)
    for line in lines:
        digest, name = line.split('  ', 1)
        check(sha(root/name) == digest, name)


def verify(root, phase, temp):
    folder = root/phase
    manifest(root, folder/'INPUTS.sha256')
    fresh = temp/phase
    prepare(ORIGINAL, fresh, phase)
    for name in ('support.json', 'requests.json'):
        check(sha(fresh/name) == sha(folder/name), 'data partition')
    if phase == 'teaching':
        model, choices, locked, score = learn(root)
        check(get(folder/'b-choices.json') == locked, 'B choices')
        check(get(folder/'fit.json')['A_on_B'] == score, 'B transfer')
        check(get(folder/'strategy.json') == model, 'fit')
    else:
        choices = select(folder)
    check(choices == get(folder/'policy.json'), 'choices')
    report = summarize(root, phase)
    check(report == get(folder/'report.json'), 'tally')
    for stage in ('prepare', 'select', 'grade', 'files'):
        record = get(folder/(stage+'-time.json'))
        check(sha(folder/record['product']) == record['digest'] and record['action'] == stage
              and record['wall_ns'] > 0, 'time record')
    replay = run(folder)
    saved = get(folder/'files.json')
    check(replay.keys() == saved.keys(), 'file controls')
    for k, ref in replay.items():
        check(all(saved[k][name] == v for name, v in ref.items() if not name.endswith('_ns')),
              'recovery '+k)
    print(phase, report['overall']['totals'], 'files', sum(r['restorations'] for r in replay.values()))
    return report


def main():
    root = HERE/'evidence'
    manifest(HERE, HERE/'FREEZE.sha256')
    manifest(HERE, HERE/'RESULT.sha256')
    with TemporaryDirectory() as working:
        temp = Path(working)
        subprocess.run(['bash', HERE/'stage.sh', temp/'cpu'], check=True)
        teaching = verify(root, 'teaching', temp)
        if teaching['continue_to_C']:
            verify(root, 'evaluation', temp)
        else:
            check(not (root/'evaluation').exists(), 'teaching stop')
            print('C not run under the registered teaching rule')


if __name__ == '__main__':
    main()
