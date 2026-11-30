# Six-Bit application smoke

Two previously successful WGSL collections, B04 and B11. This is a deliberately selected same-files smoke test, not new held-out evidence. It reruns the pinned recipe, packs actual bytes (including dictionary, per-file lengths, and format header), decodes independently of the optimizer, and compares every file byte for byte. Fixed-width arms support decoding individual files. The zstd reference is a single stream with the same file boundaries encoded in the stream; it does not match the fixed-width arms' random access.

From `legacy`, run `python3 replay.py wgsl`. It reconstructs all eight archived outputs in a temporary directory and verifies their lengths, contents and stored SHA-256 pins.
