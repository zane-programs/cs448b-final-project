// Downloads the scene binaries listed in tools/scripts/assets.json into public/scenes/, checking each
// sha256, so local work does not depend on the asset bucket (agents/web-app-spec.md §10).
//
//   just assets-pull        (or: pnpm assets:pull)
//
// Each entry is { url, path, sha256 }, with `path` relative to public/scenes/. A file that is
// already there with the right hash is left alone, so running this twice downloads nothing.

import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname } from "node:path";
import { fileURLToPath } from "node:url";

const assets = JSON.parse(readFileSync(new URL("assets.json", import.meta.url), "utf8"));
const scenesDir = new URL("../../public/scenes/", import.meta.url);
const sha256 = (bytes) => createHash("sha256").update(bytes).digest("hex");

let failed = false;
for (const { url, path, sha256: expected } of assets) {
  const file = fileURLToPath(new URL(path, scenesDir));
  if (existsSync(file) && sha256(readFileSync(file)) === expected) {
    console.log(`up to date  ${path}`);
    continue;
  }

  const response = await fetch(url);
  if (!response.ok) {
    console.error(`failed      ${path}: ${url} answered ${response.status}`);
    failed = true;
    continue;
  }
  const bytes = Buffer.from(await response.arrayBuffer());
  const actual = sha256(bytes);
  if (actual !== expected) {
    console.error(`failed      ${path}: sha256 is ${actual}, but assets.json expects ${expected}`);
    failed = true;
    continue;
  }
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, bytes);
  console.log(`downloaded  ${path} (${(bytes.length / 1e6).toFixed(1)} MB)`);
}
process.exit(failed ? 1 : 0);
