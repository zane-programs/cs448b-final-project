// Checks a scene.json from the command line, with the same parseManifest the app uses.
//
//   pnpm validate-scene public/scenes/test/scene.json
//
// Exit 0 and one summary line if the manifest is valid; exit 1 and the reason if not.
// Node 24 runs this TypeScript file directly (it strips the types), so there is no build step.

import { existsSync, readFileSync } from "node:fs";
import { dirname, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { parseManifest } from "../src/manifest.ts";

const path = process.argv[2];
if (!path) {
  console.error("usage: pnpm validate-scene <path/to/scene.json>");
  process.exit(2);
}

try {
  const file = resolve(path);
  const manifest = parseManifest(JSON.parse(readFileSync(file, "utf8")), pathToFileURL(file).href);

  // Files referenced by relative URL sit next to the manifest and must exist.
  // With assetBase they live on a server, which this script does not contact.
  if (!manifest.assetBase) {
    const urls = [
      ...manifest.splats.map((splat) => splat.url),
      ...manifest.models.map((model) => model.url),
      ...(manifest.nav.proxy ? [manifest.nav.proxy] : []),
    ];
    const missing = urls.filter((url) => !existsSync(resolve(dirname(file), url)));
    if (missing.length > 0) throw new Error(`missing files: ${missing.join(", ")}`);
  }

  console.log(
    `ok: ${path} — ${manifest.splats.length} splat file(s), ${manifest.cutouts.length} cutout(s), ` +
      `${manifest.models.length} model(s), ${manifest.anchors.length} anchor(s)`,
  );
} catch (error) {
  console.error(`invalid: ${path}\n${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
