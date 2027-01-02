# Reproducing the cmix-max-flex 1.2 build

The unchanged compressor and decoder stub matched the publisher's SHA-256
digests. Both packed startup tests passed. This reproduces the build only.
No corpus was compressed or decompressed.

| Item | Bytes | Evidence |
| --- | ---: | --- |
| Compressor | 3,562,246 | Rebuilt from source |
| Decoder stub | 209,331 | Derived and verified, already inside the self-extractor |
| Options | 0 | Empty file |
| Self-extracting archive | 87,869,742 | Publisher only |
| Combined score | 91,431,988 | Published baseline, [listed on LTCB](https://mattmahoney.net/dc/text.html#0878) |

[The build record](source-build.json) itemizes the compressor, including
3,253,057 bytes of weights. The build took 787 seconds from launch through
container exit and peaked at 2,377,076,736 bytes in the build cgroup.
Neither measurement covers compression or decompression. The upstream
linker reported four warnings about load segments with RWX permissions.
The successful build makes no safety or qualification claim.

A previous host denied the packer's startup test inside its sandbox.
On 2 January 2027 UTC the same unmodified build passed in an isolated
Ubuntu 24.04 container on another machine. No host policy was changed.
The operator replaced the outer monitor script during the run while saving
a reproduction script. This caused the monitor to exit 127 after the
container finished. The Docker exit event recorded status 0. The build log
recorded the successful unpack, probe and startup checks, the final byte
count and digest. A separate read of the retained binary verified the
compressor, decoder prefix and embedded assets. The published helper below
omits the monitor.

## Inputs and verification

Use the [publisher's distribution](https://storage.googleapis.com/hutter-prize-max/f292523a74b644557345de76/index.html)
and [manifest](https://storage.googleapis.com/hutter-prize-max/f292523a74b644557345de76/SHA256SUMS).
The source package includes third-party code, licenses and model weights.
Keep it in private scratch space. Neither executable from the distribution
is needed. The [staging tool](stage.py) requires the original release
digest, retains notices, excludes both profile input copies and keeps the
compiled profile. [The package list](packages.jsonl) pins 138 Ubuntu
packages from the 20260927T160000Z snapshot. Extraction uses dpkg-deb in a
disposable container without running maintainer scripts.

The build needs Linux x86-64-v3, Docker with cgroup v2 and an already available
Ubuntu 24.04 amd64 image. Both scripts pin the same image ID. Check the
image ID with `docker image inspect ubuntu:24.04 --format '{{.Id}}'`.
Use a fresh private working directory outside Git. Set LAB to the absolute
path of this directory and CPU to one available, reserved logical processor.

```sh
python3 -B "$LAB/stage.py" cmix-max-flex-1.2_release.tar.gz debs staged "$CPU" --fetch-packages
bash "$LAB/rebuild.sh" staged/source staged/tools/usr "$CPU"
```

Omit `--fetch-packages` if all package files are already present as
`debs/NAME.deb`. The build itself has no network access. It runs as a
non-root user with all capabilities dropped, no new privileges, read-only
sources and toolchain, temporary work files, a 5 GiB memory limit and no
swap. The script retains the build log and compressor in a unique private
directory. The [verifier](verify.py) reads the output as bytes. It checks
the complete file, derives the decoder stub using the two adjusted lengths,
and compares every appended asset against the source package.

The recorded run used a previously verified extraction of 635 source
files, checked by individual digest, and separate staging and build
commands. The consolidated scripts preserve those settings.
Toolchain extraction was repeated and compared successfully, the
source filter was tested on a fixture and the shell launcher was
syntax-checked. The combined scripts have no second end-to-end receipt.

For an existing build, run only the verifier.

```sh
python3 -B "$LAB/verify.py" "$BUILD/comp9" staged/source
```

## Evaluation boundary

The release has a specialized enwik9 encoder. Its article ordering, census
preprocessing and decoder line boundaries depend on the complete corpus.
Running the release on a truncated file does not establish a matched
comparison. The next development step is a paired coding-stream driver
with a separate exact decode check. See the [project goals](../README.md#project-goals)
before designing an evaluation. Do not feed the full corpus into a build
or open a sealed range during development.

The [memory tests](../semantic-cache/README.md) use isolated components.
The [WWX experiment](../../enwik9-wwx-c11/folded-match/README.md) uses a
different predictor. No measured gain from either is included in the
reference build.
