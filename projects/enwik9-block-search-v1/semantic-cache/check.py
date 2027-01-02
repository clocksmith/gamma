"""Run inside an ephemeral Linux x86-64-v3 sandbox. Emit only a JSON receipt."""
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from variant import generate, PINS

ROOT = Path(__file__).resolve().parent
SRC = Path("/src")
FLAGS = ["g++", "-std=c++17", "-march=x86-64-v3", "-O3", "-Wno-attributes",
         "-DSEED=923", "-DUPDATE_LIMIT=3000", "-DNDEBUG"]


def digest(data):
    return hashlib.sha256(data).hexdigest()


def bench(exe, workload):
    with subprocess.Popen([exe, workload], stdout=subprocess.PIPE, stderr=subprocess.PIPE) as p:
        h = hashlib.sha256()
        size = 0
        while block := p.stdout.read(262144):
            size += len(block)
            h.update(block)
        msg = p.stderr.read()
        if p.wait() or not size:
            raise RuntimeError(msg[:500])
    return dict(json.loads(msg), trace_bytes=size, trace_sha256=h.hexdigest())


def main(work):
    report = dict(classification="synthetic development only", corpus_ranges=[],
                  parent="cmix-max-flex 1.2", upstream_sha256=PINS,
                  test_sha256={n: digest((ROOT/n).read_bytes())
                               for n in ("check.py", "variant.py", "probe.cpp")},
                  compiler=subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
                  flags=FLAGS, builds={}, runs=[])
    for name in ("parent", "shared"):
        dst = work/name
        generate(SRC, dst, name == "shared")
        # All includes resolve against the corresponding variant, even for predictor.h.
        shutil.copytree(SRC, dst/"src")
        for f in ("predictor.cpp", "semantic_cache.h"):
            shutil.copyfile(dst/f, dst/"src"/f)
        obj = dst/"predictor.o"
        subprocess.run(FLAGS + ["-c", dst/"src/predictor.cpp", "-o", obj], check=True)
        exe = dst/"probe"
        subprocess.run(FLAGS + ["-I", dst, f"-DSHARED={int(name == 'shared')}",
                                ROOT/"probe.cpp", "-o", exe], check=True)
        report["builds"][name] = dict(predictor_object_bytes=obj.stat().st_size,
                                      probe_bytes=exe.stat().st_size,
                                      predictor_sha256=digest((dst/"predictor.cpp").read_bytes()),
                                      header_sha256=digest((dst/"semantic_cache.h").read_bytes()))
    for case, order in [("wrap", ["parent", "shared"]), ("full", ["parent", "shared"]),
                        ("full", ["shared", "parent"])]:
        pair = dict(workload=case, order=order)
        for name in order:
            pair[name] = bench(work/name/"probe", case)
        for field in ("trace_sha256", "trace_bytes", "pairs", "traced_pairs", "candidates"):
            if pair["parent"][field] != pair["shared"][field]:
                raise RuntimeError(f"{case} mismatch in {field}")
        if case == "full" and pair["parent"]["layout_bytes"] - pair["shared"]["layout_bytes"] != 672 << 20:
            raise RuntimeError("unexpected storage geometry")
        report["runs"].append(pair)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        main(Path(directory))
