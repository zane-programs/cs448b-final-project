// Checks a scene.json from the command line, with the same parseManifest the app uses.
//
//   just validate-scene public/scenes/test/scene.json
//   (or: pnpm validate-scene public/scenes/test/scene.json)
//
// Exit 0 and one summary line if the manifest is valid; exit 1 and the reason if not.
// Node 24 runs this TypeScript file directly (it strips the types), so there is no build step.

import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";
import { isValidPosition } from "../../src/engine/navigation-math.ts";
import { parseManifest } from "../../src/scenegraph/Manifest.ts";

const path = process.argv[2];
if (!path) {
  console.error("usage: just validate-scene <path/to/scene.json>");
  console.error("   or: pnpm validate-scene <path/to/scene.json>");
  process.exit(2);
}

try {
  const file = resolve(path);
  const manifest = parseManifest(JSON.parse(readFileSync(file, "utf8")), pathToFileURL(file).href);

  // A player placed where they cannot stand is stuck: collision refuses every move from there.
  // The spawn and every view are places the app puts the player.
  const places = [
    { path: "nav.spawn", pose: manifest.nav.spawn },
    ...manifest.views.map((view, i) => ({ path: `views.${i}.pose`, pose: view.pose })),
  ];
  const stuck = places.filter(({ pose }) => !isValidPosition([pose.x, pose.z], manifest.nav));
  if (stuck.length > 0) {
    throw new Error(
      stuck
        .map(
          ({ path }) =>
            `${path}: not a place the player can stand (outside nav.walkable, inside an ` +
            "obstacle, or closer than nav.radius to an edge)",
        )
        .join("\n"),
    );
  }

  // parseManifest made every asset URL absolute. Without an assetBase they point at files next to
  // the manifest, which must exist. With one they live on a server, which this script does not
  // contact.
  if (!manifest.assetBase) {
    const urls = [
      ...manifest.splats.map((splat) => splat.url),
      ...manifest.models.map((model) => model.url),
      ...(manifest.nav.proxy ? [manifest.nav.proxy] : []),
    ];
    const missing = urls.map((url) => fileURLToPath(url)).filter((asset) => !existsSync(asset));
    if (missing.length > 0) {
      throw new Error(
        `missing files (scan files are not in git: run \`just assets-pull\`, or \`pnpm assets:pull\`):\n${missing.join("\n")}`,
      );
    }
  }

  console.log(
    `ok: ${path} — ${manifest.splats.length} splat file(s), ${manifest.cutouts.length} cutout(s), ` +
      `${manifest.models.length} model(s), ${manifest.anchors.length} anchor(s)`,
  );
} catch (error) {
  console.error(`invalid: ${path}\n${error instanceof Error ? error.message : String(error)}`);
  process.exit(1);
}
