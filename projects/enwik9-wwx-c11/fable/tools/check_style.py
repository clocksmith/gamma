"""Run Fawn's C style checker on this directory.

Usage: python3 tools/check_style.py FAWN_RUNTIME_C [PROJECT]

The checker scopes several rules to paths under runtime/c/, so the files are
staged there in a temporary tree and checked by Fawn's own code. The one
build condition used here, GAMMA_TRACE_RESIDUAL, is declared to it as
instrumentation.
"""
import importlib.util
from pathlib import Path
import shutil
import sys
import tempfile

STAGED = "runtime/c/gamma_b0"


def load_checker(fawn_c):
    tools = fawn_c / "tools"
    sys.path.insert(0, str(tools))
    spec = importlib.util.spec_from_file_location("fawn_check_style", tools / "check_style.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.INSTRUMENTATION = module.INSTRUMENTATION | {"GAMMA_TRACE_RESIDUAL"}
    return module


def main():
    if len(sys.argv) not in (2, 3):
        print(__doc__, file=sys.stderr)
        return 2
    checker = load_checker(Path(sys.argv[1]).resolve())
    project = Path(sys.argv[2] if len(sys.argv) == 3 else ".").resolve()
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        staged = root / STAGED
        shutil.copytree(project, staged, ignore=shutil.ignore_patterns("build"))
        paths = sorted(str(p.relative_to(root)) for p in staged.rglob("*") if p.is_file())
        count, failures = checker.run(root, paths)
    for failure in failures:
        print(failure, file=sys.stderr)
    print(f"Fawn C style check: {count} sources, {len(failures)} failures")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
