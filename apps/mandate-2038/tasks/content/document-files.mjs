// The content graph and release digests refer to the original Markdown bytes.
// Generated output and other files still use the normal filesystem readers.
import * as fs from "node:fs/promises";
import { decode } from "../../../../tools/documents.mjs";

async function recordPath(file) {
  if (typeof file !== "string" || !file.endsWith(".md")) return null;
  const record = file.slice(0, -3) + ".doc.jsonl";
  try { await fs.access(record); }
  catch (error) {
    if (error.code === "ENOENT") return null;
    throw error;
  }
  return record;
}

export async function readFile(file, encoding) {
  const record = await recordPath(file);
  if (!record) return fs.readFile(file, encoding);
  const bytes = decode(await fs.readFile(record, "utf8"));
  return encoding ? bytes.toString(encoding) : bytes;
}

export async function access(file) {
  return fs.access(await recordPath(file) ?? file);
}

export async function readdir(directory) {
  const files = await fs.readdir(directory);
  return files.map(file => file.replace(/\.doc\.jsonl$/, ".md"));
}
