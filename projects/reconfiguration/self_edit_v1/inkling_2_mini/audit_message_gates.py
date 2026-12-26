#!/usr/bin/env python3
"""Inventory Inkling's recurrent message projections without running inference."""

import argparse
import hashlib
import json
import math
import struct
from pathlib import Path

MANIFEST_SHA256 = "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
PATHS = ("q", "k", "v", "mlp")
SAMPLE_VALUES = 256
PROBE_DELTAS = (-0.125, -0.0625, 0.0, 0.0625, 0.125)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def scale_bf16(sample, delta):
    output = bytearray()
    for (word,) in struct.iter_unpack("<H", sample):
        bits = word << 16
        value = struct.unpack("<f", struct.pack("<I", bits))[0]
        require(math.isfinite(value), "Nonfinite BF16 weight")
        bits = struct.unpack("<I", struct.pack("<f", value * (1 + delta)))[0]
        rounded = (bits + 0x7FFF + ((bits >> 16) & 1)) >> 16
        output.extend(struct.pack("<H", rounded))
    return bytes(output)


def audit(manifest_path, sample_weights):
    raw = manifest_path.read_bytes()
    require(hashlib.sha256(raw).hexdigest() == MANIFEST_SHA256, "Wrong manifest")
    manifest = json.loads(raw)
    schedule = manifest["inference"]["executionSchedule"]
    shards = {int(shard["index"]): shard for shard in manifest["shards"]}
    core = range(schedule["coreStart"], schedule["coreEnd"])
    targets = []
    for layer in core:
        for path in PATHS:
            name = f"model.layers.{layer}.{path}_message_gate.message_gate_proj.weight"
            tensor = manifest["tensors"][name]
            require(tensor["dtype"] == "BF16", f"Wrong dtype for {name}")
            require(tensor["shape"] == [2304, 64], f"Wrong shape for {name}")
            require(tensor["size"] == 2304 * 64 * 2, f"Wrong byte count for {name}")
            shard = shards[tensor["shard"]]
            offset = tensor["offset"]
            stop = offset + tensor["size"]
            require(0 <= offset < stop <= shard["size"], f"Out-of-range tensor {name}")
            targets.append(
                {
                    "name": name,
                    "coefficient": f"{(layer - core.start) // schedule['blockSize']}:{path}",
                    "shard": shard["filename"],
                    "offset": offset,
                    "size": tensor["size"],
                }
            )

    ordered = sorted(targets, key=lambda item: (item["shard"], item["offset"]))
    for left, right in zip(ordered, ordered[1:]):
        if left["shard"] == right["shard"]:
            require(
                left["offset"] + left["size"] <= right["offset"], "Overlapping targets"
            )
    require(len(targets) == 48, "Unexpected message-projection count")

    probes = []
    if sample_weights:
        for target in targets:
            with (manifest_path.parent / target["shard"]).open("rb") as stream:
                stream.seek(target["offset"])
                raw_sample = stream.read(2 * SAMPLE_VALUES)
            require(len(raw_sample) == 2 * SAMPLE_VALUES, "Short BF16 sample")
            variants = {}
            for delta in PROBE_DELTAS:
                edited = scale_bf16(raw_sample, delta)
                changed = sum(
                    a != b
                    for a, b in zip(
                        struct.iter_unpack("<H", raw_sample),
                        struct.iter_unpack("<H", edited),
                        strict=True,
                    )
                )
                require((changed == 0) == (delta == 0), "Unexpected sample sensitivity")
                variants[str(delta)] = changed
            probes.append({"name": target["name"], "changed_values": variants})

    return {
        "base_manifest_sha256": MANIFEST_SHA256,
        "execution_schedule": schedule,
        "targets": targets,
        "target_bytes": sum(item["size"] for item in targets),
        "coefficient_count": len({item["coefficient"] for item in targets}),
        "sample_values_per_target": SAMPLE_VALUES if sample_weights else 0,
        "samples": probes,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("--sample-weights", action="store_true")
    args = parser.parse_args()
    print(
        json.dumps(audit(args.manifest, args.sample_weights), indent=2, sort_keys=True)
    )
