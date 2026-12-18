"""Build a separate long-prompt copy of the frozen CPU reader in scratch space."""
from hashlib import sha256
from pathlib import Path

PIN = 'a97eed6e3bee787dc8ace9cc082d048de4ffb93e922fb47e375752eca5bbdccb'
OLD = b'assert 0 < len(ids) <= 128'
NEW = b'assert 0 < len(ids) <= 512'


def build(src, dst):
    code = Path(src).read_bytes()
    if sha256(code).hexdigest() != PIN or code.count(OLD) != 1 or NEW in code:
        raise ValueError('unknown source')
    wide = code.replace(OLD, NEW)
    if wide.replace(NEW, OLD) != code:
        raise ValueError('reader mismatch')
    with Path(dst).open('xb') as target:
        target.write(wide)


if __name__ == '__main__':
    build('cpu.py', 'wide.py')
