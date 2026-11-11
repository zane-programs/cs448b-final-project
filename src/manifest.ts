// scene.json validation (docs/architecture.md §5.2). Lane A.
//
// types.ts is the definition of SceneManifest. The valibot schema written here must produce
// something assignable to it; returning the parsed value from parseManifest makes the compiler
// check that.
//
// This file is also run directly by Node (scripts/validate-scene.ts), so keep it to erasable
// TypeScript and to one runtime import, valibot. No DOM, no three.js, no other src/ file.

import type { SceneManifest } from "./types";

/** Throws an Error whose message names the offending path, e.g. "anchors.3.position". */
export function parseManifest(_json: unknown, _manifestUrl: string): SceneManifest {
  throw new Error("not implemented: parseManifest (Lane A)");
}
