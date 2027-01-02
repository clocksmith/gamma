"""Exercise only the upstream page pool. Use a fresh tmpfs per sandbox."""
import json
from pathlib import Path
import subprocess
import tempfile
from check import ROOT, SRC, FLAGS, digest

PINS = {
    "models/ppmd_page.h": "cb1b5314ada6f6b8761f471644e59cc2c77d3766546a064777294f94120c679f",
    "models/ppmd_page.cpp": "e164c8b078dce27d943c272e897b9abab420644acc6e0cd1b43ded364254d151",
    "models/ppmd_page_ptr.h": "e97e90485dcb3938ac0ceb431d8a35c6d7ee6e44f808b6df6c8865ebecca2359",
    "meld.h": "2d17719e0ec5e4dbb8bd52d00a7c87cc94256dabb114e3ae7ea3eed13d75a859",
}


def test(work):
    for name, pin in PINS.items():
        if digest((SRC/name).read_bytes()) != pin:
            raise ValueError(name)
    report = dict(classification="synthetic development only", corpus_ranges=[],
                  upstream_sha256=PINS, flags=FLAGS,
                  compiler=subprocess.check_output(["g++", "-dumpfullversion"], text=True).strip(),
                  test_sha256={n: digest((ROOT/n).read_bytes())
                               for n in ("pager.cpp", "pager.py", "check.py", "variant.py")}, runs=[])
    for reserve in [320, 960]:
        opt = [] if reserve == 320 else [f"-DNEIF2_ABSTAND_KIB={reserve * 1024}ULL"]
        exe = work/str(reserve)
        subprocess.run(FLAGS + opt + ["-I", SRC, ROOT/"pager.cpp", SRC/"models/ppmd_page.cpp",
                                      "-o", exe], check=True)
        run = json.loads(subprocess.check_output([exe], cwd=work))
        if run["reserve_kib"] != reserve * 1024 or run["verified_bytes"] != 576 << 20:
            raise ValueError(run)
        report["runs"].append(dict(run, extra_flags=opt, probe_bytes=exe.stat().st_size))
    if report["runs"][1]["pool_bytes"] >= report["runs"][0]["pool_bytes"]:
        raise ValueError("pool failed to shrink")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        test(Path(d))
