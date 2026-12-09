"""Trusted assertions outside a fresh networkless Linux process."""
import ast
import ctypes
import errno
import json
import os
import random
import re
from pathlib import Path
import signal
import subprocess
import sys

# The wire is data, never pickle. Preserve common Python container types.
def pack(x):
    if type(x) in (str, int, float, bool, type(None)):
        return x
    if isinstance(x, dict):
        return ["dict", [[pack(k), pack(v)] for k, v in x.items()]]
    if isinstance(x, (list, tuple, set, frozenset, bytes)):
        return [type(x).__name__, [pack(v) for v in x]]
    if isinstance(x, re.Match):
        # MBPP checks the truthiness of match objects, not their methods.
        return ["regex_match", []]
    if isinstance(x, complex):
        return ["complex", [x.real, x.imag]]
    raise TypeError(type(x).__name__)

def unpack(x):
    if not isinstance(x, list):
        return x
    kind, values = x
    if kind == "dict":
        return {unpack(k): unpack(v) for k, v in values}
    if kind == "regex_match":
        return object()
    if kind == "complex":
        return complex(*values)
    return {"list": list, "tuple": tuple, "set": set, "frozenset": frozenset,
            "bytes": bytes}[kind](map(unpack, values))

def block_process_creation():
    # Keep CPU and address-space limits aggregate: candidate code cannot fork
    # workers or replace the sandbox interpreter.
    sec = ctypes.CDLL("libseccomp.so.2")
    sec.seccomp_init.argtypes = [ctypes.c_uint32]
    sec.seccomp_init.restype = ctypes.c_void_p
    sec.seccomp_syscall_resolve_name.argtypes = [ctypes.c_char_p]
    sec.seccomp_rule_add.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_int, ctypes.c_uint]
    sec.seccomp_load.argtypes = [ctypes.c_void_p]
    sec.seccomp_release.argtypes = [ctypes.c_void_p]
    ctx = sec.seccomp_init(0x7FFF0000)  # default allow
    if not ctx:
        raise RuntimeError("cannot initialize seccomp")
    try:
        deny = 0x00050000 | errno.EPERM  # return EPERM
        for call in (b"clone", b"clone3", b"fork", b"vfork", b"execve", b"execveat"):
            syscall = sec.seccomp_syscall_resolve_name(call)
            if syscall < 0 or sec.seccomp_rule_add(ctx, deny, syscall, 0):
                raise RuntimeError("cannot restrict process creation")
        if sec.seccomp_load(ctx):
            raise RuntimeError("cannot load seccomp")
    finally:
        sec.seccomp_release(ctx)


def worker():
    block_process_creation()
    public_setup, source = json.loads(sys.stdin.readline())
    scope = {"__name__": "candidate"}
    exec(compile(public_setup, "<public prompt>", "exec"), scope)
    exec(compile(source, "<candidate>", "exec"), scope)
    print(json.dumps(["ready"]), flush=True)
    for line in sys.stdin:
        name, args, kw = json.loads(line)
        args, kw = unpack(args), unpack(kw)
        result = scope[name](*args, **kw)
        print(json.dumps(["result", pack(result), pack(args), pack(kw)]), flush=True)

class Deadline(Exception):
    pass

def deadline(*_):
    raise Deadline

def update_mutable(old, new):
    if type(old) is list and type(new) is list:
        old[:] = new
    elif type(old) in (dict, set) and type(new) is type(old):
        old.clear()
        old.update(new)

def grade(source, names, assertions, setup="", public_setup=""):
    """Return reason, not test text; reward is one only for 'pass'."""
    command = [
        "/usr/bin/prlimit", "--cpu=9:10", "--as=536870912:536870912",
        "--fsize=1048576:1048576", "--nofile=32:32", "--core=0:0", "--",
        "/usr/bin/bwrap", "--unshare-all", "--die-with-parent", "--new-session",
        "--clearenv", "--setenv", "PATH", "/usr/bin", "--setenv", "HOME", "/tmp",
        "--setenv", "TMPDIR", "/tmp", "--ro-bind", "/usr", "/usr",
        "--symlink", "usr/bin", "/bin", "--symlink", "usr/lib", "/lib",
        "--symlink", "usr/lib64", "/lib64", "--proc", "/proc", "--dev", "/dev",
        "--size", "16777216", "--tmpfs", "/tmp", "--chdir", "/tmp",
        "--ro-bind", str(Path(__file__).resolve()), "/grader.py",
        "/usr/bin/python3", "-I", "-B", "-S", "/grader.py", "--worker",
    ]
    p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, encoding="utf-8",
                         start_new_session=True)
    previous = signal.signal(signal.SIGALRM, deadline)
    signal.setitimer(signal.ITIMER_REAL, 10)
    rng_state = random.getstate()
    random.seed(42)
    calls = 0
    def exchange(payload):
        p.stdin.write(json.dumps(payload) + "\n")
        p.stdin.flush()
        line = p.stdout.readline(262145)
        if not line.endswith("\n") or len(line) > 262144:
            raise ValueError("worker output limit or closed pipe")
        return json.loads(line)
    def proxy(name):
        def call(*args, **kw):
            nonlocal calls
            response = exchange([name, pack(args), pack(kw)])
            if not isinstance(response, list) or len(response) != 4 or response[0] != "result":
                raise ValueError("unexpected worker response")
            result, new_args, new_kw = map(unpack, response[1:])
            for old, new in zip(args, new_args, strict=True):
                update_mutable(old, new)
            for key, old in kw.items():
                update_mutable(old, new_kw[key])
            calls += 1
            return result
        return call
    try:
        if exchange([public_setup, source]) != ["ready"]:
            return "unexpected_output"
        scope = {name: proxy(name) for name in names}
        exec(compile(setup, "<setup>", "exec"), scope)
        exec(compile(assertions, "<assertions>", "exec"), scope)
        return "pass" if calls else "no_candidate_calls"
    except Deadline:
        return "timeout"
    except AssertionError:
        return "assertion"
    except Exception:
        return "invalid_or_runtime"
    finally:
        random.setstate(rng_state)
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        p.wait()
        p.stdin.close()
        p.stdout.close()

def entry_names(code):
    return [n.name for n in ast.parse(code).body if isinstance(n, ast.FunctionDef)]

if __name__ == "__main__" and sys.argv[1:] == ["--worker"]:
    worker()
