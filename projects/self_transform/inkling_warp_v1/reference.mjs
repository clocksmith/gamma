// Run with the pinned Reploid checkout and a locally verified manifest.
// "decode" reads no training record or adapter tensors.
import { readFileSync as read, writeFileSync as write } from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
const sha = (b) => createHash("sha256").update(b).digest();
const root = process.env.REPLOID;
const rev = execFileSync("git", ["-C", root, "rev-parse", "HEAD"])
  .toString()
  .trim();
assert.equal(rev, "7610a9b1e49e51b92cb42f03a8578fade03e5533");
const { makeWeightFactory } = await import(
  root + "/scripts/inkling-projected-weights.js"
);
const raw = read(process.env.MODEL + "/manifest.json");
assert.equal(
  sha(raw).toString("hex"),
  "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17",
);
const manifest = JSON.parse(raw);
const mode = process.argv[2];
const pins = [
  "11ea4b7da3fc20e348dea00be65d3e0d2f8bfa3ff135d36d80d6d23619349509",
  "723d55cd6fd306fc7cc7d8e1f90ceab34a809e64bdb4ab2aa82d61e7d82b22ec",
];
const tasks = ["strict-range-string", "tensor-byte-range"];
const seal = (b) => Buffer.concat([b, sha(b).subarray(0, 16)]);
const output = {};
for (const [index, task] of tasks.entries()) {
  const file = task + "-seed.packet";
  if (mode === "encode") {
    const { prepareStudy } = await import(
      root + "/scripts/inkling-adapter-study.js"
    );
    const study = prepareStudy(task);
    const folder =
      root + "/docs/evidence/inkling-adapter-studies/" + task + "/";
    const training = JSON.parse(read(folder + "training.json"));
    const rows = (name) =>
      read(folder + name + ".jsonl", "utf8")
        .trim()
        .split("\n")
        .map(JSON.parse);
    const reference = rows("base"),
      trained = rows("candidate");
    const targets = [...study.splits.heldout, ...study.retention];
    const p = read(task + "/evaluation.jsonl", "utf8")
      .trim()
      .split("\n")
      .map(JSON.parse);
    assert.equal(targets.length, 32);
    output[task] = targets.map(({ id, messages, expected }, i) => {
      assert.deepEqual(p[i], {
        id,
        suite: i < 24 ? "task" : "retention",
        messages,
      });
      const text = (arr) => arr.find((row) => row.id === id).text;
      return {
        id,
        suite: p[i].suite,
        expected,
        base: text(reference),
        lora: text(trained),
      };
    });
    const codes = training.selected.coefficients.map((x) => {
      const n = Math.round(x / 0.04);
      assert.equal(n * 0.04, x);
      assert(n >= -3 && n <= 3);
      return n + 3;
    });
    assert.equal(codes.length, 10);
    const body = Buffer.alloc(16);
    body.write("LR01");
    body.writeUInt32LE(training.seed, 4);
    body.writeUInt32LE(
      codes.reduce((a, x, i) => a + (x << (3 * i)), 0),
      8,
    );
    sha(raw).copy(body, 12, 0, 4);
    write(file, seal(body));
    // Preserve WG01. WG02 explicitly includes the plane's dependence on B.
    const wg = read(task + "-plane.packet");
    assert.deepEqual(seal(wg.subarray(0, 496)), wg);
    const h = Buffer.from(wg.subarray(0, 496));
    h.write("WG02");
    body.copy(h, 10, 8, 12);
    sha(raw).copy(h, 14, 0, 2);
    write(task + "-plane-v2.packet", seal(h));
  } else {
    assert.equal(mode, "decode");
    const bytes = read(file);
    assert.equal(bytes.length, 32);
    assert.deepEqual(seal(bytes.subarray(0, 16)), bytes);
    assert.equal(bytes.toString("ascii", 0, 4), "LR01");
    assert.deepEqual(bytes.subarray(12, 16), sha(raw).subarray(0, 4));
    const seed = bytes.readUInt32LE(4),
      codes = bytes.readUInt32LE(8);
    const factors = Array.from(
      { length: 10 },
      (_, i) => (((codes >>> (3 * i)) & 7) - 3) * 0.04,
    );
    const restored = makeWeightFactory(manifest, seed).render(factors);
    const hash = sha(restored).toString("hex");
    assert.equal(hash, pins[index]);
    output[task] = {
      hash,
      packet: bytes.length,
      rendered: restored.length,
      factors,
      seed,
      decoder: sha(
        read(root + "/scripts/inkling-projected-weights.js"),
      ).toString("hex"),
    };
  }
}
console.log(JSON.stringify(output, null, 2));
