import { readFileSync } from "node:fs";
import { describe, expect, test } from "vitest";
import { parseManifest } from "../../../lib/render/Manifest";

const MANIFEST_URL = "https://site.example/scenes/test/scene.json";

function readScene(id: string): unknown {
  return JSON.parse(
    readFileSync(new URL(`../../../public/scenes/${id}/scene.json`, import.meta.url), "utf8"),
  );
}

// biome-ignore lint/suspicious/noExplicitAny: the point is to build manifests the types forbid
type Change = (manifest: any) => void;

/** The committed test manifest with one thing changed. */
function broken(change: Change): unknown {
  const manifest = readScene("test");
  change(manifest);
  return manifest;
}

describe("the committed manifests", () => {
  test.each(["test", "dev", "arrillaga"])("%s parses", (id) => {
    expect(parseManifest(readScene(id), MANIFEST_URL).id).toBe(id);
  });
});

describe("asset URLs", () => {
  test("resolve against the manifest's own URL", () => {
    const manifest = parseManifest(readScene("test"), MANIFEST_URL);
    expect(manifest.splats[0]?.url).toBe("https://site.example/scenes/test/splat.ply");
    expect(manifest.models[0]?.url).toBe("https://site.example/scenes/test/meshes/tray.glb");
    expect(manifest.nav.proxy).toBe("https://site.example/scenes/test/meshes/collision.glb");
  });

  test("resolve against assetBase when there is one", () => {
    const withBase = broken((m) => {
      m.assetBase = "https://assets.example/scenes/test/v3/";
    });
    const manifest = parseManifest(withBase, MANIFEST_URL);
    expect(manifest.splats[0]?.url).toBe("https://assets.example/scenes/test/v3/splat.ply");
    expect(manifest.nav.proxy).toBe("https://assets.example/scenes/test/v3/meshes/collision.glb");
  });
});

describe("an invalid manifest names the offending path", () => {
  const cases: [kind: string, path: string, change: Change][] = [
    ["a missing required field", "nav.spawn", (m) => delete m.nav.spawn],
    ["a value of the wrong type", "anchors.1.position.2", (m) => (m.anchors[1].position[2] = "3")],
    ["a vector that is too short", "cutouts.0.size.2", (m) => (m.cutouts[0].size = [1, 1])],
    ["a vector that is too long", "anchors.0.quaternion.4", (m) => m.anchors[0].quaternion.push(0)],
    ["an unknown cutout shape", "cutouts.0.shape", (m) => (m.cutouts[0].shape = "cylinder")],
    ["an unsupported version", "version", (m) => (m.version = 2)],
    [
      "an SH degree out of range",
      "splatRender.maxSh.phone",
      (m) => (m.splatRender.maxSh.phone = 4),
    ],
    ["a misspelt optional field", "anchors.3.triger", (m) => (m.anchors[3].triger = { radius: 2 })],
    ["a repeated id", "anchors.2", (m) => (m.anchors[2].id = m.anchors[0].id)],
    ["an id that cannot be a selector", "anchors.0.id", (m) => (m.anchors[0].id = "warmer 1")],
    ["a paged splat that is not a .rad", "splats.0.paged", (m) => (m.splats[0].paged = true)],
    ["a polygon with two points", "nav.walkable.0", (m) => m.nav.walkable[0].splice(2)],
    ["a size that is not positive", "cutouts.0.size.1", (m) => (m.cutouts[0].size[1] = 0)],
    [
      "an assetBase without a trailing slash",
      "assetBase",
      (m) => (m.assetBase = "https://a.example/v1"),
    ],
  ];

  test.each(cases)("%s → %s", (_kind, path, change) => {
    expect(() => parseManifest(broken(change), MANIFEST_URL)).toThrow(
      new RegExp(`^${path}: `, "m"),
    );
  });

  test("something that is not an object at all", () => {
    expect(() => parseManifest("not a manifest", MANIFEST_URL)).toThrow(/^scene: /);
  });
});
