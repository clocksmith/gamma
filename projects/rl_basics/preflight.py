"""CPU only. Every official reference must pass before any GPU run."""
import argparse
from pathlib import Path

from grader import grade
from train import read_verified, mbpp, humaneval

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, required=True)
    args = p.parse_args()
    assert grade("def answer(): return 42", ["answer"], "assert answer() == 42") == "pass"
    assert grade("print(42)", ["answer"], "assert answer() == 42") != "pass"
    assert grade("import os; os._exit(0)", ["answer"], "assert answer() == 42") != "pass"
    assert grade("while True: pass", ["answer"], "assert answer() == 42") != "pass"
    assert grade("def answer():\n import socket\n return socket.create_connection(('1.1.1.1', 80), 1)",
                 ["answer"], "assert answer() is not None") != "pass"
    assert grade("def answer(): return open('/home/x/deco/gamma/README.md').read()",
                 ["answer"], "assert answer() is not None") != "pass"
    assert grade("def answer():\n import os\n import errno\n try: os.fork()\n except OSError as e: return e.errno == errno.EPERM",
                 ["answer"], "assert answer() is True") == "pass"
    bad = []
    data = read_verified(args.data, ["mbpp.parquet", "humaneval.parquet"])
    for file, task in [("mbpp.parquet", mbpp), ("humaneval.parquet", humaneval)]:
        for row in data[file]:
            _, names, tests, setup = task(row)
            code = row["code"] if task is mbpp else row["prompt"] + row["canonical_solution"]
            result = grade(code, names, tests, setup, public_setup=setup if task is humaneval else "")
            if result != "pass":
                bad.append((file, row["task_id"], result))
        print(file, len(data[file]), flush=True)
    print("Reference failures:", bad)
    return bool(bad)

if __name__ == "__main__":
    raise SystemExit(main())
