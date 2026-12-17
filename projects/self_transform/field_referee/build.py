"""Rebuild the open panel on the immutable physical v17 Doppler worker."""
from pathlib import Path
import argparse
import tarfile
from inputs import build, sha, canonical

HERE = Path(__file__).resolve().parent
PIN = "907b83634f95a7870c9366830ce8ffd297785a1a3608711d62486852aaff8942"
PAYLOAD = {
    False: "359c9f2d1134b39278df407256d82989b19ced15e4f02d6c7ab13d41b3dc8ea6",
    True: "5b9a89191347461da67bd1ae01eb54625a1cd365aff533de4c2291da418c7980",
}


def patch(source, pin):
    s = source.decode()
    assert s.count("from './review.mjs'") == 1
    s = s.replace("from './review.mjs'", "from './panel.mjs'").replace("project_alone", "field_referee")
    s = s.replace("eval_dataset_paths=paired_jobs", "eval_dataset_paths=open_six_desks")
    s = s.replace("import {branches} from './pages.mjs';", "import {methods} from './device.mjs';")
    s = s.replace("import {layout,historyDigest} from './chat_state.mjs';", "")
    s = s.replace("sha,key,hashOrder,supplement", "sha")
    s = s.replace("abb7ccbfab764b59c5a9570951e2155c1ab686e3cb575966e2f604b051fe1f61", pin)
    s = s.replace(", {parts,tokens}=pack.grammar", "")
    s = s.replace("assert.equal(pack.mode,'alone');assert.equal(sequence,pack.toy?", "assert.equal(sequence,pack.practice?")
    a = s.index("  const push=async ids=>")
    b = s.index("    await reset();await audit('after');", a)
    return (s[:a] + """  const bridge=methods({gen,state,device,opts,pages,ready,fullReset:reset,
    position:()=>position,modelId:sha(raw),inputId:sha(input),
    async rewind(n){
      if(!n){pipe.reset();pages.reset();guard();await ready();calls=marks=width=0;}
      position=n;
    }});
  try {
    await run({...bridge,raw,model,pack,out,log,mem,stats,activity,deviceReader});
""" + s[b:]).encode()


def inventory(names):
    return "".join(sha(b) + "  " + k + "\n" for k, b in sorted(names.items())).encode()


def assemble(base, desks, tokenizer, out, practice):
    manifest = (base / "transfer.sha256").read_bytes()
    assert sha(manifest) == PIN
    orig = base / "worker/doppler"
    closure = (orig / "closure.sha256").read_bytes()
    guard = (base / "guard.mjs").read_bytes()
    for name, body in [("guard.mjs", guard), ("worker/doppler/closure.sha256", closure)]:
        assert sha(body) + "  " + name in manifest.decode().splitlines()
    data = canonical(build(desks, tokenizer, practice))
    assert sha(data) == PAYLOAD[practice]
    files = {}
    for line in closure.decode().splitlines():
        pin, name = line.split("  ")
        assert ".." not in name and not Path(name).is_absolute() and name not in files
        blob = (orig / name).read_bytes()
        assert sha(blob) == pin
        if name == "study.mjs":
            blob = patch(blob, sha(data))
        if name != "review.mjs":
            files[name] = blob
    for name in ("grammar", "lens", "device", "panel"):
        fn = name + ".mjs"
        assert fn not in files
        files[fn] = (HERE / fn).read_bytes()
    guard = guard.replace(b"20 local jobs, isolated feedback, ", b"Open semantic field forks, ")
    outer = {"inputs.json": data, "guard.mjs": guard, "worker/doppler/closure.sha256": inventory(files)}
    out.mkdir(mode=0o700)
    paths = {"worker/doppler/" + k: v for k, v in files.items()}
    paths.update(outer)
    paths["transfer.sha256"] = inventory(outer)
    for name, body in paths.items():
        path = out / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    with tarfile.open(str(out) + ".tgz", "x:gz") as tar:
        for name in sorted(paths):
            tar.add(out / name, arcname=name)
    print(out.name, sha(paths["transfer.sha256"]), len(files))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for arg in ("base", "desks", "tokenizer", "out"):
        cli.add_argument(arg, type=Path)
    cli.add_argument("--practice", action="store_true")
    assemble(**vars(cli.parse_args()))
